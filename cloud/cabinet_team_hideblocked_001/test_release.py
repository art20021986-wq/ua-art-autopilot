"""CABINET-TEAM-HIDEBLOCKED-001 behaviour: the candidate _team hides blocked (removed) managers; the base shows them.

The module is loaded with importlib and its runtime dependencies stubbed in sys.modules, so the test needs none of the
web app's real modules. This isolates exactly the one change: blocked rows are skipped in the «Команда» roster.
"""
import datetime
import importlib.util
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = ROOT / 'cloud' / 'cabinet_search2_001' / 'ua_lot_alerts_web.py'  # confirmed live source
CAND = HERE / 'ua_lot_alerts_web.py'                                    # candidate (with the edit)

ROWS = [
    {'phone': 'activelogin', 'name': 'Активный', 'surname': 'UA ART', 'blocked': 0},
    {'phone': 'removedlogin', 'name': 'Убранный', 'surname': 'UA ART', 'blocked': 1},
]


class _Stub(types.ModuleType):
    """Stands in for a web-app module the candidate imports at load time but _team never uses."""
    def __getattr__(self, name):
        return lambda *a, **k: None


def _install_stubs():
    for name in ('ua_lot_ai', 'ua_lot_alerts', 'ua_lot_sources', 'ua_tg_nick', 'ua_site_roles', 'ua_work_tg'):
        sys.modules[name] = _Stub(name)
    managers = types.ModuleType('ua_site_managers')
    managers.all_managers = lambda *a, **k: [dict(r) for r in ROWS]
    sys.modules['ua_site_managers'] = managers
    note = types.ModuleType('ua_site_login_note')
    note.LOGINS = '/nonexistent-logins.json'
    note.KYIV = datetime.timezone.utc
    note._json = lambda path: {}
    sys.modules['ua_site_login_note'] = note


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_candidate_team_hides_blocked():
    _install_stubs()
    team = _load(CAND, 'cabteam_web_candidate')._team([], [])
    assert [r['name'] for r in team] == ['Активный']      # only the active manager remains
    assert all(not r.get('blocked') for r in team)
    assert len(team) == 1


def test_base_team_still_shows_blocked():
    """Proves the behaviour change is exactly the edit: the live base keeps the blocked row in the roster."""
    _install_stubs()
    team = _load(BASE, 'cabteam_web_base')._team([], [])
    assert sorted(r['name'] for r in team) == ['Активный', 'Убранный']
    assert any(r.get('blocked') for r in team)
    assert len(team) == 2


def test_active_record_is_untouched():
    _install_stubs()
    row = _load(CAND, 'cabteam_web_candidate2')._team([], [])[0]
    assert row['name'] == 'Активный' and row.get('blocked') is False
    assert row['clients'] == 0 and row['groups'] == 0 and row['requests'] == 0


def _run_all():
    for name, function in sorted(globals().items()):
        if name.startswith('test_') and callable(function):
            function()
            print('ok', name)


if __name__ == '__main__':
    _run_all()
    print('ALL RELEASE TESTS PASS')

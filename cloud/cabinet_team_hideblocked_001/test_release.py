"""CABINET-TEAM-HIDEBLOCKED-001 behaviour: the anchored edit (edit_team) makes _team hide blocked (removed) managers;
the base keeps them. The edited module is loaded with importlib and its runtime dependencies stubbed in sys.modules, so
the test needs none of the web app's real modules. This isolates exactly the one change: blocked rows are skipped.
"""
import datetime
import importlib.util
import sys
import tempfile
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import edit_team  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = ROOT / 'cloud' / 'cabinet_search2_001' / 'ua_lot_alerts_web.py'  # a known source that carries the _team anchor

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


def _load_bytes(data, name):
    with tempfile.NamedTemporaryFile('wb', suffix='.py', delete=False) as handle:
        handle.write(data)
        path = handle.name
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _candidate_bytes():
    return edit_team.build(BASE.read_bytes())   # the anchored edit applied to the known base


def test_candidate_team_hides_blocked():
    _install_stubs()
    team = _load_bytes(_candidate_bytes(), 'cabteam_web_candidate')._team([], [])
    assert [r['name'] for r in team] == ['Активный']      # only the active manager remains
    assert all(not r.get('blocked') for r in team)
    assert len(team) == 1


def test_base_team_still_shows_blocked():
    """Proves the behaviour change is exactly the edit: the live base keeps the blocked row in the roster."""
    _install_stubs()
    team = _load_bytes(BASE.read_bytes(), 'cabteam_web_base')._team([], [])
    assert sorted(r['name'] for r in team) == ['Активный', 'Убранный']
    assert any(r.get('blocked') for r in team)
    assert len(team) == 2


def test_active_record_is_untouched():
    _install_stubs()
    row = _load_bytes(_candidate_bytes(), 'cabteam_web_candidate2')._team([], [])[0]
    assert row['name'] == 'Активный' and row.get('blocked') is False
    assert row['clients'] == 0 and row['groups'] == 0 and row['requests'] == 0


def test_edit_is_idempotent_and_minimal():
    once = _candidate_bytes()
    assert edit_team.build(once) == once                  # re-applying the edit is a no-op
    added = once.decode().count('\n') - BASE.read_bytes().decode().count('\n')
    assert added == 2                                     # exactly the two inserted lines, nothing else


def test_edit_target_guard_when_anchor_absent():
    try:
        edit_team.build(b'def _team(people, every):\n    return []\n')
    except ValueError as error:
        assert 'EDIT_TARGET' in str(error)
    else:
        raise AssertionError('expected EDIT_TARGET when the anchor is absent')


def _run_all():
    for name, function in sorted(globals().items()):
        if name.startswith('test_') and callable(function):
            function()
            print('ok', name)


if __name__ == '__main__':
    _run_all()
    print('ALL RELEASE TESTS PASS')

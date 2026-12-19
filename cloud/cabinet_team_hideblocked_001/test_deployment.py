"""CABINET-TEAM-HIDEBLOCKED-001 candidate build: single anchored edit of ua_lot_alerts_web.py (_team skips blocked)."""
import difflib
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import candidate_builder as cb  # noqa: E402
import deployment_transport as dt  # noqa: E402
import edit_team  # noqa: E402

BASE = ROOT / 'cloud' / 'cabinet_search2_001' / 'ua_lot_alerts_web.py'  # a known source that carries the _team anchor


class _StubAPI(dt.API):
    def __init__(self, tasks):
        self._tasks = tasks

    def json(self, method, endpoint, fields=None, allowed=(200,)):
        if isinstance(self._tasks, Exception):
            raise self._tasks
        return list(self._tasks)


def _task(task_id, command):
    return {'id': task_id, 'command': command}


BOOT = dt.INBOX + '/' + dt.PREFIX + '_bootstrap.py'


def test_prefix_is_distinct():
    assert dt.PREFIX == 'cabteam'  # own inbox namespace; never collides with other deployments' always_on slot


def test_orphan_blocks_a_prior_foreign_install_task():
    api = _StubAPI([_task(111, 'python3.10 %s --mode install --run 1500' % BOOT)])
    try:
        api.assert_no_orphan('9999')
        assert False, 'a prior foreign install task must block a new install'
    except dt.TransportError as error:
        assert str(error) == 'SLOT_BUSY_ORPHAN:111'


def test_orphan_ignores_our_own_run_and_the_bot():
    api = _StubAPI([
        _task(dt.BOT_ID, dt.BOT_COMMAND),
        _task(222, 'python3.10 %s --mode install --run 9999' % BOOT),
        _task(333, 'python3.10 %s --mode rollback --run 9999' % BOOT),
    ])
    api.assert_no_orphan('9999')  # no raise


def test_orphan_degrades_when_listing_fails():
    _StubAPI(dt.TransportError('NETWORK_URLError')).assert_no_orphan('9999')  # no raise


def test_source_files_and_no_pin():
    assert cb.SOURCE_FILES == ('ua_lot_alerts_web.py',)
    assert cb.FULL_FILES == ()                                     # anchored edit, not a full replacement
    assert cb.LIVE_SHA256 == {}                                    # version-agnostic: no sha pinned
    assert set(cb.EDIT_MODULES) == {'ua_lot_alerts_web.py'}
    assert cb.EDIT_MODULES['ua_lot_alerts_web.py'] is edit_team


def test_build_applies_anchored_edit():
    candidate = cb.build({'ua_lot_alerts_web.py': BASE.read_bytes()}, {})
    assert set(candidate) == {'ua_lot_alerts_web.py'}
    assert candidate['ua_lot_alerts_web.py'] == edit_team.build(BASE.read_bytes())
    assert candidate['ua_lot_alerts_web.py'] != BASE.read_bytes()
    compile(candidate['ua_lot_alerts_web.py'], 'ua_lot_alerts_web.py', 'exec')


def test_candidate_adds_exactly_the_blocked_skip():
    base = BASE.read_text(encoding='utf-8').splitlines(keepends=True)
    cand = edit_team.build(BASE.read_bytes()).decode('utf-8').splitlines(keepends=True)
    diff = list(difflib.ndiff(base, cand))
    added = [line[2:] for line in diff if line.startswith('+ ')]
    removed = [line[2:] for line in diff if line.startswith('- ')]
    assert removed == [], removed
    assert len(added) == 2, added
    assert any("if m.get('blocked')" in a for a in added)
    assert any(a.strip() == 'continue' for a in added)


def test_edit_target_guard_and_idempotent():
    once = edit_team.build(BASE.read_bytes())
    assert edit_team.build(once) == once                           # idempotent
    try:
        edit_team.build(b'def _team(p, e):\n    return []\n')
    except ValueError as error:
        assert 'EDIT_TARGET' in str(error)
    else:
        raise AssertionError('expected EDIT_TARGET when the anchor is absent')


def test_edit_is_version_agnostic():
    # No sha pin: the edit applies to any live version that still carries the anchor (even one with extra lines),
    # so a later unrelated change to the file does not break this install the way a pinned full replacement would.
    drifted = BASE.read_bytes() + b'\n# unrelated later edit\n'
    candidate = cb.build({'ua_lot_alerts_web.py': drifted}, {})
    assert "if m.get('blocked')" in candidate['ua_lot_alerts_web.py'].decode('utf-8')
    assert candidate['ua_lot_alerts_web.py'].endswith(b'\n# unrelated later edit\n')  # the rest is preserved


def _run_all():
    for name, function in sorted(globals().items()):
        if name.startswith('test_') and callable(function):
            function()
            print('ok', name)


if __name__ == '__main__':
    _run_all()
    print('ALL DEPLOYMENT TESTS PASS')

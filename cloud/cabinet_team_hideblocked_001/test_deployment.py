"""CABINET-TEAM-HIDEBLOCKED-001 candidate build: single full replacement of ua_lot_alerts_web.py (pinned to live)."""
import difflib
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import candidate_builder as cb  # noqa: E402
import deployment_transport as dt  # noqa: E402

BASE = ROOT / 'cloud' / 'cabinet_search2_001' / 'ua_lot_alerts_web.py'  # confirmed live (CABSEARCHV2-INSTALL-20261211)
LIVE_SHA = '6e99433a3553fef981ecd61673c68af1612350673e88e850a0a3a3ab5aa047e8'   # before (prod)
AFTER_SHA = '3dbb3c9445c8c4d6cac5bd38a238517313df2c044424fd3e4c18763d14efd6f5'   # after (candidate)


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


def test_pins_and_source_files():
    assert cb.SOURCE_FILES == ('ua_lot_alerts_web.py',)
    assert set(cb.LIVE_SHA256) == {'ua_lot_alerts_web.py'}          # only the full-replacement file is pinned
    assert cb.LIVE_SHA256['ua_lot_alerts_web.py'] == LIVE_SHA
    assert hashlib.sha256(BASE.read_bytes()).hexdigest() == LIVE_SHA  # the pin matches the confirmed live file


def test_package_file_is_the_edited_after():
    pkg = (HERE / 'ua_lot_alerts_web.py').read_bytes()
    assert hashlib.sha256(pkg).hexdigest() == AFTER_SHA
    assert pkg != BASE.read_bytes()
    assert LIVE_SHA != AFTER_SHA


def test_build_full_replacement():
    candidate = cb.build({'ua_lot_alerts_web.py': BASE.read_bytes()}, {})
    assert set(candidate) == {'ua_lot_alerts_web.py'}
    assert candidate['ua_lot_alerts_web.py'] == (HERE / 'ua_lot_alerts_web.py').read_bytes()
    assert hashlib.sha256(candidate['ua_lot_alerts_web.py']).hexdigest() == AFTER_SHA
    compile(candidate['ua_lot_alerts_web.py'], 'ua_lot_alerts_web.py', 'exec')


def test_candidate_adds_exactly_the_blocked_skip():
    base = BASE.read_text(encoding='utf-8').splitlines(keepends=True)
    cand = (HERE / 'ua_lot_alerts_web.py').read_text(encoding='utf-8').splitlines(keepends=True)
    diff = list(difflib.ndiff(base, cand))
    added = [line[2:] for line in diff if line.startswith('+ ')]
    removed = [line[2:] for line in diff if line.startswith('- ')]
    assert removed == [], removed
    assert len(added) == 2, added
    assert any("if m.get('blocked')" in a for a in added)
    assert any(a.strip() == 'continue' for a in added)


def test_input_hash_guard():
    try:
        cb.build({'ua_lot_alerts_web.py': BASE.read_bytes() + b'\n# drift\n'}, {})
        assert False, 'INPUT_HASH must fire on drifted source'
    except ValueError as error:
        assert str(error) == 'INPUT_HASH:ua_lot_alerts_web.py'


def _run_all():
    for name, function in sorted(globals().items()):
        if name.startswith('test_') and callable(function):
            function()
            print('ok', name)


if __name__ == '__main__':
    _run_all()
    print('ALL DEPLOYMENT TESTS PASS')

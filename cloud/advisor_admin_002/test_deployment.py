"""CABINET-ADMIN-002 candidate build: only a roles anchored edit (FIXED_ADMINS extended), version-agnostic + idempotent."""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import candidate_builder as cb  # noqa: E402
import edit_ua_site_roles as er  # noqa: E402
import deployment_transport as dt  # noqa: E402


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# A realistic live "ADVISOR-ADMIN-001 already applied" roles file: apply the advisor_001 edit to a known base shape so it
# carries FIXED_ADMINS = ('aleksandr',) and the OR gate — exactly what production holds before CABINET-ADMIN-002.
_ER1 = _load(ROOT / 'cloud' / 'advisor_admin_001' / 'edit_ua_site_roles.py', 'advisor1_edit')
ADVISOR1 = _ER1.build((ROOT / 'cloud' / 'autosearch_008' / 'ua_site_roles.py').read_bytes())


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
    assert dt.PREFIX == 'advadmin2'  # own inbox/always-on namespace, must not collide with advadmin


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
    assert cb.FULL_FILES == ()                       # no full replacement — managers not re-deployed
    assert cb.SOURCE_FILES == ('ua_site_roles.py',)  # only roles is read from the server
    assert cb.LIVE_SHA256 == {}                       # roles full hash not pinned (anchored, version-agnostic)


def test_build_extends_fixed_admins():
    candidate = cb.build({'ua_site_roles.py': ADVISOR1}, {})
    assert set(candidate) == {'ua_site_roles.py'}
    roles = candidate['ua_site_roles.py'].decode('utf-8')
    assert "FIXED_ADMINS = ('aleksandr', 'olya', 'zina')" in roles
    assert 'return phone in admins() or phone in FIXED_ADMINS' in roles  # OR gate kept
    compile(candidate['ua_site_roles.py'], 'ua_site_roles.py', 'exec')


def test_edit_is_idempotent_when_already_applied():
    after = er.build(ADVISOR1)
    assert after != ADVISOR1 and b"FIXED_ADMINS = ('aleksandr', 'olya', 'zina')" in after
    assert er.build(after) == after                   # applying again changes nothing
    assert cb.build({'ua_site_roles.py': after}, {})['ua_site_roles.py'] == after  # noop when prod already after


def test_roles_edit_target_guard():
    try:
        er.build(b'nothing to anchor here\n')
        assert False, 'EDIT_TARGET must fire when the FIXED_ADMINS anchor is absent'
    except ValueError as error:
        assert str(error) == 'EDIT_TARGET:ua_site_roles.py'


def _run_all():
    for name, function in sorted(globals().items()):
        if name.startswith('test_') and callable(function):
            function()
            print('ok', name)


if __name__ == '__main__':
    _run_all()
    print('ALL DEPLOYMENT TESTS PASS')

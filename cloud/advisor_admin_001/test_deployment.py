"""ADVISOR-ADMIN-001 candidate build: managers full replacement (pinned), roles anchored edit (version-agnostic)."""
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import candidate_builder as cb  # noqa: E402
import edit_ua_site_roles as er  # noqa: E402
import deployment_transport as dt  # noqa: E402


class _StubAPI(dt.API):
    def __init__(self, tasks):
        self._tasks = tasks  # list, or an Exception instance to raise

    def json(self, method, endpoint, fields=None, allowed=(200,)):
        if isinstance(self._tasks, Exception):
            raise self._tasks
        return list(self._tasks)


def _task(task_id, command):
    return {'id': task_id, 'command': command}


BOOT = dt.INBOX + '/' + dt.PREFIX + '_bootstrap.py'


def test_orphan_blocks_a_prior_foreign_install_task():
    api = _StubAPI([_task(111, 'python3.10 %s --mode install --run 1500' % BOOT)])
    try:
        api.assert_no_orphan('9999')
        assert False, 'a prior foreign install task must block a new install'
    except dt.TransportError as error:
        assert str(error) == 'SLOT_BUSY_ORPHAN:111'


def test_orphan_ignores_our_own_run_and_the_bot():
    api = _StubAPI([
        _task(dt.BOT_ID, dt.BOT_COMMAND),                                   # the CRM bot — never matches
        _task(222, 'python3.10 %s --mode install --run 9999' % BOOT),       # our own run — must be skipped
        _task(333, 'python3.10 %s --mode rollback --run 9999' % BOOT),      # our own rollback — must be skipped
    ])
    api.assert_no_orphan('9999')  # no raise


def test_orphan_degrades_when_listing_fails():
    _StubAPI(dt.TransportError('NETWORK_URLError')).assert_no_orphan('9999')  # no raise

# R9' доустановка: живой прод managers уже = целевому «после» = файлу пакета (sha d328e6bc, = пин). Две известные
# ДО-формы roles, чтобы правка была версионно-независимой: cabinet_fix_001 (с is_owner/label) и autosearch_008 (без).
MANAGERS_LIVE = HERE / 'ua_site_managers.py'
ROLES_SHAPES = {
    'cabinet_fix_001': ROOT / 'cloud' / 'cabinet_fix_001' / 'ua_site_roles.py',
    'autosearch_008': ROOT / 'cloud' / 'autosearch_008' / 'ua_site_roles.py',
}


def _source(roles_path):
    return {'ua_site_managers.py': MANAGERS_LIVE.read_bytes(), 'ua_site_roles.py': roles_path.read_bytes()}


def test_pins_and_source_files():
    assert cb.SOURCE_FILES == ('ua_site_managers.py', 'ua_site_roles.py')
    assert set(cb.LIVE_SHA256) == {'ua_site_managers.py'}  # only the full-replacement file is pinned
    assert hashlib.sha256(MANAGERS_LIVE.read_bytes()).hexdigest() == cb.LIVE_SHA256['ua_site_managers.py']


def test_build_managers_full_and_roles_edit_on_each_shape():
    for name, path in ROLES_SHAPES.items():
        candidate = cb.build(_source(path), {})
        assert set(candidate) == {'ua_site_managers.py', 'ua_site_roles.py'}, name
        # managers: exact package file (full replacement)
        assert candidate['ua_site_managers.py'] == (HERE / 'ua_site_managers.py').read_bytes()
        # roles: anchored edit applied, compiles, carries FIXED_ADMINS and the OR gate
        roles = candidate['ua_site_roles.py'].decode('utf-8')
        assert "FIXED_ADMINS = ('aleksandr',)" in roles, name
        assert 'return phone in admins() or phone in FIXED_ADMINS' in roles, name
        assert 'return phone in admins()\n\n' not in roles.replace('or phone in FIXED_ADMINS', 'X'), name
        compile(candidate['ua_site_roles.py'], 'ua_site_roles.py', 'exec')


def test_roles_edit_is_idempotent_when_already_applied():
    before = ROLES_SHAPES['autosearch_008'].read_bytes()
    after = er.build(before)  # BEFORE -> AFTER (anchor applied once)
    assert after != before and b"FIXED_ADMINS = ('aleksandr',)" in after
    assert er.build(after) == after  # idempotent: applying on an already-applied file changes nothing


def test_build_is_noop_when_prod_already_after():
    # R9' доустановка: живой прод уже в целевом «после» -> candidate == source (before==after), нулевой diff.
    managers_after = MANAGERS_LIVE.read_bytes()
    roles_after = er.build(ROLES_SHAPES['autosearch_008'].read_bytes())
    candidate = cb.build({'ua_site_managers.py': managers_after, 'ua_site_roles.py': roles_after}, {})
    assert candidate['ua_site_managers.py'] == managers_after
    assert candidate['ua_site_roles.py'] == roles_after


def test_managers_input_hash_guard():
    src = _source(ROLES_SHAPES['autosearch_008'])
    src['ua_site_managers.py'] += b'\n# drift\n'
    try:
        cb.build(src, {})
        assert False, 'INPUT_HASH must fire on drifted managers source'
    except ValueError as error:
        assert str(error) == 'INPUT_HASH:ua_site_managers.py'


def test_roles_edit_target_guard():
    try:
        er.build(b'nothing to anchor here\n')
        assert False, 'EDIT_TARGET must fire when the is_admin anchor is absent'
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

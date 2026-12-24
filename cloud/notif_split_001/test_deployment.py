"""Local tests for the NOTIF-SPLIT deployment layer — no PythonAnywhere, no Telegram, no live files.

Cover the write boundary and reversibility that make the live run safe: the module patch writes only the one-line
change and reads back; a drifted before-sha aborts BEFORE any write; restore puts the module byte-for-byte back; the
alerts.db split is reversible (a pre-write byte copy has no column); the candidate's patched bytes carry the EXACT
sentinel the remote verify greps for (cross-file invariant); and make_release stays behind the owner-approval gate
(install refuses while APPROVAL == 'PENDING') and the preview request routes every write through make_release.write.

pytest-free on purpose: the execution contract runs each test file with runpy as __main__ in an isolated python
that has NO pytest. Fixtures are context managers, pytest.raises is a local `raises`, and __main__ runs every test.
"""
import contextlib
import importlib.util
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import candidate_builder
import deployment_remote as dr
import notif_logic

MODULE_BODY = (
    "import ua_lot_alerts as alerts\n"
    "\n"
    "\n"
    "def _chat(phone):\n"
    "    try:\n"
    "        import ua_lot_alerts as alerts\n"
    "        contact = alerts.contact_of(phone)\n"
    "    except Exception:\n"
    "        return None\n"
    "    return contact.get('chat_id') if contact else None\n"
    "\n"
    "\n"
    "def send(phone, text):\n"
    "    return _chat(phone)\n"
).encode()


def _plan(before, after):
    return {'module': candidate_builder.TARGET, 'module_before_sha256': dr.sha(before),
            'module_after_sha256': dr.sha(after), 'module_mode': 0o644, 'contact_id': 2}


class _Box:
    value = None


@contextlib.contextmanager
def raises(exc):
    """Minimal pytest.raises replacement: the body must raise `exc`; the caught instance is on box.value."""
    box = _Box()
    try:
        yield box
    except exc as error:
        box.value = error
        return
    raise AssertionError('expected %s' % getattr(exc, '__name__', exc))


@contextlib.contextmanager
def fake_root():
    """A throwaway Carix root with the unpatched module; dr.ROOT / dr.ALERTS_DB point at it, restored on exit."""
    tmp = Path(tempfile.mkdtemp())
    old_root, old_db = dr.ROOT, dr.ALERTS_DB
    try:
        root = (tmp / 'Carix').resolve()
        root.mkdir()
        (root / candidate_builder.TARGET).write_bytes(MODULE_BODY)
        (root / candidate_builder.TARGET).chmod(0o644)
        dr.ROOT = root
        dr.ALERTS_DB = root / 'auction_clients' / 'alerts.db'
        yield root
    finally:
        dr.ROOT, dr.ALERTS_DB = old_root, old_db
        shutil.rmtree(tmp, ignore_errors=True)


@contextlib.contextmanager
def make_release_in_repo():
    """Load make_release with cwd == repo root (its relative reads), restoring cwd afterwards."""
    old_cwd = os.getcwd()
    os.chdir(REPO_ROOT)
    if str(REPO_ROOT / 'automation') not in sys.path:
        sys.path.insert(0, str(REPO_ROOT / 'automation'))
    try:
        spec = importlib.util.spec_from_file_location('notifsplit_make_release', HERE / 'make_release.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        yield module
    finally:
        os.chdir(old_cwd)


def test_patched_bytes_carry_the_exact_sentinel_the_remote_verify_greps():
    # installed() greps for this exact byte string; candidate_builder must produce it, or verify is a false negative.
    patched = candidate_builder.build({candidate_builder.TARGET: MODULE_BODY})[candidate_builder.TARGET]
    assert b"(contact.get('logistics_group') or contact.get('chat_id'))" in patched
    assert dr.sha(patched) != dr.sha(MODULE_BODY)
    compile(patched, candidate_builder.TARGET, 'exec')


def test_apply_patch_writes_only_the_one_line_and_reads_back():
    with fake_root() as root:
        patched = candidate_builder.build({candidate_builder.TARGET: MODULE_BODY})[candidate_builder.TARGET]
        dr.apply_patch(root, _plan(MODULE_BODY, patched))
        written = (root / candidate_builder.TARGET).read_bytes()
        assert written == patched
        # exactly one line differs
        before = MODULE_BODY.decode().splitlines()
        after = written.decode().splitlines()
        assert len(before) == len(after)
        assert sum(1 for a, b in zip(before, after) if a != b) == 1


def test_apply_patch_aborts_before_write_on_before_sha_drift():
    with fake_root() as root:
        patched = candidate_builder.build({candidate_builder.TARGET: MODULE_BODY})[candidate_builder.TARGET]
        plan = _plan(MODULE_BODY, patched)
        plan['module_before_sha256'] = '0' * 64  # live file no longer matches the plan
        with raises(dr.DeploymentError) as box:
            dr.apply_patch(root, plan)
        assert 'MODULE_DRIFT_AT_WRITE' in str(box.value)
        assert (root / candidate_builder.TARGET).read_bytes() == MODULE_BODY  # untouched


def test_patched_module_bytes_refuses_double_patch():
    with fake_root():
        patched = candidate_builder.build({candidate_builder.TARGET: MODULE_BODY})[candidate_builder.TARGET]
        with raises(candidate_builder.CandidateError) as box:
            dr.patched_module_bytes(patched)  # already patched -> must refuse
        assert 'ALREADY_PATCHED' in str(box.value)


def test_restore_module_puts_bytes_back():
    with fake_root() as root:
        backup = root / 'backup'
        backup.mkdir()
        (backup / 'module-before').write_bytes(MODULE_BODY)
        patched = candidate_builder.build({candidate_builder.TARGET: MODULE_BODY})[candidate_builder.TARGET]
        (root / candidate_builder.TARGET).write_bytes(patched)
        dr.restore_module(backup)
        assert (root / candidate_builder.TARGET).read_bytes() == MODULE_BODY


def _alerts_db(path):
    with sqlite3.connect(str(path)) as conn:
        conn.execute('CREATE TABLE contacts (id INTEGER PRIMARY KEY, phone TEXT, chat_id INTEGER)')
        conn.execute("INSERT INTO contacts (id, phone, chat_id) VALUES (2, '+380992222002', -111), (3, '+10', -222)")
        conn.commit()


def test_write_split_is_reversible_via_byte_copy():
    with fake_root() as root:
        db = root / 'auction_clients' / 'alerts.db'
        db.parent.mkdir()
        _alerts_db(db)
        before_copy = db.read_bytes()  # pre-write snapshot (what backup/restore keeps)
        with sqlite3.connect(str(db)) as probe:
            assert not notif_logic.has_logistics_column(probe)
        dr.write_split(2, -99999)      # the live DATA step: ADD COLUMN + set for the ONE contact
        with sqlite3.connect(str(db)) as probe:
            assert notif_logic.split_ok(probe, 2, -99999)
            # no other contact carries the logistics group
            rows = probe.execute('SELECT id FROM contacts WHERE logistics_group IS NOT NULL').fetchall()
            assert rows == [(2,)]
        db.write_bytes(before_copy)    # rollback = restore the pre-write byte copy
        with sqlite3.connect(str(db)) as probe:
            assert not notif_logic.has_logistics_column(probe)  # column gone -> fully reverted


def test_write_split_rejects_missing_contact():
    with fake_root() as root:
        db = root / 'auction_clients' / 'alerts.db'
        db.parent.mkdir()
        _alerts_db(db)
        with raises(Exception):
            dr.write_split(999, -99999)  # no such contact -> apply_split verify fails, txn rolls back
        with sqlite3.connect(str(db)) as probe:
            # the whole transaction (ADD COLUMN included) rolled back -> schema fully reverted
            assert not notif_logic.has_logistics_column(probe)


def test_make_release_install_is_gated_by_owner_approval():
    with make_release_in_repo() as mr:
        recorded = []
        mr.write = lambda *a, **k: recorded.append(a[0])
        mr.APPROVAL = 'PENDING'   # force the pre-approval state so the gate is tested whatever basis is committed
        with raises(SystemExit):
            mr.install()          # no recorded «Да» basis -> refuse, write nothing
        assert recorded == []


def test_make_release_preview_targets_tmp_not_real_tasks():
    with make_release_in_repo() as mr:
        recorded = {}

        def _record(path, data, mode='x'):
            recorded[path] = data
            return path
        mr.write = _record
        out = mr.preview()
        assert out == 'tasks/requests/%s.json' % mr.PREVIEW_TASK
        value = json.loads(recorded[out])
        assert value['task_id'] == mr.PREVIEW_TASK
        assert value['production_required'] is False
        assert value['requested_min_class'] == 'STANDARD'
        # read_only True so the claim takes a non-conflicting READ_ONLY resource lock (control_plane.resource_locks),
        # not a PATH_SCOPE lock on cloud/notif_split_001 that would collide with any other notif_split claim.
        assert value['read_only'] is True
        assert value['execution']['controller_path'] == 'cloud/notif_split_001/deployment_controller.py'
        assert value['changed_paths'] == ['cloud/notif_split_001/deployment_plan.json',
                                          'cloud/notif_split_001/deployment_preview.json']
        # preview() routes EVERY write through make_release.write (here stubbed): it performed exactly one write,
        # the request, and touched nothing else directly. (The committed tasks/requests/<PREVIEW_TASK>.json is a
        # separate launch artifact produced by a real `make_release preview` run, not by this stubbed call.)
        assert list(recorded) == [out]


def test_make_release_testnotify_request_shape():
    with make_release_in_repo() as mr:
        recorded = {}

        def _record(path, data, mode='x'):
            recorded[path] = data
            return path
        mr.write = _record
        out = mr.testnotify()
        assert out == 'tasks/requests/%s.json' % mr.TESTNOTIFY_TASK
        value = json.loads(recorded[out])
        assert value['task_id'] == mr.TESTNOTIFY_TASK
        assert value['production_required'] is False          # STANDARD: no backup / pause / production write
        assert value['requested_min_class'] == 'STANDARD'
        assert value['read_only'] is True                     # non-conflicting READ_ONLY resource lock
        assert value['changed_paths'] == ['cloud/notif_split_001/deployment_testnotify.json']
        assert value['execution']['controller_path'] == 'cloud/notif_split_001/deployment_controller.py'
        assert 'backup_controller_path' not in value['execution']   # not a critical task
        assert list(recorded) == [out]                        # routed every write through make_release.write


def test_release_constants_bind_the_target_module():
    from release_constants import TARGET_MODULE, PHONE_SHA256
    assert TARGET_MODULE == candidate_builder.TARGET == 'ua_logistics_web.py'
    assert len(PHONE_SHA256) == 64 and all(c in '0123456789abcdef' for c in PHONE_SHA256)


if __name__ == '__main__':
    _tests = [v for k, v in sorted(globals().items()) if k.startswith('test_') and callable(v)]
    _failed = []
    for _fn in _tests:
        try:
            _fn()
            print('ok   ' + _fn.__name__)
        except Exception as _e:  # noqa: BLE001 — a test runner reports every failure, not just the first
            _failed.append(_fn.__name__)
            print('FAIL ' + _fn.__name__ + ': ' + repr(_e))
    print('%d passed, %d failed' % (len(_tests) - len(_failed), len(_failed)))
    sys.exit(1 if _failed else 0)

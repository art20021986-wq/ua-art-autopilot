"""Local tests for the NOTIF-SPLIT deployment layer — no PythonAnywhere, no Telegram, no live files.

Cover the write boundary and reversibility that make the live run safe: the module patch writes only the one-line
change and reads back; a drifted before-sha aborts BEFORE any write; restore puts the module byte-for-byte back; the
alerts.db split is reversible (a pre-write byte copy has no column); the candidate's patched bytes carry the EXACT
sentinel the remote verify greps for (cross-file invariant); and make_release stays behind the owner-approval gate
(install refuses while APPROVAL == 'PENDING') and the preview request never touches the real tasks/ tree.
"""
import importlib.util
import json
from pathlib import Path
import sqlite3
import sys

import pytest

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


@pytest.fixture()
def fake_root(tmp_path, monkeypatch):
    root = (tmp_path / 'Carix').resolve()
    root.mkdir()
    (root / candidate_builder.TARGET).write_bytes(MODULE_BODY)
    (root / candidate_builder.TARGET).chmod(0o644)
    monkeypatch.setattr(dr, 'ROOT', root)
    monkeypatch.setattr(dr, 'ALERTS_DB', root / 'auction_clients' / 'alerts.db')
    return root


def test_patched_bytes_carry_the_exact_sentinel_the_remote_verify_greps():
    # installed() greps for this exact byte string; candidate_builder must produce it, or verify is a false negative.
    patched = candidate_builder.build({candidate_builder.TARGET: MODULE_BODY})[candidate_builder.TARGET]
    assert b"(contact.get('logistics_group') or contact.get('chat_id'))" in patched
    assert dr.sha(patched) != dr.sha(MODULE_BODY)
    compile(patched, candidate_builder.TARGET, 'exec')


def test_apply_patch_writes_only_the_one_line_and_reads_back(fake_root):
    patched = candidate_builder.build({candidate_builder.TARGET: MODULE_BODY})[candidate_builder.TARGET]
    dr.apply_patch(fake_root, _plan(MODULE_BODY, patched))
    written = (fake_root / candidate_builder.TARGET).read_bytes()
    assert written == patched
    # exactly one line differs
    before = MODULE_BODY.decode().splitlines()
    after = written.decode().splitlines()
    assert len(before) == len(after)
    assert sum(1 for a, b in zip(before, after) if a != b) == 1


def test_apply_patch_aborts_before_write_on_before_sha_drift(fake_root):
    patched = candidate_builder.build({candidate_builder.TARGET: MODULE_BODY})[candidate_builder.TARGET]
    plan = _plan(MODULE_BODY, patched)
    plan['module_before_sha256'] = '0' * 64  # live file no longer matches the plan
    with pytest.raises(dr.DeploymentError) as error:
        dr.apply_patch(fake_root, plan)
    assert 'MODULE_DRIFT_AT_WRITE' in str(error.value)
    assert (fake_root / candidate_builder.TARGET).read_bytes() == MODULE_BODY  # untouched


def test_patched_module_bytes_refuses_double_patch(fake_root):
    patched = candidate_builder.build({candidate_builder.TARGET: MODULE_BODY})[candidate_builder.TARGET]
    with pytest.raises(candidate_builder.CandidateError) as error:
        dr.patched_module_bytes(patched)  # already patched -> must refuse
    assert 'ALREADY_PATCHED' in str(error.value)


def test_restore_module_puts_bytes_back(fake_root):
    backup = fake_root / 'backup'
    backup.mkdir()
    (backup / 'module-before').write_bytes(MODULE_BODY)
    patched = candidate_builder.build({candidate_builder.TARGET: MODULE_BODY})[candidate_builder.TARGET]
    (fake_root / candidate_builder.TARGET).write_bytes(patched)
    dr.restore_module(backup)
    assert (fake_root / candidate_builder.TARGET).read_bytes() == MODULE_BODY


def _alerts_db(path):
    with sqlite3.connect(str(path)) as conn:
        conn.execute('CREATE TABLE contacts (id INTEGER PRIMARY KEY, phone TEXT, chat_id INTEGER)')
        conn.execute("INSERT INTO contacts (id, phone, chat_id) VALUES (2, '+380992222002', -111), (3, '+10', -222)")
        conn.commit()


def test_write_split_is_reversible_via_byte_copy(fake_root):
    db = fake_root / 'auction_clients' / 'alerts.db'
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


def test_write_split_rejects_missing_contact(fake_root):
    db = fake_root / 'auction_clients' / 'alerts.db'
    db.parent.mkdir()
    _alerts_db(db)
    with pytest.raises(Exception):
        dr.write_split(999, -99999)  # no such contact -> apply_split verify fails, txn rolls back
    with sqlite3.connect(str(db)) as probe:
        # the whole transaction (ADD COLUMN included) rolled back -> schema fully reverted
        assert not notif_logic.has_logistics_column(probe)


def _load_make_release(monkeypatch):
    monkeypatch.chdir(REPO_ROOT)
    if str(REPO_ROOT / 'automation') not in sys.path:
        sys.path.insert(0, str(REPO_ROOT / 'automation'))
    spec = importlib.util.spec_from_file_location('notifsplit_make_release', HERE / 'make_release.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_make_release_install_is_gated_by_owner_approval(monkeypatch):
    mr = _load_make_release(monkeypatch)
    assert mr.APPROVAL == 'PENDING'
    recorded = []
    monkeypatch.setattr(mr, 'write', lambda *a, **k: recorded.append(a[0]))
    with pytest.raises(SystemExit):
        mr.install()          # no recorded «Да» basis -> refuse, write nothing
    assert recorded == []


def test_make_release_preview_targets_tmp_not_real_tasks(monkeypatch):
    mr = _load_make_release(monkeypatch)
    recorded = {}

    def _record(path, data, mode='x'):
        recorded[path] = data
        return path
    monkeypatch.setattr(mr, 'write', _record)
    out = mr.preview()
    assert out == 'tasks/requests/%s.json' % mr.PREVIEW_TASK
    value = json.loads(recorded[out])
    assert value['task_id'] == mr.PREVIEW_TASK
    assert value['production_required'] is False
    assert value['requested_min_class'] == 'STANDARD'
    assert value['read_only'] is False
    assert value['execution']['controller_path'] == 'cloud/notif_split_001/deployment_controller.py'
    assert value['changed_paths'] == ['cloud/notif_split_001/deployment_plan.json',
                                      'cloud/notif_split_001/deployment_preview.json']
    # preview() routes EVERY write through make_release.write (here stubbed): it performed exactly one write,
    # the request, and touched nothing else directly. (The committed tasks/requests/<PREVIEW_TASK>.json is a
    # separate launch artifact produced by a real `make_release preview` run, not by this stubbed call.)
    assert list(recorded) == [out]


def test_release_constants_bind_the_target_module():
    from release_constants import TARGET_MODULE, PHONE_SHA256
    assert TARGET_MODULE == candidate_builder.TARGET == 'ua_logistics_web.py'
    assert len(PHONE_SHA256) == 64 and all(c in '0123456789abcdef' for c in PHONE_SHA256)

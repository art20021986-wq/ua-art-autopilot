"""Local structural tests for the CRM-MONEY package — modules import cleanly, constants and scoping hold. No PA."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import candidate_builder as C  # noqa: E402
import release_constants as R  # noqa: E402
import deployment_transport as T  # noqa: E402
import deployment_remote as RE  # noqa: E402
import deployment_controller as CT  # noqa: E402


def test_task_ids_and_targets():
    assert R.PREVIEW_TASK.startswith('CRM-ROROSRV-')
    assert R.INSTALL_TASK.startswith('CRM-ROROSRV-')
    assert C.TARGETS == ('ua_logistics.py', 'ua_logistics_web.py')


def test_remote_targets_and_protected():
    assert RE.MODULES == C.TARGETS
    # the two files that are replaced are NOT in the protected (must-not-change) set
    assert 'ua_logistics.py' not in RE.PROTECTED_MODULES
    assert 'ua_logistics_web.py' not in RE.PROTECTED_MODULES
    # things the patched code relies on must stay byte-identical
    assert 'ua_site_roles.py' in RE.PROTECTED_MODULES
    assert 'ua_auction_web.py' in RE.PROTECTED_MODULES
    assert set(RE.MARKERS) == set(C.TARGETS)
    assert str(RE.LOGDB).endswith('logistics/logistics.db')


def test_transport_prefix_and_inbox():
    assert T.PREFIX == 'money'
    assert T.INBOX.endswith('cloud/crm_roroserver_001')


def test_controller_health_pages():
    assert '/video/logistika.html' in CT.EXPECTED
    assert '/video/logistika_work.html' in CT.EXPECTED
    assert CT.EXPECTED['/video/logistika.html'] == '/api/logistics/'


def test_transport_inbox_scoping():
    api = T.API('dummy-token')
    for bad in ('/home/Carix/elsewhere/x.json', T.INBOX + '/../escape.json'):
        try:
            api.file(bad, missing=True)
            assert False, 'expected INBOX_SCOPE for ' + bad
        except T.TransportError as e:
            assert 'INBOX_SCOPE' in str(e)


def test_transport_run_mode_guard():
    api = T.API('dummy-token')
    try:
        api.run('testnotify', '1', 'a' * 64)
        assert False, 'expected RUN_IDENTITY (mode not supported)'
    except T.TransportError as e:
        assert 'RUN_IDENTITY' in str(e)


def test_markers_are_the_builder_markers():
    assert RE.MARKERS['ua_logistics.py'] == C.STORE_MARKER
    assert RE.MARKERS['ua_logistics_web.py'] == C.WEB_MARKER


def test_collateral_integrity_tolerates_live_regeneration():
    """The collateral check must tolerate the live site rewriting pages (counters/freshness) and crm.db (leads) during
    the window, while still catching a vanished/emptied page or a corrupted/replaced crm.db. Regression for the two
    false-invariant HALTs (CRM_DB_CHANGED on apply, SITE_PAGE_CHANGED on rollback)."""
    import sqlite3
    import tempfile
    def _crm_db(path, rows):
        con = sqlite3.connect(str(path))
        con.execute('CREATE TABLE IF NOT EXISTS leads(id INTEGER PRIMARY KEY, data TEXT)')
        for i in range(rows):
            con.execute('INSERT INTO leads(data) VALUES (?)', ('x' * 50,))
        con.commit(); con.close()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / 'video').mkdir()
        page = root / 'video' / 'logistika.html'
        page.write_text('<html>counter=1</html>')
        crm = root / 'crm.db'
        _crm_db(crm, 20)
        old_root, old_dirs = RE.ROOT, RE.PAGE_DIRS
        try:
            RE.ROOT, RE.PAGE_DIRS = root, ('video',)
            pages0, crm0 = RE.pages_present(), RE.crm_integrity()
            # 1) legitimate live regeneration: page bytes change, crm.db grows (lead appended) -> MUST pass
            page.write_text('<html>counter=99 freshness=now</html>')
            _crm_db(crm, 30)
            RE.no_collateral_change(pages0, crm0, {})  # no raise
            assert RE.crm_intact(crm0)
            # 2) a page vanished -> MUST fail
            page.unlink()
            try:
                RE.no_collateral_change(pages0, crm0, {})
                assert False, 'expected SITE_PAGE_SET_CHANGED'
            except RE.DeploymentError as e:
                assert 'SITE_PAGE_SET_CHANGED' in str(e)
            # 3) crm.db corrupted/replaced (header gone) -> MUST fail
            page.write_text('<html>back</html>')
            crm.write_bytes(b'GARBAGE')
            assert not RE.crm_intact(crm0)
            try:
                RE.no_collateral_change(pages0, crm0, {})
                assert False, 'expected CRM_DB_CORRUPTED'
            except RE.DeploymentError as e:
                assert 'CRM_DB_CORRUPTED' in str(e)
        finally:
            RE.ROOT, RE.PAGE_DIRS = old_root, old_dirs


def test_money_invariant_semantic_not_byte():
    """logistics.db holds payments; the money patch adds a pay_declared table and only APPENDS confirmed payments
    (confirm_declared), never touching an existing payment row. Money is
    guarded by SEMANTICS: a NEW legit payment/order during the window is allowed, but losing/altering an existing
    payment or changing an existing order's paid total must fail. Guards against reintroducing the live-write race on
    money (stage 3)."""
    import sqlite3
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / 'logistics.db'
        con = sqlite3.connect(str(db))
        con.execute('CREATE TABLE orders(id INTEGER PRIMARY KEY, price REAL)')
        con.execute('CREATE TABLE payments(id INTEGER PRIMARY KEY, order_id INTEGER, amount REAL, part TEXT,'
                    ' confirmed_at TEXT, confirmed_by TEXT)')
        con.execute("INSERT INTO orders(id, price) VALUES (1, 5000)")
        con.execute("INSERT INTO payments VALUES (1, 1, 2000, 'deposit', '2026-12-01', 'owner')")
        con.commit()
        con.close()
        old = RE.LOGDB
        try:
            RE.LOGDB = db
            base = RE.money_baseline()
            assert base['present'] and '1' in base['payments'] and base['order_paid']['1'] == 2000.0
            # 1) a NEW legit payment + a new order -> MUST still be preserved (count is allowed to grow)
            con = sqlite3.connect(str(db))
            con.execute("INSERT INTO orders(id, price) VALUES (2, 3000)")
            con.execute("INSERT INTO payments VALUES (2, 1, 3000, 'final', '2026-12-27', 'owner')")
            con.commit(); con.close()
            assert RE.money_preserved(base), 'new payment/order must be allowed'
            # 2) ALTER an existing payment amount -> MUST fail
            con = sqlite3.connect(str(db))
            con.execute("UPDATE payments SET amount=1 WHERE id=1")
            con.commit(); con.close()
            assert not RE.money_preserved(base), 'altered existing payment must fail'
            # 3) DELETE an existing payment -> MUST fail
            con = sqlite3.connect(str(db))
            con.execute("UPDATE payments SET amount=2000 WHERE id=1")  # restore row
            con.execute("DELETE FROM payments WHERE id=1")
            con.commit(); con.close()
            assert not RE.money_preserved(base), 'deleted existing payment must fail'
        finally:
            RE.LOGDB = old


def test_server_markers_and_scope():
    # the candidate markers prove the CRM-ROROSRV-001 additive patch is present (one unique marker per module)
    assert C.STORE_MARKER == "def order_stage_set_date(order_id, stage, by, at=None, db=None):  # roro-server-v1"
    assert C.WEB_MARKER == "if action == 'order_stage_date':  # roro-server-v1"
    fx = Path(__file__).parent / 'fixtures'
    store_out = C.transform(C.STORE, (fx / 'ua_logistics.py.txt').read_text(encoding='utf-8'))
    web_out = C.transform(C.WEB, (fx / 'ua_logistics_web.py.txt').read_text(encoding='utf-8'))
    # store: per-order stage table + date fn + Ro-Ro un-container migration ADDED; container-route logic untouched
    assert store_out.count("CREATE TABLE IF NOT EXISTS order_stages (") == 1
    assert store_out.count("def order_stage_set_date(order_id, stage, by, at=None, db=None):  # roro-server-v1") == 1
    assert store_out.count("ON CONFLICT(order_id, stage) ") == 1
    assert store_out.count("def stage_done(") == 1
    assert store_out.count("def stage_set_date(container_id, stage, by, at=None, db=None):  # srv-stageupd-v1") == 1
    assert store_out.count("SCHEMA = 3") == 1 and store_out.count("SCHEMA = 2") == 0
    # money is untouched by this patch: payments still appended in exactly the same two functions
    assert store_out.count('INSERT INTO payments (order_id, amount, part, confirmed_at, confirmed_by)') == 2
    # web: a new 'order_stage_date' action is ADDED; existing actions + OWNERPAY gate stay
    assert web_out.count("if action == 'order_stage_date':  # roro-server-v1") == 1
    assert web_out.count("store.order_stage_set_date(data['id'], stage, by, at=data.get('at'))") == 1
    assert web_out.count("    if action == 'stage_date':  # srv-stageupd-v1") == 1
    assert web_out.count("    if action == 'stage':") == 1
    assert web_out.count("    if action == 'ready':") == 1
    assert "if action == 'pay' and not _roles.is_owner" in web_out
    # the install plan + controller declare the server-release scope
    assert RE.prepare.__doc__ is not None
    assert CT.AGENT == 'UAART-Server-Verify/1'


def test_spawn_selects_slot_by_kind():
    # always_on=True (install/rollback, controller has freed the slot) -> always_on/ endpoint; else -> schedule/.
    api = T.API('dummy-token')
    seen = {}

    def fake_request(method, endpoint, data=None, content_type=None, allowed=(200,)):
        seen['endpoint'] = endpoint
        return 201, b'{"id": 77}'

    api.request = fake_request
    assert api.spawn('cmd', 'desc', always_on=True) == ('always_on', 77)
    assert seen['endpoint'] == 'always_on/'
    assert api.spawn('cmd', 'desc', always_on=False) == ('schedule', 77)
    assert seen['endpoint'] == 'schedule/'


def test_run_fast_spawns_always_on_and_despawns():
    # run(fast=True) must spawn the worker as an always-on task (immediate start) and always despawn it, so no orphan
    # worker is left holding the slot the controller needs free to resume the bot.
    import json as _j
    api = T.API('dummy-token')
    seen = {}
    calls = {'n': 0}
    receipt = {'run_id': '5', 'mode': 'install', 'safe_to_stop': True, 'status': 'PASS'}

    def fake_file(path, missing=False):
        calls['n'] += 1
        return None if calls['n'] == 1 else _j.dumps(receipt).encode()

    def fake_spawn(command, description, always_on=False):
        seen['always_on'] = always_on
        return ('always_on' if always_on else 'schedule', 42)

    def fake_despawn(kind, trigger_id):
        seen['despawned'] = (kind, trigger_id)

    api.file, api.spawn, api.despawn = fake_file, fake_spawn, fake_despawn
    api.find_orphans = lambda run_id: []  # no leftover worker on a clean run
    out = api.run('install', '5', 'a' * 64, 'b' * 64, 'c' * 64, fast=True)
    assert seen['always_on'] is True, seen
    assert out['status'] == 'PASS'
    assert seen['despawned'] == ('always_on', 42), seen


def test_find_orphans_matches_run_and_never_bot():
    # strict match on this run_id + this package's bootstrap, on both endpoints; the live bot is never matched.
    api = T.API('dummy-token')
    boot = T.INBOX + '/' + T.PREFIX + '_bootstrap.py'

    def worker(tid, run, mode='install'):
        return {'id': tid, 'command': 'python3.10 ' + boot + ' --bundle ' + 'a' * 64
                + ' --run ' + run + ' --mode ' + mode + ' --plan  --backup '}

    always = [worker(T.BOT_ID, '5'),  # a command that looks like our worker but IS the bot -> must never match
              worker(900, '5'),       # our orphan for this run
              worker(901, '7'),       # a different run -> ignore
              {'id': 902, 'command': 'python3.10 /home/Carix/start_safe.py'}]  # unrelated task
    sched = [worker(910, '5', 'rollback'),  # our orphan on the schedule endpoint (any mode of this run)
             {'id': 903, 'command': 'python3.10 /home/Carix/autopilot_inbox/cloud/crm_routeui_001/routeui_bootstrap.py --run 5 --mode install'}]

    def fake_json(method, endpoint, fields=None, allowed=(200,)):
        return always if 'always_on' in endpoint else sched

    api.json = fake_json
    found = api.find_orphans('5')
    assert ('always_on', 900) in found and ('schedule', 910) in found, found
    assert all(tid != T.BOT_ID for _, tid in found), found           # the live bot is never a candidate
    assert all(tid not in (901, 902, 903) for _, tid in found), found  # other run / other package / unrelated untouched


def test_run_despawns_orphan_before_spawn():
    import json as _j
    api = T.API('dummy-token')
    events = []
    receipt = {'run_id': '5', 'mode': 'install', 'safe_to_stop': True, 'status': 'PASS'}
    calls = {'n': 0}

    def fake_file(path, missing=False):
        calls['n'] += 1
        return None if calls['n'] == 1 else _j.dumps(receipt).encode()

    api.find_orphans = lambda run_id: [('always_on', 900), ('schedule', 910)]
    api.spawn = lambda command, description, always_on=False: events.append(('spawn', always_on)) or ('always_on', 42)
    api.despawn = lambda kind, trigger_id: events.append(('despawn', kind, trigger_id))
    api.file = fake_file
    api.run('install', '5', 'a' * 64, 'b' * 64, 'c' * 64, fast=True)
    assert events[0] == ('despawn', 'always_on', 900) and events[1] == ('despawn', 'schedule', 910), events
    assert ('spawn', True) in events, events
    assert events.index(('spawn', True)) > events.index(('despawn', 'schedule', 910)), events


def test_controller_resume_only_when_known_good():
    # the failure-path backstop resumes the bot only for a confirmed-good module state; a dirty/unknown state is left
    # paused for the governed rollback/HALT to reconcile.
    resumed = {'n': 0}

    class FakeAPI:
        def set_bot(self, enabled):
            resumed['n'] += 1
            return {'id': T.BOT_ID, 'enabled': enabled, 'state': 'running'}

    api = FakeAPI()
    assert CT.resume_if_known_good(api, {'installed': True}) is not None       # clean install -> resume
    assert CT.resume_if_known_good(api, {'restored': True}) is not None        # clean restore -> resume
    assert CT.resume_if_known_good(api, None) is None                          # timeout/unknown -> stay paused
    assert CT.resume_if_known_good(api, {'restored': True, 'rollback_error': 'x'}) is None  # dirty -> stay paused
    assert resumed['n'] == 2


if __name__ == '__main__':
    _tests = [v for k, v in sorted(globals().items()) if k.startswith('test_') and callable(v)]
    _failed = []
    for _fn in _tests:
        try:
            _fn()
            print('ok   ' + _fn.__name__)
        except Exception as _e:  # noqa: BLE001
            _failed.append(_fn.__name__)
            print('FAIL ' + _fn.__name__ + ': ' + repr(_e))
    print('%d passed, %d failed' % (len(_tests) - len(_failed), len(_failed)))
    sys.exit(1 if _failed else 0)

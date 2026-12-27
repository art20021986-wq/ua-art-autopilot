"""Local unit tests for candidate_builder — the two money patches (ua_logistics.py + ua_logistics_web.py). No PA.

Fixtures (cloud/crm_money_001/fixtures/, kept as .py.txt so they are test data, not package modules): the CURRENT live
modules (post-docs), reconstructed by replaying the now-live CRM-DOCS transform on the CRM-DOCS reconstruction. Every
money anchor was independently confirmed count==1 (views count==2) in the token-redacted live capture (docs-adjusted)
before this package was built; the real live modules are additionally validated on PA by the read-only preview before
any install.

The behavioural test is the money dry-run: on a fresh DB built from the live store's own schema it proves the new
`pay_declared` table is additive, that confirmed `payments` stay append-only (never updated/deleted — the deploy money
invariant), that the editable cost and arbitrary declare->owner-confirm flow work, and that confirmation assigns the
route number by order exactly as before.
"""
import sys
import tempfile
import importlib.util
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import candidate_builder as C  # noqa: E402

_FIX = Path(__file__).parent / 'fixtures'
_STORE = _FIX / 'ua_logistics.py.txt'
_WEB = _FIX / 'ua_logistics_web.py.txt'


def _load(name, text):
    path = Path(tempfile.mkdtemp()) / (name + '.py')
    path.write_text(text, encoding='utf-8')
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ── store ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_store_patch_applies_and_compiles():
    src = _STORE.read_text(encoding='utf-8')
    out = C.transform_store(src)
    assert out.count('CREATE TABLE IF NOT EXISTS pay_declared (') == 1
    assert out.count('def declared(') == 1
    assert out.count('def _declared_list(') == 1
    assert out.count('def set_price(') == 1
    assert out.count('def declare_payment(') == 1
    assert out.count('def delete_declared(') == 1
    assert out.count('def confirm_declared(') == 1
    assert out.count("item['declared'] = declared(connection, row['id'])") == 2   # both order views
    assert out.count("item['declared_list'] = _declared_list(connection, row['id'])") == 2
    assert out.count(C.STORE_MARKER) == 1
    # confirm_declared is the ONLY payments writer besides the (now dead) confirm_payment; no third writer introduced
    assert out.count('INSERT INTO payments (order_id, amount, part, confirmed_at, confirmed_by)') == 2
    # additive: the money patch does NOT touch the SCHEMA value or add any ALTER TABLE of its own
    assert out.count('\nSCHEMA = ') == src.count('\nSCHEMA = ')
    assert out.count('ALTER TABLE') == src.count('ALTER TABLE')
    # the existing confirmed-payments writer is preserved (confirm_payment still there, now joined by confirm_declared)
    assert out.count('def confirm_payment(') == src.count('def confirm_payment(') == 1
    compile(out, 'ua_logistics.py', 'exec')


def test_store_already_patched():
    out = C.transform_store(_STORE.read_text(encoding='utf-8'))
    try:
        C.transform_store(out)
        assert False, 'expected CandidateError'
    except C.CandidateError as e:
        assert 'STORE_ALREADY_PATCHED' in str(e)


def test_store_anchor_missing_aborts():
    try:
        C.transform_store("def nothing():\n    return 1\n")
        assert False, 'expected CandidateError'
    except C.CandidateError as e:
        assert 'STORE_ANCHOR' in str(e)


# ── web ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_web_patch_applies_and_compiles():
    out = C.transform_web(_WEB.read_text(encoding='utf-8'))
    assert out.count("'doc_delete', 'price', 'declare', 'declare_delete')") == 1
    assert out.count("if action == 'price':") == 1
    assert out.count('store.set_price(') == 1
    assert out.count("if action == 'declare':") == 1
    assert out.count('store.declare_payment(') == 1
    assert out.count("if action == 'declare_delete':") == 1
    assert out.count('store.delete_declared(') == 1
    assert out.count('store.confirm_declared(') == 1
    assert out.count('store.confirm_payment(') == 0                 # the 'pay' branch is repurposed to confirm_declared
    assert out.count("    if action == 'pay':") == 1                # the owner-only pay dispatch survives
    compile(out, 'ua_logistics_web.py', 'exec')


def test_web_already_patched():
    out = C.transform_web(_WEB.read_text(encoding='utf-8'))
    try:
        C.transform_web(out)
        assert False, 'expected CandidateError'
    except C.CandidateError as e:
        assert 'WEB_ALREADY_PATCHED' in str(e)


def test_web_anchor_missing_aborts():
    try:
        C.transform_web("STAFF_POST = ('pay',)\n")
        assert False, 'expected CandidateError'
    except C.CandidateError as e:
        assert 'WEB_ANCHOR' in str(e)


def test_build_returns_both_modules_changed():
    sources = {'ua_logistics.py': _STORE.read_bytes(), 'ua_logistics_web.py': _WEB.read_bytes()}
    out = C.build(sources)
    assert set(out) == {'ua_logistics.py', 'ua_logistics_web.py'}
    for name in out:
        assert out[name] != sources[name]
        assert C.sha(out[name]) != C.sha(sources[name])
        compile(out[name], name, 'exec')


# ── behavioural: the money dry-run (fresh DB from the live schema) ────────────────────────────────────────────────────
def _payments(store, db, oid):
    with store._connect(db) as c:
        return [dict(r) for r in c.execute('SELECT * FROM payments WHERE order_id = ? ORDER BY id', (oid,))]


def test_money_flow_and_invariants():
    store = _load('ua_logistics_money', C.transform_store(_STORE.read_text(encoding='utf-8')))
    db = str(Path(tempfile.mkdtemp()) / 'logistics.db')
    with store._connect(db) as c:
        oid = c.execute("INSERT INTO orders (phone,name,car,vin,origin,dest,price,created_at,created_by)"
                        " VALUES (?,?,?,?,?,?,?,?,?)",
                        ('+380111', 'Тест', 'BMW', 'VIN', 'Поти', 'odesa', 1700, store.now(), '+380999')).lastrowid
        # a pre-existing CONFIRMED payment that must never be touched (the money invariant baseline)
        c.execute("INSERT INTO payments (order_id,amount,part,confirmed_at,confirmed_by) VALUES (?,?,?,?,?)",
                  (oid, 200, '1/2', store.now(), '+380owner'))
    base = _payments(store, db, oid)
    assert len(base) == 1 and base[0]['amount'] == 200

    # editable cost: set_price changes orders.price, touches no payment
    assert store.set_price(oid, 1900, '+380mgr', db=db) == 1900
    with store._connect(db) as c:
        assert c.execute('SELECT price FROM orders WHERE id=?', (oid,)).fetchone()['price'] == 1900
    assert _payments(store, db, oid) == base                       # payments unchanged by set_price

    # arbitrary declares by staff -> pay_declared only; confirmed total (paid) unchanged
    store.declare_payment(oid, 500, '+380mgr', db=db)
    typo = store.declare_payment(oid, 500000, '+380mgr', db=db)    # a staff typo: 500000 instead of 500
    store.declare_payment(oid, 350, '+380mgr', db=db)
    with store._connect(db) as c:
        assert store.declared(c, oid) == 500850                     # 500 + 500000 (typo) + 350
        assert store.paid(c, oid) == 200                           # still only the baseline confirmed payment
    assert _payments(store, db, oid) == base                       # declaring never writes to payments

    # delete_declared removes the PENDING typo BEFORE confirmation -> it never becomes a confirmed payment
    gone = store.delete_declared(typo, '+380mgr', db=db)
    assert gone['amount'] == 500000
    with store._connect(db) as c:
        assert store.declared(c, oid) == 850                       # back to 500 + 350
        assert [d['amount'] for d in store._declared_list(c, oid)] == [500, 350]
    assert _payments(store, db, oid) == base                       # delete_declared never touches confirmed payments
    try:
        store.delete_declared(typo, '+380mgr', db=db)              # deleting a gone row is refused (idempotent)
        assert False, 'expected Refused'
    except store.Refused:
        pass

    # owner confirm: one new append to payments == sum of declared; queue cleared; route number assigned
    res = store.confirm_declared(oid, '+380owner', db=db)
    assert res['amount'] == 850
    after = _payments(store, db, oid)
    assert after[:1] == base                                       # the original row is byte-identical (append-only)
    assert len(after) == 2 and after[1]['amount'] == 850 and after[1]['part'] == 'manual'
    with store._connect(db) as c:
        assert store.declared(c, oid) == 0                         # declared queue emptied
        assert store.paid(c, oid) == 1050                          # 200 + 850 confirmed
        rno = c.execute('SELECT route_no FROM orders WHERE id=?', (oid,)).fetchone()['route_no']
        assert rno is not None and rno >= 1                        # first confirmation assigns the route number

    # confirming again with nothing declared is refused (idempotent, no phantom payment / no double credit)
    try:
        store.confirm_declared(oid, '+380owner', db=db)
        assert False, 'expected Refused'
    except store.Refused:
        pass
    assert _payments(store, db, oid) == after                      # still exactly two rows

    # a later declare + confirm appends again, route number stays the same (assigned once, by order)
    store.declare_payment(oid, 300, '+380mgr', db=db)
    store.confirm_declared(oid, '+380owner', db=db)
    with store._connect(db) as c:
        assert store.paid(c, oid) == 1350
        assert c.execute('SELECT route_no FROM orders WHERE id=?', (oid,)).fetchone()['route_no'] == rno

    # guards: non-positive / over-cap amounts and price are refused
    for bad in (0, -5, 10000001):
        try:
            store.declare_payment(oid, bad, '+380mgr', db=db); assert False
        except store.Refused:
            pass
        try:
            store.set_price(oid, bad, '+380mgr', db=db); assert False
        except store.Refused:
            pass


def test_order_view_exposes_paid_and_declared():
    store = _load('ua_logistics_money2', C.transform_store(_STORE.read_text(encoding='utf-8')))
    db = str(Path(tempfile.mkdtemp()) / 'logistics.db')
    with store._connect(db) as c:
        oid = c.execute("INSERT INTO orders (phone,name,car,vin,origin,dest,price,created_at,created_by)"
                        " VALUES (?,?,?,?,?,?,?,?,?)",
                        ('+380111', 'Тест', 'BMW', 'VIN', 'Поти', 'odesa', 1700, store.now(), '+380999')).lastrowid
    store.declare_payment(oid, 400, '+380mgr', db=db)
    board = store.staff_view(db=db)
    order = [o for o in board['orders'] if o['id'] == oid][0]
    assert order['paid'] == 0 and order['declared'] == 400        # declared shown separately from confirmed paid
    assert [d['amount'] for d in order['declared_list']] == [400]  # the pending list the UI shows with delete buttons
    store.confirm_declared(oid, '+380owner', db=db)
    board = store.staff_view(db=db)
    order = [o for o in board['orders'] if o['id'] == oid][0]
    assert order['paid'] == 400 and order['declared'] == 0 and order['declared_list'] == []


# ── behavioural: the OWNERPAY owner-only gate still blocks a non-owner 'pay' AFTER the money repurpose ────────────────
def _gated_money_web():
    """The live web has an OWNERPAY gate in handle() that the reconstruction lacks; reinsert the EXACT live gate
    (and the `(real or client)` dispatch + the `_roles` import), then apply the money patch on top — so we can drive
    the real dispatch at runtime and prove the repurpose of 'pay' did not open confirmation to non-owners."""
    web = _WEB.read_text(encoding='utf-8')
    web = web.replace(
        "            return '200 OK', staff_action(action, data, real)\n        return '404 Not Found', {'error': 'not_found'}",
        "            if action == 'pay' and not _roles.is_owner((real or client)['phone']):\n"
        "                return '403 Forbidden', {'error': 'owner_only'}\n"
        "            return '200 OK', staff_action(action, data, (real or client))\n"
        "        return '404 Not Found', {'error': 'not_found'}", 1)
    web = web.replace(
        "        client, real = self.users(environ)\n        if client is None:\n            return '401 Unauthorized', {'error': 'login'}",
        "        client, real = self.users(environ)\n        import ua_site_roles as _roles\n"
        "        if client is None:\n            return '401 Unauthorized', {'error': 'login'}", 1)
    assert web.count("if action == 'pay' and not _roles.is_owner((real or client)['phone']):") == 1
    return C.transform_web(web)


def test_owner_only_pay_gate_survives_money_patch():
    import io
    import types
    mod_text = _gated_money_web()
    assert mod_text.count("{'error': 'owner_only'}") == 1            # the OWNERPAY gate survived the money patch verbatim
    assert mod_text.count('store.confirm_declared(') == 1 and mod_text.count('store.confirm_payment(') == 0

    class Refused(Exception):
        pass

    class ReachedConfirm(Exception):
        pass

    calls = {'confirm': 0}
    store_stub = types.ModuleType('ua_logistics')
    store_stub.Refused = Refused
    store_stub.now = lambda: '2026-12-27T00:00:00+02:00'
    store_stub.order = lambda oid: {'id': oid, 'route_no': 1, 'price': 1700, 'phone': '+380111', 'car': 'x',
                                    'vin': 'xxxxxx', 'origin': 'Поти', 'dest': 'odesa'}
    def _confirm(oid, by):
        calls['confirm'] += 1
        raise ReachedConfirm()                                       # reaching the single payments writer is the signal
    store_stub.confirm_declared = _confirm
    roles_stub = types.ModuleType('ua_site_roles')
    roles_stub.is_owner = lambda phone: phone == '+380owner'

    saved = {k: sys.modules.get(k) for k in ('ua_logistics', 'ua_site_roles')}
    sys.modules['ua_logistics'] = store_stub
    sys.modules['ua_site_roles'] = roles_stub
    try:
        mod = _load('ua_logistics_web', mod_text)                    # importlib loader (no exec/eval builtin)
        app = mod.LogisticsApp(lambda e, s: None)

        def drive(owner):
            phone = '+380owner' if owner else '+380mgr'
            app.users = lambda environ: ({'phone': phone}, {'phone': phone, 'role': 'manager'})
            body = b'{"id": 1}'
            environ = {'REQUEST_METHOD': 'POST', 'HTTP_ORIGIN': mod.ORIGIN,
                       'CONTENT_TYPE': 'application/json', 'CONTENT_LENGTH': str(len(body)),
                       'wsgi.input': io.BytesIO(body)}
            return app.handle('pay', environ)

        # non-owner manager -> blocked by the gate BEFORE confirm_declared is ever called
        status, payload = drive(owner=False)
        assert status == '403 Forbidden' and payload == {'error': 'owner_only'}, (status, payload)
        assert calls['confirm'] == 0, 'confirm_declared must not be reachable by a non-owner'
        # owner -> passes the gate and reaches confirm_declared (the only payments writer)
        try:
            drive(owner=True)
            assert False, 'owner pay should have reached confirm_declared'
        except ReachedConfirm:
            pass
        assert calls['confirm'] == 1
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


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

"""Local unit tests for candidate_builder — the CRM-ROROSRV-001 additive backend patch (ua_logistics.py +
ua_logistics_web.py): Ro-Ro route stages stored PER ORDER (no container).

Fixtures (fixtures/*.py.txt): the CURRENT live modules (store captured byte-exact; web with its bot-token literals
replaced by compilable placeholders — those lines are outside every patch anchor). Both fixtures are valid Python, so
these tests both check the transform at the string level (anchors land exactly once, markers present, nothing else
dropped) AND import the patched store to exercise the new behaviour on a throwaway SQLite DB.
"""
import ast
import importlib.util
import os
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import candidate_builder as C  # noqa: E402

_FIX = Path(__file__).parent / 'fixtures'
_STORE = (_FIX / 'ua_logistics.py.txt').read_text(encoding='utf-8')
_WEB = (_FIX / 'ua_logistics_web.py.txt').read_text(encoding='utf-8')


def _patched_store():
    return C.transform(C.STORE, _STORE)


def _load_store():
    out = C.build({C.STORE: _STORE.encode('utf-8'), C.WEB: _WEB.encode('utf-8')})
    d = tempfile.mkdtemp()
    path = os.path.join(d, 'store_patched.py')
    open(path, 'wb').write(out[C.STORE])
    spec = importlib.util.spec_from_file_location('store_patched_roro', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_store_edits_land_and_valid_python():
    out = _patched_store()
    ast.parse(out)  # the patched module must be valid Python
    assert out.count('SCHEMA = 3') == 1 and out.count('SCHEMA = 2') == 0
    assert out.count('CREATE TABLE IF NOT EXISTS order_stages (') == 1
    assert out.count('def order_stage_set_date(order_id, stage, by, at=None, db=None):  # roro-server-v1') == 1
    assert out.count("item['ostages'] = {str(s['stage']): s['done_at'] for s in connection.execute(  # roro-server-v1") == 1
    assert out.count("            if (_r['route_type'] or '') == 'Ro-Ro':\n                raise Refused('roro')") == 1
    # one-time migration is guarded by the stored schema version
    assert out.count("if _cur is not None and str(_cur[0]).isdigit() and int(_cur[0]) < 3:") == 1
    assert out.count("UPDATE orders SET container_id = NULL WHERE route_type = 'Ro-Ro' ") == 1
    # existing container-route logic stays intact
    assert out.count('def stage_done(') == 1
    assert out.count('def form_container(order_ids, by, db=None):') == 1
    assert out.count('def _need_media(connection, stage, order_id=None, container_id=None):') == 1
    assert out.count('def stage_set_date(container_id, stage, by, at=None, db=None):  # srv-stageupd-v1') == 1  # stageupd kept
    # money append sites untouched
    assert out.count('INSERT INTO payments (order_id, amount, part, confirmed_at, confirmed_by)') == 2


def test_web_adds_order_stage_action():
    out = C.transform(C.WEB, _WEB)
    ast.parse(out)
    assert out.count("if action == 'order_stage_date':  # roro-server-v1") == 1
    assert out.count("store.order_stage_set_date(data['id'], stage, by, at=data.get('at'))") == 1
    assert out.count("    if action == 'stage_date':  # srv-stageupd-v1") == 1  # stageupd action kept
    assert out.count("    if action == 'ready':") == 1
    assert out.count("    if action == 'stage':") == 1


def test_markers_unique_and_absent_from_source():
    sout = _patched_store()
    wout = C.transform(C.WEB, _WEB)
    assert C.STORE_MARKER not in _STORE and sout.count(C.STORE_MARKER) == 1
    assert C.WEB_MARKER not in _WEB and wout.count(C.WEB_MARKER) == 1


def test_already_patched_guard():
    for name, src in ((C.STORE, _STORE), (C.WEB, _WEB)):
        out = C.transform(name, src)
        try:
            C.transform(name, out)
        except C.CandidateError as e:
            assert 'ALREADY_PATCHED' in str(e)
        else:
            raise AssertionError('expected ALREADY_PATCHED for ' + name)


def test_anchor_missing_aborts():
    for name in (C.STORE, C.WEB):
        try:
            C.transform(name, 'def nothing():\n    return 1\n')
        except C.CandidateError:
            pass
        else:
            raise AssertionError('expected anchor abort for ' + name)


def test_build_returns_both_modules():
    out = C.build({C.STORE: _STORE.encode('utf-8'), C.WEB: _WEB.encode('utf-8')})
    assert sorted(out) == ['ua_logistics.py', 'ua_logistics_web.py']
    assert out[C.STORE] != _STORE.encode('utf-8') and out[C.WEB] != _WEB.encode('utf-8')


def _seed(st, db):
    with closing(st._connect(db)) as c, c:
        pass
    con = sqlite3.connect(db)
    con.execute("UPDATE meta SET value='2' WHERE key='schema'")
    con.execute("INSERT INTO containers(id,formed_at,formed_by) VALUES (10,'t','x')")            # empty after -> delete
    con.execute("INSERT INTO containers(id,formed_at,formed_by,gps) VALUES (12,'t','x','GEO')")  # active -> keep
    con.execute("INSERT INTO orders(id,phone,name,car,vin,origin,dest,price,created_at,created_by,container_id,"
                "accepted_at,route_type) VALUES (1,'p','N','C','V','Rustavi','Odesa',1000,'t','x',10,'t','Ro-Ro')")
    con.execute("INSERT INTO orders(id,phone,name,car,vin,origin,dest,price,created_at,created_by,container_id,"
                "accepted_at,route_type) VALUES (2,'p','N','C','V','Poti','Odesa',1000,'t','x',12,'t','')")
    con.commit()
    con.close()


def test_migration_unforms_roro_only():
    st = _load_store()
    d = tempfile.mkdtemp()
    db = os.path.join(d, 't.db')
    _seed(st, db)
    with closing(st._connect(db)) as c, c:  # trigger the one-time migration
        pass
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    assert con.execute('SELECT container_id FROM orders WHERE id=1').fetchone()[0] is None        # Ro-Ro un-assigned
    assert con.execute('SELECT container_id FROM orders WHERE id=2').fetchone()[0] == 12          # normal order kept
    assert con.execute('SELECT COUNT(*) FROM containers WHERE id=10').fetchone()[0] == 0          # empty -> deleted
    assert con.execute('SELECT COUNT(*) FROM containers WHERE id=12').fetchone()[0] == 1          # active -> kept
    assert con.execute("SELECT value FROM meta WHERE key='schema'").fetchone()[0] == '3'
    con.close()
    # idempotent second run does not raise
    with closing(st._connect(db)) as c, c:
        pass


def test_per_order_stage_date_and_media_roro_only():
    st = _load_store()
    d = tempfile.mkdtemp()
    db = os.path.join(d, 't.db')
    _seed(st, db)
    with closing(st._connect(db)) as c, c:
        pass
    # per-order date works for the Ro-Ro order, refused for the plain order
    st.order_stage_set_date(1, 2, 'Зина', at='2026-12-20', db=db)
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    r = con.execute('SELECT done_at,done_by FROM order_stages WHERE order_id=1 AND stage=2').fetchone()
    assert r['done_at'] == '2026-12-20' and r['done_by'] == 'Зина'
    con.close()
    try:
        st.order_stage_set_date(2, 2, 'x', db=db)
    except st.Refused:
        pass
    else:
        raise AssertionError('plain order must be refused')
    # media: Ro-Ro order on a middle stage is allowed; plain order on a middle stage is refused
    assert st.add_media(2, 'photo', '', 'f', 10, 'image/jpeg', 'Зина', order_id=1, db=db)
    try:
        st.add_media(2, 'photo', '', 'f', 10, 'image/jpeg', 'x', order_id=2, db=db)
    except st.Refused:
        pass
    else:
        raise AssertionError('plain order middle-stage media must be refused')
    # ostages surfaces in the board light view
    order1 = [o for o in st.staff_view(db=db)['orders'] if o['id'] == 1][0]
    assert '2' in order1['ostages']


def test_form_container_refuses_roro():
    st = _load_store()
    d = tempfile.mkdtemp()
    db = os.path.join(d, 't.db')
    _seed(st, db)
    with closing(st._connect(db)) as c, c:
        pass
    try:
        st.form_container([1], 'x', db=db)   # order 1 is Ro-Ro, now container-less + accepted
    except st.Refused:
        pass
    else:
        raise AssertionError('Ro-Ro order must not be containerised')


if __name__ == '__main__':
    _t = [v for k, v in sorted(globals().items()) if k.startswith('test_') and callable(v)]
    _f = []
    for _fn in _t:
        try:
            _fn()
            print('ok   ' + _fn.__name__)
        except Exception as _e:  # noqa: BLE001
            _f.append(_fn.__name__)
            print('FAIL ' + _fn.__name__ + ': ' + repr(_e))
    print('%d passed, %d failed' % (len(_t) - len(_f), len(_f)))
    sys.exit(1 if _f else 0)

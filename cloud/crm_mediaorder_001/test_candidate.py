"""Local unit + functional tests for candidate_builder — CRM-MEDIAORDER (manager photo/video reorder).

Fixtures (cloud/crm_mediaorder_001/fixtures/*.py.txt): ua_logistics.py is the EXACT current live store (captured read-only
by CRM-RORODIAG-SRCDUMP); ua_logistics_web.py is the current live web (post STAFF_POST fix). Both are valid Python, so
these tests transform, compile, and functionally exercise reorder_media on a throwaway SQLite DB.
"""
import importlib.util
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import candidate_builder as C  # noqa: E402

_FIX = Path(__file__).parent / 'fixtures'
_STORE = (_FIX / 'ua_logistics.py.txt').read_text(encoding='utf-8')
_WEB = (_FIX / 'ua_logistics_web.py.txt').read_text(encoding='utf-8')


def test_store_patch_compiles_and_marks():
    out = C.transform_store(_STORE)
    compile(out, 'ua_logistics.py', 'exec')
    assert out.count("connection.execute('ALTER TABLE media ADD COLUMN pos INTEGER')") == 1
    assert out.count("ORDER BY COALESCE(pos, id), id' % where") == 1       # _media_list reordered
    assert out.count(C.STORE_MARKER) == 1                                  # reorder_media added
    assert out.count("ALTER TABLE orders ADD COLUMN %s TEXT NOT NULL DEFAULT ''") == 1  # route migration kept
    assert out.count('def delete_media(media_id, db=None):') == 1
    assert out.count('CREATE TABLE IF NOT EXISTS media') == 1
    # money invariant: payments INSERTed in exactly the same two functions
    assert out.count('INSERT INTO payments (order_id, amount, part, confirmed_at, confirmed_by)') == 2


def test_web_patch_compiles_whitelists_and_routes():
    out = C.transform_web(_WEB)
    compile(out, 'ua_logistics_web.py', 'exec')
    assert out.count("'stage_date', 'media_order')") == 1                  # STAFF_POST whitelists the action
    assert out.count(C.WEB_MARKER) == 1                                    # staff_action branch
    assert out.count("store.reorder_media(data['id'], data.get('dir'), by)") == 1
    assert out.count('store.confirm_declared(') == 1                       # owner-only pay flow untouched
    assert out.count('STAFF_POST = (') == 1


def test_already_patched_guard():
    for name, fn in ((C.STORE, C.transform_store), (C.WEB, C.transform_web)):
        patched = fn(_STORE if name == C.STORE else _WEB)
        try:
            fn(patched)
        except C.CandidateError as e:
            assert 'ALREADY_PATCHED' in str(e)
        else:
            raise AssertionError('expected ALREADY_PATCHED for ' + name)


def _load_patched_store():
    code = C.build({C.STORE: _STORE.encode('utf-8'), C.WEB: _WEB.encode('utf-8')})[C.STORE]
    d = tempfile.mkdtemp()
    path = os.path.join(d, 'ua_logistics.py')
    open(path, 'wb').write(code)
    spec = importlib.util.spec_from_file_location('ua_logistics_mordtest', path)
    module = importlib.util.module_from_spec(spec)
    sys.modules['ua_logistics_mordtest'] = module
    spec.loader.exec_module(module)
    return module, os.path.join(d, 't.db')


def test_reorder_media_functional():
    store, dbp = _load_patched_store()
    store.DB = Path(dbp)
    connection = store._connect(dbp)
    connection.execute("INSERT INTO orders (id,phone,name,car,vin,origin,dest,price,created_at,created_by) "
                       "VALUES (1,'p','N','car','vin','Поти','odesa',1000,'t','by')")
    for i in range(1, 5):
        connection.execute("INSERT INTO media (id,order_id,stage,kind,label,file,size,mime,at,by) "
                           "VALUES (?,1,1,'photo',?,'f',1,'image/jpeg','t','by')", (i, 'slot%d' % i))
    connection.commit()
    assert 'pos' in [r[1] for r in connection.execute('PRAGMA table_info(media)')]
    connection.close()

    def order():
        c = store._connect(dbp)
        ids = [x['id'] for x in c.execute("SELECT id FROM media WHERE order_id=1 AND stage=1 "
                                          "ORDER BY COALESCE(pos,id),id")]
        c.close()
        return ids
    assert order() == [1, 2, 3, 4]
    store.reorder_media(3, 'up', 'mgr', db=dbp)
    assert order() == [1, 3, 2, 4]
    store.reorder_media(4, 'down', 'mgr', db=dbp)   # already last → no change
    assert order() == [1, 3, 2, 4]
    store.reorder_media(1, 'down', 'mgr', db=dbp)
    assert order() == [3, 1, 2, 4]


if __name__ == '__main__':
    _t = [v for k, v in sorted(globals().items()) if k.startswith('test_') and callable(v)]
    _f = []
    for _fn in _t:
        try:
            _fn()
            print('ok   ' + _fn.__name__)
        except Exception as _e:  # noqa: BLE001
            import traceback
            _f.append(_fn.__name__)
            print('FAIL ' + _fn.__name__ + ': ' + repr(_e))
            traceback.print_exc()
    print('%d passed, %d failed' % (len(_t) - len(_f), len(_f)))
    sys.exit(1 if _f else 0)

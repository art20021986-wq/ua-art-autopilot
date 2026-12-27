"""Local unit tests for candidate_builder — the two documents patches (ua_logistics.py + ua_logistics_web.py). No PA.

Fixtures (cloud/crm_docs_001/fixtures/, kept as .py.txt so they are test data, not package modules):
  • ua_logistics.py.txt      — the EXACT live store (post-route, sha 7f3a5603), reconstructed by replaying the route
    transform on the byte-identical repo base; it matches the live store, so it is the real fixture for the store patch.
  • ua_logistics_web.py.txt  — a compilable reconstruction of the live web module carrying the exact anchors the web
    patch needs (every anchor was independently confirmed count==1 in the token-redacted live web capture LOGISTSRC-20261227).
The real live modules are additionally validated on PA by the read-only preview before any install.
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
    out = C.transform_store(_STORE.read_text(encoding='utf-8'))
    assert out.count('CREATE TABLE IF NOT EXISTS documents (') == 1
    assert out.count('def add_document(') == 1
    assert out.count('def document(') == 1
    assert out.count('def delete_document(') == 1
    assert out.count('def may_see_document(') == 1
    assert out.count('def _doc_list(') == 1
    assert out.count("item['docs'] = _doc_list(connection, row['id'])") == 2   # both order views
    assert out.count(C.STORE_MARKER) == 1
    # additive: the documents patch does NOT touch the SCHEMA value or add any ALTER TABLE of its own
    src = _STORE.read_text(encoding='utf-8')
    assert out.count('\nSCHEMA = ') == src.count('\nSCHEMA = ')
    assert out.count('ALTER TABLE') == src.count('ALTER TABLE')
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
    assert out.count("'document': 25 * 1024 * 1024") == 1
    assert out.count("'media_delete', 'route', 'doc_delete')") == 1
    assert out.count("if action == 'doc_delete':") == 1
    assert out.count('store.delete_document(') == 1
    assert out.count('def save_document(') == 1
    assert out.count("if action == 'upload_doc':") == 1
    assert out.count('save_document(environ') == 1
    assert out.count("action.startswith('doc/')") == 1
    assert out.count('def doc_file(') == 1
    assert out.count('store.may_see_document(') == 1
    assert out.count("    if action == 'route':") == 1          # the route dispatch survives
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


# ── behavioural: the patched store's document functions work and leave money/media intact ────────────────────────────
def test_store_document_functions_and_invariants():
    store = _load('ua_logistics_docs', C.transform_store(_STORE.read_text(encoding='utf-8')))
    db = str(Path(tempfile.mkdtemp()) / 'logistics.db')
    with store._connect(db) as c:
        oid = c.execute("INSERT INTO orders (phone,name,car,vin,origin,dest,price,created_at,created_by,route_no)"
                        " VALUES (?,?,?,?,?,?,?,?,?,?)",
                        ('+380111', 'Тест', 'BMW', 'VIN', 'Поти', 'odesa', 5000, store.now(), '+380999', 1)).lastrowid
        c.execute("INSERT INTO payments (order_id,amount,part,confirmed_at,confirmed_by) VALUES (?,?,?,?,?)",
                  (oid, 2500, '1/2', store.now(), '+380999'))
    did = store.add_document(oid, 'Договор.pdf', 'doc_x.pdf', 2048, 'application/pdf', '+380999', db=db)
    doc = store.document(did, db=db)
    assert doc['filename'] == 'Договор.pdf' and doc['order_id'] == oid and doc['size'] == 2048
    with store._connect(db) as c:
        assert [d['id'] for d in store._doc_list(c, oid)] == [did]
        assert store.paid(c, oid) == 2500                       # money invariant: documents never touch payments
    assert store.may_see_document('+380111', doc, db=db) is True
    assert store.may_see_document('+380999999', doc, db=db) is False
    assert store.delete_document(did, db=db)['file'] == 'doc_x.pdf'
    assert store.document(did, db=db) is None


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

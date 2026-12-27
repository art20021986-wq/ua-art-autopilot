"""CRM-DOCS dry-run: prove the additive `documents` table is created lazily on the first connect of the patched store,
that every existing table (orders / payments / media / containers / stages) stays byte-identical, that meta/schema is
untouched, that the paid total is unchanged (money invariant), and that add/get/list/may_see/delete + the order view
all work. Run: python3 cloud/crm_docs_001/dryrun_migration.py  ->  prints "DRY-RUN PASSED" and exits 0.
"""
import importlib.util as u, tempfile, hashlib, sqlite3, sys, os

ROOT = os.path.dirname(os.path.abspath(__file__))


def load(name, path):
    s = u.spec_from_file_location(name, path); m = u.module_from_spec(s); s.loader.exec_module(m); return m


def main():
    cb = load('cb', os.path.join(ROOT, 'candidate_builder.py'))
    d = tempfile.mkdtemp()
    src = open(os.path.join(ROOT, 'fixtures', 'ua_logistics.py')).read()
    open(d + '/pre.py', 'w').write(src)
    open(d + '/post.py', 'w').write(cb.transform_store(src))
    pre = load('pre', d + '/pre.py'); post = load('post', d + '/post.py')
    db = d + '/logistics.db'
    with pre._connect(db) as c:
        oid = c.execute("INSERT INTO orders (phone,name,car,vin,origin,dest,price,created_at,created_by,route_no,route_type,europort)"
                        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                        ('+380111222333', 'Тест', 'BMW X5', 'WBA12345', 'Поти', 'odesa', 5000, pre.now(), '+380999', 1, 'Ro-Ro', 'Варна')).lastrowid
        c.execute("INSERT INTO payments (order_id,amount,part,confirmed_at,confirmed_by) VALUES (?,?,?,?,?)", (oid, 2500, '1/2', pre.now(), '+380999'))
        c.execute("INSERT INTO media (order_id,stage,kind,label,file,size,mime,at,by) VALUES (?,?,?,?,?,?,?,?,?)",
                  (oid, 1, 'photo', '', 'x.jpg', 100, 'image/jpeg', pre.now(), '+380999'))

    def snap(conn):
        s = {}
        for t in ('orders', 'payments', 'media', 'containers', 'stages'):
            rows = list(conn.execute('SELECT * FROM %s ORDER BY rowid' % t))
            s[t] = hashlib.sha256(repr([tuple(r) for r in rows]).encode()).hexdigest()[:12]
        s['meta'] = dict(conn.execute("SELECT key,value FROM meta"))
        s['tables'] = sorted(r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'"))
        return s

    with sqlite3.connect(db) as c:
        c.row_factory = sqlite3.Row; before = snap(c)
    with post._connect(db) as c:
        pass
    with sqlite3.connect(db) as c:
        c.row_factory = sqlite3.Row; after = snap(c)
    for t in ('orders', 'payments', 'media', 'containers', 'stages'):
        assert before[t] == after[t], 'MUTATED ' + t
    assert before['meta'] == after['meta'], 'meta changed'
    assert 'documents' in after['tables'] and 'documents' not in before['tables'], after['tables']

    did = post.add_document(oid, 'Договор №7.pdf', 'doc_abc.pdf', 2048, 'application/pdf', '+380999', db=db)
    doc = post.document(did, db=db)
    assert doc['order_id'] == oid and doc['filename'] == 'Договор №7.pdf' and doc['size'] == 2048, doc
    with post._connect(db) as c:
        lst = post._doc_list(c, oid)
    assert len(lst) == 1 and lst[0]['filename'] == 'Договор №7.pdf' and lst[0]['id'] == did, lst
    assert post.may_see_document('+380111222333', doc, db=db) is True
    assert post.may_see_document('+380000000000', doc, db=db) is False
    with post._connect(db) as c:
        view = post._order_view(c, post._order_row(c, oid))
    assert 'docs' in view and len(view['docs']) == 1 and len(view['media']) == 1, (view.get('docs'), view.get('media'))
    row = post.delete_document(did, db=db)
    assert row['file'] == 'doc_abc.pdf' and post.document(did, db=db) is None
    with post._connect(db) as c:
        assert post.paid(c, oid) == 2500
    print('DRY-RUN PASSED')


if __name__ == '__main__':
    main()

"""Build the CRM-DOCS candidate (owner 2026-12-27 — documents screen): two surgical, anchor-based patches to the live
logistics backend so a manager can attach documents (contract, invoice, any file) to an order and download them at any
time, exactly as the approved prototype's «📄 Документы заказа» shows. Fully ADDITIVE: a new `documents` table and new
functions/routes only. orders / payments / media / money / the route editor are untouched.

Patched modules (both verified against their before-sha at the write boundary; the build aborts on any drift or if a
module is already patched):

  ua_logistics.py (store):
    • a new `documents` table (id, order_id, filename, file, size, mime, at, by) added to the _connect executescript
      with CREATE TABLE IF NOT EXISTS — so it is created lazily and idempotently on the first connect after deploy, with
      NO ALTER and NO schema bump (a brand-new table, nothing existing is migrated);
    • add_document / document / delete_document / may_see_document / _doc_list;
    • item['docs'] added to the order views (both _order_view and _order_view_light) next to item['media'].

  ua_logistics_web.py (web):
    • LIMITS gains a 'document' size cap (25 MiB);
    • STAFF_POST gains 'doc_delete'; staff_action grows a 'doc_delete' branch (removes the row and unlinks the file);
    • save_document(): stores the uploaded file under a random name (keeping the original filename in the row);
    • POST upload_doc?order=&name= -> save_document (staff only);
    • GET  doc/<id> -> doc_file: streams the file as an attachment (original filename), to staff or the order's client.

The new table is proven by a dry-run on a fresh DB built from the live store's own schema before any write; the deploy
byte-backs-up logistics.db for rollback and preserves the money invariant (no payments/orders change).
"""
import hashlib

STORE = 'ua_logistics.py'
WEB = 'ua_logistics_web.py'
TARGETS = (STORE, WEB)

# markers proving each patch is present (each appears after patch; used to detect an already-patched module)
STORE_MARKER = 'def add_document('
WEB_MARKER = 'def save_document('


class CandidateError(ValueError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


# ── store (ua_logistics.py) ───────────────────────────────────────────────────────────────────────────────────────
_S_SCHEMA = "CREATE INDEX IF NOT EXISTS orders_phone ON orders(phone);"
_S_SCHEMA_NEW = (
    "CREATE TABLE IF NOT EXISTS documents (\n"
    "  id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders(id),\n"
    "  filename TEXT NOT NULL, file TEXT NOT NULL, size INTEGER NOT NULL, mime TEXT NOT NULL DEFAULT '',\n"
    "  at TEXT NOT NULL, by TEXT NOT NULL);\n"
    "CREATE INDEX IF NOT EXISTS orders_phone ON orders(phone);"
)

_S_NOTIFY = "def notify(phone, order_id, kind, args, db=None):"
_S_DOCS = (
    "# \u2500\u2500 \u0434\u043e\u043a\u0443\u043c\u0435\u043d\u0442\u044b \u0437\u0430\u043a\u0430\u0437\u0430 \u2500\u2500\n"
    "def add_document(order_id, filename, file, size, mime, by, db=None):\n"
    "    with closing(_connect(db)) as connection, connection:\n"
    "        _order_row(connection, order_id)\n"
    "        cursor = connection.execute(\n"
    "            'INSERT INTO documents (order_id, filename, file, size, mime, at, by) VALUES (?, ?, ?, ?, ?, ?, ?)',\n"
    "            (int(order_id), str(filename or 'document')[:120], file, int(size), mime, now(), str(by)))\n"
    "        return cursor.lastrowid\n"
    "\n\n"
    "def document(doc_id, db=None):\n"
    "    with closing(_connect(db)) as connection:\n"
    "        row = connection.execute('SELECT * FROM documents WHERE id = ?', (int(doc_id),)).fetchone()\n"
    "        return dict(row) if row else None\n"
    "\n\n"
    "def delete_document(doc_id, db=None):\n"
    "    with closing(_connect(db)) as connection, connection:\n"
    "        row = connection.execute('SELECT * FROM documents WHERE id = ?', (int(doc_id),)).fetchone()\n"
    "        if row is None:\n"
    "            raise Refused('not_found')\n"
    "        connection.execute('DELETE FROM documents WHERE id = ?', (row['id'],))\n"
    "        return dict(row)\n"
    "\n\n"
    "def may_see_document(phone, doc, db=None):\n"
    "    with closing(_connect(db)) as connection:\n"
    "        row = connection.execute('SELECT phone FROM orders WHERE id = ?', (doc['order_id'],)).fetchone()\n"
    "        return bool(row and row['phone'] == phone)\n"
    "\n\n"
    "def _doc_list(connection, order_id):\n"
    "    return [{'id': r['id'], 'filename': r['filename'], 'size': r['size'], 'at': r['at']}\n"
    "            for r in connection.execute('SELECT * FROM documents WHERE order_id = ? ORDER BY id', (int(order_id),))]\n"
    "\n\n"
)

_S_VIEW = "    item['media'] = _media_list(connection, 'order_id = ?', (row['id'],))"
_S_VIEW_NEW = _S_VIEW + "\n    item['docs'] = _doc_list(connection, row['id'])"


def transform_store(text):
    if STORE_MARKER in text or 'CREATE TABLE IF NOT EXISTS documents' in text:
        raise CandidateError('STORE_ALREADY_PATCHED')
    for anchor, count in ((_S_SCHEMA, 1), (_S_NOTIFY, 1), (_S_VIEW, 2)):
        if text.count(anchor) != count:
            raise CandidateError('STORE_ANCHOR:%r=%d(need %d)' % (anchor[:28], text.count(anchor), count))
    out = text.replace(_S_SCHEMA, _S_SCHEMA_NEW, 1)
    out = out.replace(_S_NOTIFY, _S_DOCS + _S_NOTIFY, 1)
    out = out.replace(_S_VIEW, _S_VIEW_NEW)  # both order views (count 2)
    checks = {
        'table': out.count('CREATE TABLE IF NOT EXISTS documents (') == 1,
        'add': out.count('def add_document(') == 1,
        'get': out.count('def document(') == 1,
        'delete': out.count('def delete_document(') == 1,
        'may_see': out.count('def may_see_document(') == 1,
        'doc_list': out.count('def _doc_list(') == 1,
        'views': out.count("item['docs'] = _doc_list(connection, row['id'])") == 2,
        'notify_kept': out.count(_S_NOTIFY) == 1,
    }
    if not all(checks.values()):
        raise CandidateError('STORE_PATCH_FAILED:' + ','.join(k for k, v in checks.items() if not v))
    return out


# ── web (ua_logistics_web.py) ─────────────────────────────────────────────────────────────────────────────────────
_W_LIMITS = "LIMITS = {'photo': 15 * 1024 * 1024, 'video': 60 * 1024 * 1024}"
_W_LIMITS_NEW = "LIMITS = {'photo': 15 * 1024 * 1024, 'video': 60 * 1024 * 1024, 'document': 25 * 1024 * 1024}"

_W_STAFFPOST = "STAFF_POST = ('pay', 'accept', 'form', 'gps', 'stage', 'ready', 'close', 'cancel', 'media_delete', 'route')"
_W_STAFFPOST_NEW = "STAFF_POST = ('pay', 'accept', 'form', 'gps', 'stage', 'ready', 'close', 'cancel', 'media_delete', 'route', 'doc_delete')"

_W_ROUTEACT = "    if action == 'route':"
_W_DOCDELETE = (
    "    if action == 'doc_delete':\n"
    "        item = store.delete_document(data['id'])\n"
    "        try:\n"
    "            (MEDIA / item['file']).unlink()\n"
    "        except OSError:\n"
    "            pass\n"
    "        return {'ok': True}\n"
    "    if action == 'route':"
)

_W_SAVEUPLOAD = "def save_upload(stream, length, query, user, folder=None):"
_W_SAVEDOC = (
    "def save_document(stream, length, query, user, folder=None):\n"
    "    \"\"\"\u0414\u043e\u043a\u0443\u043c\u0435\u043d\u0442 \u0437\u0430\u043a\u0430\u0437\u0430: \u0442\u0435\u043b\u043e \u2014 \u0441\u0430\u043c \u0444\u0430\u0439\u043b; \u0438\u043c\u044f \u0438\u0437 query (name=), \u043b\u044e\u0431\u043e\u0439 \u0442\u0438\u043f, \u0434\u043e LIMITS['document'].\"\"\"\n"
    "    folder = Path(folder or MEDIA)\n"
    "    order = query.get('order', [None])[0]\n"
    "    filename = (query.get('name', ['document'])[0] or 'document')[:120]\n"
    "    if not order or not 0 < length <= LIMITS['document']:\n"
    "        raise store.Refused('file')\n"
    "    ext = ''\n"
    "    if '.' in filename:\n"
    "        tail = filename.rsplit('.', 1)[-1]\n"
    "        if tail.isalnum() and len(tail) <= 8:\n"
    "            ext = '.' + tail.lower()\n"
    "    folder.mkdir(mode=0o700, parents=True, exist_ok=True)\n"
    "    name = 'doc_' + secrets.token_hex(16) + ext\n"
    "    target = folder / name\n"
    "    left = length\n"
    "    with open(target, 'xb') as handle:\n"
    "        while left > 0:\n"
    "            chunk = stream.read(min(left, 1 << 20))\n"
    "            if not chunk:\n"
    "                break\n"
    "            handle.write(chunk)\n"
    "            left -= len(chunk)\n"
    "    if left:\n"
    "        target.unlink()\n"
    "        raise store.Refused('file')\n"
    "    try:\n"
    "        doc_id = store.add_document(int(order), filename, name, length,\n"
    "                                   mimetypes.guess_type(filename)[0] or 'application/octet-stream', user['phone'])\n"
    "    except Exception:\n"
    "        target.unlink()\n"
    "        raise\n"
    "    return {'id': doc_id, 'filename': filename}\n"
    "\n\n"
)

_W_UPLOADACT = "        if action == 'upload':"
_W_UPLOADACT_NEW = (
    "        if action == 'upload_doc':\n"
    "            if not staff:\n"
    "                return '403 Forbidden', {'error': 'staff'}\n"
    "            query = urllib.parse.parse_qs(environ.get('QUERY_STRING', ''))\n"
    "            length = int(environ.get('CONTENT_LENGTH') or 0)\n"
    "            return '200 OK', save_document(environ['wsgi.input'], length, query, (real or client))\n"
    "        if action == 'upload':"
)

_W_MEDIAROUTE = "            return self.file(action[len('media/'):], environ, start_response)"
_W_MEDIAROUTE_NEW = (
    _W_MEDIAROUTE + "\n"
    "        if action.startswith('doc/') and environ.get('REQUEST_METHOD') == 'GET':\n"
    "            return self.doc_file(action[len('doc/'):], environ, start_response)"
)

_W_FILEEND = "        return _chunks(path)"
_W_DOCFILE = (
    _W_FILEEND + "\n\n"
    "    def doc_file(self, doc_id, environ, start_response):\n"
    "        client, real = self.users(environ)\n"
    "        item = store.document(doc_id) if doc_id.isdigit() else None\n"
    "        import ua_site_roles as _roles\n"
    "        staff = (real is not None and real.get('role') == 'manager') or (client is not None and _roles.is_admin(client['phone']))\n"
    "        if item is None or client is None or not (staff or store.may_see_document(client['phone'], item)):\n"
    "            start_response('404 Not Found', [('Content-Type', 'text/plain'), ('Content-Length', '0')])\n"
    "            return [b'']\n"
    "        path = MEDIA / item['file']\n"
    "        disp = \"attachment; filename*=UTF-8''\" + urllib.parse.quote(item['filename'])\n"
    "        start_response('200 OK', [('Content-Type', item['mime'] or 'application/octet-stream'),\n"
    "                                  ('Content-Disposition', disp), ('Cache-Control', 'private, no-store'),\n"
    "                                  ('X-Content-Type-Options', 'nosniff')])\n"
    "        return _chunks(path)"
)


def transform_web(text):
    if WEB_MARKER in text or 'def doc_file(' in text:
        raise CandidateError('WEB_ALREADY_PATCHED')
    for anchor in (_W_LIMITS, _W_STAFFPOST, _W_ROUTEACT, _W_SAVEUPLOAD, _W_UPLOADACT, _W_MEDIAROUTE, _W_FILEEND):
        if text.count(anchor) != 1:
            raise CandidateError('WEB_ANCHOR:%r=%d' % (anchor[:28], text.count(anchor)))
    out = text.replace(_W_LIMITS, _W_LIMITS_NEW, 1)
    out = out.replace(_W_STAFFPOST, _W_STAFFPOST_NEW, 1)
    out = out.replace(_W_ROUTEACT, _W_DOCDELETE, 1)
    out = out.replace(_W_SAVEUPLOAD, _W_SAVEDOC + _W_SAVEUPLOAD, 1)
    out = out.replace(_W_UPLOADACT, _W_UPLOADACT_NEW, 1)
    out = out.replace(_W_MEDIAROUTE, _W_MEDIAROUTE_NEW, 1)
    out = out.replace(_W_FILEEND, _W_DOCFILE, 1)
    checks = {
        'limits': out.count("'document': 25 * 1024 * 1024") == 1,
        'staff_post': out.count("'media_delete', 'route', 'doc_delete')") == 1,
        'doc_delete_branch': out.count("if action == 'doc_delete':") == 1 and out.count('store.delete_document(') == 1,
        'save_document': out.count('def save_document(') == 1,
        'upload_doc_route': out.count("if action == 'upload_doc':") == 1 and out.count('save_document(environ') == 1,
        'doc_route': out.count("action.startswith('doc/')") == 1,
        'doc_file': out.count('def doc_file(') == 1 and out.count('store.may_see_document(') == 1,
        'route_kept': out.count("    if action == 'route':") == 1,
    }
    if not all(checks.values()):
        raise CandidateError('WEB_PATCH_FAILED:' + ','.join(k for k, v in checks.items() if not v))
    return out


def transform(name, text):
    return transform_store(text) if name == STORE else transform_web(text)


def targets(root):
    """Existing server files the candidate replaces in place (read for the before-sha)."""
    return {name: str((root / name)) for name in TARGETS}


def build(source):
    """{module path: new bytes}. `source` holds the CURRENT server bytes of each target (before-sha checked upstream)."""
    out = {}
    for name in TARGETS:
        current = source[name].decode('utf-8')
        patched = transform(name, current)
        if patched == current:
            raise CandidateError('NO_CHANGE:' + name)
        out[name] = patched.encode('utf-8')
    return out

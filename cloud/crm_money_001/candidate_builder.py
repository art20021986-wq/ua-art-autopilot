"""Build the CRM-MONEY candidate (owner 2026-12-27 — money screen, Stage 3): surgical, anchor-based patches to the live
logistics backend so the order card matches the approved prototype's «💳 Оплата» block (crm_proto_001 lines 208-229):
an EDITABLE delivery cost, ARBITRARY recorded payments by staff, and an OWNER-ONLY confirmation that credits them.

Safety principle — CONFIRMED money is immutable. The existing `payments` table (owner-confirmed, credited money) keeps
its exact schema and stays append-only; nothing in it is ever updated or deleted. Recorded-but-unconfirmed amounts live
in a brand-new ADDITIVE table `pay_declared`. So the deploy money invariant (every existing payments row preserved by
hash + non-decreasing confirmed total) holds exactly.

Patched modules (both verified against their before-sha at the write boundary; the build aborts on any drift or if a
module is already patched):

  ua_logistics.py (store):
    • a new `pay_declared` table (id, order_id, amount, at, by) added to the _connect executescript with
      CREATE TABLE IF NOT EXISTS — created lazily and idempotently on the first connect after deploy, NO ALTER, NO
      schema bump (a brand-new table, nothing existing is migrated);
    • declared() / _declared_list() — SUM and the list of a given order's pending declared amounts;
    • set_price(order_id, price, by) — staff sets the delivery cost (orders.price); payments are NOT touched;
    • declare_payment(order_id, amount, by) — staff records an arbitrary received amount into pay_declared (append-only);
    • delete_declared(declared_id, by) — staff removes a PENDING declared amount before confirmation (fixes a typo so it
      never becomes an irreversible confirmed payment); confirmed `payments` are never touched;
    • confirm_declared(order_id, by) — credits all of an order's declared amounts: ONE append to `payments`
      (part='manual'), the declared queue is cleared, and the first confirmation assigns the route number by order —
      exactly as confirm_payment did. confirm_declared is the ONLY payments writer reachable from the web, and only
      behind the OWNERPAY owner gate on 'pay' (the dead confirm_payment keeps its own INSERT but has no web caller).
    • item['declared'] and item['declared_list'] added to both order views next to item['paid'].

  ua_logistics_web.py (web):
    • STAFF_POST gains 'price', 'declare' and 'declare_delete' (staff: managers + owner);
    • staff_action grows a 'price' branch (set_price), a 'declare' branch (declare_payment) and a 'declare_delete'
      branch (delete_declared — removing a pending amount only; it cannot touch confirmed payments);
    • the existing owner-only 'pay' branch is repurposed from the fixed-part confirm_payment to confirm_declared,
      keeping its paid/paid2 client notifications untouched. The OWNERPAY owner gate on action=='pay' in handle() is
      left exactly as it is, so confirmation stays owner-only.

The additive table and the declare→confirm flow are proven by a dry-run on a fresh DB built from the live store's own
schema before any write; the deploy byte-backs-up logistics.db for rollback and preserves the money invariant.
"""
import hashlib

STORE = 'ua_logistics.py'
WEB = 'ua_logistics_web.py'
TARGETS = (STORE, WEB)

# markers proving each patch is present (each appears after patch; used to detect an already-patched module)
STORE_MARKER = 'def confirm_declared('
WEB_MARKER = 'store.confirm_declared('


class CandidateError(ValueError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


# ── store (ua_logistics.py) ───────────────────────────────────────────────────────────────────────────────────────
_S_SCHEMA = "CREATE INDEX IF NOT EXISTS orders_phone ON orders(phone);"
_S_SCHEMA_NEW = (
    "CREATE TABLE IF NOT EXISTS pay_declared (\n"
    "  id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders(id), amount INTEGER NOT NULL,\n"
    "  at TEXT NOT NULL, by TEXT NOT NULL);\n"
    "CREATE INDEX IF NOT EXISTS orders_phone ON orders(phone);"
)

_S_SETROUTE = "def set_route(order_id, data, by, db=None):"
_S_FUNCS = (
    "# \u2500\u2500 \u0434\u0435\u043d\u044c\u0433\u0438: \u0440\u0435\u0434\u0430\u043a\u0442\u0438\u0440\u0443\u0435\u043c\u0430\u044f \u0441\u0442\u043e\u0438\u043c\u043e\u0441\u0442\u044c + \u043f\u0440\u043e\u0438\u0437\u0432\u043e\u043b\u044c\u043d\u044b\u0435 \u043f\u043b\u0430\u0442\u0435\u0436\u0438 \u2500\u2500\n"
    "def declared(connection, order_id):\n"
    "    return connection.execute('SELECT COALESCE(SUM(amount), 0) FROM pay_declared WHERE order_id = ?',\n"
    "                              (order_id,)).fetchone()[0]\n"
    "\n\n"
    "def _declared_list(connection, order_id):\n"
    "    return [{'id': r['id'], 'amount': r['amount'], 'at': r['at']}\n"
    "            for r in connection.execute('SELECT * FROM pay_declared WHERE order_id = ? ORDER BY id', (int(order_id),))]\n"
    "\n\n"
    "def set_price(order_id, price, by, db=None):\n"
    "    \"\"\"\u0423\u043f\u0440\u0430\u0432\u043b\u044f\u044e\u0449\u0438\u0439 \u0437\u0430\u0434\u0430\u0451\u0442 \u0441\u0442\u043e\u0438\u043c\u043e\u0441\u0442\u044c \u0434\u043e\u0441\u0442\u0430\u0432\u043a\u0438 \u0437\u0430\u043a\u0430\u0437\u0430. \u0414\u0435\u043d\u044c\u0433\u0438/\u043f\u043b\u0430\u0442\u0435\u0436\u0438 \u043d\u0435 \u0437\u0430\u0442\u0440\u0430\u0433\u0438\u0432\u0430\u044e\u0442\u0441\u044f.\"\"\"\n"
    "    price = int(price)\n"
    "    if not 0 < price <= 10000000:\n"
    "        raise Refused('price')\n"
    "    with closing(_connect(db)) as connection, connection:\n"
    "        row = _order_row(connection, order_id)\n"
    "        if row['cancelled_at']:\n"
    "            raise Refused('state')\n"
    "        connection.execute('UPDATE orders SET price = ? WHERE id = ?', (price, row['id']))\n"
    "        return price\n"
    "\n\n"
    "def declare_payment(order_id, amount, by, db=None):\n"
    "    \"\"\"\u0423\u043f\u0440\u0430\u0432\u043b\u044f\u044e\u0449\u0438\u0439 \u0444\u0438\u043a\u0441\u0438\u0440\u0443\u0435\u0442 \u043f\u043e\u043b\u0443\u0447\u0435\u043d\u043d\u0443\u044e \u043e\u0442 \u043a\u043b\u0438\u0435\u043d\u0442\u0430 \u0441\u0443\u043c\u043c\u0443 (\u043b\u044e\u0431\u0443\u044e, \u0432 \u043b\u044e\u0431\u043e\u0439 \u043c\u043e\u043c\u0435\u043d\u0442). \u0416\u0434\u0451\u0442 \u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0435\u043d\u0438\u044f \u0432\u043b\u0430\u0434\u0435\u043b\u044c\u0446\u0430.\"\"\"\n"
    "    amount = int(amount)\n"
    "    if not 0 < amount <= 10000000:\n"
    "        raise Refused('payment')\n"
    "    with closing(_connect(db)) as connection, connection:\n"
    "        row = _order_row(connection, order_id)\n"
    "        if row['cancelled_at']:\n"
    "            raise Refused('state')\n"
    "        cursor = connection.execute('INSERT INTO pay_declared (order_id, amount, at, by) VALUES (?, ?, ?, ?)',\n"
    "                                    (row['id'], amount, now(), str(by)))\n"
    "        return cursor.lastrowid\n"
    "\n\n"
    "def delete_declared(declared_id, by, db=None):\n"
    "    \"\"\"\u0423\u0431\u0440\u0430\u0442\u044c \u041e\u0416\u0418\u0414\u0410\u042e\u0429\u0423\u042e \u0437\u0430\u044f\u0432\u043b\u0435\u043d\u043d\u0443\u044e \u0441\u0443\u043c\u043c\u0443 \u0434\u043e \u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0435\u043d\u0438\u044f (\u0438\u0441\u043f\u0440\u0430\u0432\u043b\u0435\u043d\u0438\u0435 \u043e\u043f\u0435\u0447\u0430\u0442\u043a\u0438). \u041f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0451\u043d\u043d\u044b\u0435 payments \u043d\u0435 \u0442\u0440\u043e\u0433\u0430\u0435\u0442.\"\"\"\n"
    "    with closing(_connect(db)) as connection, connection:\n"
    "        row = connection.execute('SELECT * FROM pay_declared WHERE id = ?', (int(declared_id),)).fetchone()\n"
    "        if row is None:\n"
    "            raise Refused('not_found')\n"
    "        connection.execute('DELETE FROM pay_declared WHERE id = ?', (row['id'],))\n"
    "        return dict(row)\n"
    "\n\n"
    "def confirm_declared(order_id, by, db=None):\n"
    "    \"\"\"\u00ab\U0001f514 \u041f\u043e\u0434\u0442\u0432\u0435\u0440\u0434\u0438\u0442\u044c \u043e\u043f\u043b\u0430\u0442\u0443\u00bb (\u0442\u043e\u043b\u044c\u043a\u043e \u0432\u043b\u0430\u0434\u0435\u043b\u0435\u0446, \u043f\u0440\u043e\u0432\u0435\u0440\u044f\u0435\u0442\u0441\u044f \u0432 \u0432\u0435\u0431\u0435): \u0437\u0430\u0447\u0438\u0441\u043b\u044f\u0435\u0442 \u0432\u0441\u0435 \u0437\u0430\u044f\u0432\u043b\u0435\u043d\u043d\u044b\u0435\n"
    "    \u0441\u0443\u043c\u043c\u044b \u0437\u0430\u043a\u0430\u0437\u0430 \u2014 \u043e\u0434\u043d\u0430 \u0437\u0430\u043f\u0438\u0441\u044c \u0432 payments, \u043e\u0447\u0435\u0440\u0435\u0434\u044c \u0437\u0430\u044f\u0432\u043b\u0435\u043d\u043d\u043e\u0433\u043e \u043e\u0447\u0438\u0449\u0430\u0435\u0442\u0441\u044f. \u041f\u0435\u0440\u0432\u0430\u044f \u2014 \u043d\u043e\u043c\u0435\u0440 \u043c\u0430\u0440\u0448\u0440\u0443\u0442\u0430.\"\"\"\n"
    "    with closing(_connect(db)) as connection, connection:\n"
    "        row = _order_row(connection, order_id)\n"
    "        if row['cancelled_at']:\n"
    "            raise Refused('state')\n"
    "        rows = connection.execute('SELECT id, amount FROM pay_declared WHERE order_id = ? ORDER BY id',\n"
    "                                  (row['id'],)).fetchall()\n"
    "        amount = sum(r['amount'] for r in rows)\n"
    "        if amount <= 0:\n"
    "            raise Refused('payment')\n"
    "        stamp = now()\n"
    "        connection.execute('INSERT INTO payments (order_id, amount, part, confirmed_at, confirmed_by) VALUES (?, ?, ?, ?, ?)',\n"
    "                           (row['id'], amount, 'manual', stamp, str(by)))\n"
    "        connection.execute('DELETE FROM pay_declared WHERE order_id = ?', (row['id'],))\n"
    "        if row['route_no'] is None:\n"
    "            number = connection.execute('SELECT COALESCE(MAX(route_no), 0) + 1 FROM orders').fetchone()[0]\n"
    "            connection.execute('UPDATE orders SET route_no = ? WHERE id = ?', (number, row['id']))\n"
    "        return {'amount': amount, 'at': stamp}\n"
    "\n\n"
)

_S_VIEW = "    item['paid'] = paid(connection, row['id'])"
_S_VIEW_NEW = (_S_VIEW + "\n    item['declared'] = declared(connection, row['id'])"
               + "\n    item['declared_list'] = _declared_list(connection, row['id'])")


def transform_store(text):
    if STORE_MARKER in text or 'CREATE TABLE IF NOT EXISTS pay_declared' in text:
        raise CandidateError('STORE_ALREADY_PATCHED')
    for anchor, count in ((_S_SCHEMA, 1), (_S_SETROUTE, 1), (_S_VIEW, 2)):
        if text.count(anchor) != count:
            raise CandidateError('STORE_ANCHOR:%r=%d(need %d)' % (anchor[:28], text.count(anchor), count))
    out = text.replace(_S_SCHEMA, _S_SCHEMA_NEW, 1)
    out = out.replace(_S_SETROUTE, _S_FUNCS + _S_SETROUTE, 1)
    out = out.replace(_S_VIEW, _S_VIEW_NEW)  # both order views (count 2)
    checks = {
        'table': out.count('CREATE TABLE IF NOT EXISTS pay_declared (') == 1,
        'declared': out.count('def declared(') == 1,
        'declared_list': out.count('def _declared_list(') == 1,
        'set_price': out.count('def set_price(') == 1,
        'declare_payment': out.count('def declare_payment(') == 1,
        'delete_declared': out.count('def delete_declared(') == 1,
        'confirm_declared': out.count('def confirm_declared(') == 1,
        'views': out.count("item['declared'] = declared(connection, row['id'])") == 2,
        'views_list': out.count("item['declared_list'] = _declared_list(connection, row['id'])") == 2,
        'setroute_kept': out.count(_S_SETROUTE) == 1,
        # payments is INSERTed in exactly two store functions: the dead confirm_payment and the new confirm_declared.
        # Only confirm_declared is reachable from the web ('pay', owner-gated); the web patch removes every
        # confirm_payment caller (asserted separately). No new payments writer is introduced beyond confirm_declared.
        'payments_insert_two_funcs': out.count("INSERT INTO payments (order_id, amount, part, confirmed_at, confirmed_by)") == 2,
    }
    if not all(checks.values()):
        raise CandidateError('STORE_PATCH_FAILED:' + ','.join(k for k, v in checks.items() if not v))
    return out


# ── web (ua_logistics_web.py) ─────────────────────────────────────────────────────────────────────────────────────
_W_STAFFPOST = "STAFF_POST = ('pay', 'accept', 'form', 'gps', 'stage', 'ready', 'close', 'cancel', 'media_delete', 'route', 'doc_delete')"
_W_STAFFPOST_NEW = "STAFF_POST = ('pay', 'accept', 'form', 'gps', 'stage', 'ready', 'close', 'cancel', 'media_delete', 'route', 'doc_delete', 'price', 'declare', 'declare_delete')"

_W_PAYHEAD = "    if action == 'pay':"
_W_PAYHEAD_NEW = (
    "    if action == 'price':\n"
    "        return {'price': store.set_price(data['id'], data.get('price'), by)}\n"
    "    if action == 'declare':\n"
    "        return {'id': store.declare_payment(data['id'], data.get('amount'), by)}\n"
    "    if action == 'declare_delete':\n"
    "        store.delete_declared(data['id'], by)\n"
    "        return {'ok': True}\n"
    "    if action == 'pay':"
)

_W_CONFIRM = "        result = store.confirm_payment(data['id'], str(data.get('part')), by)"
_W_CONFIRM_NEW = "        result = store.confirm_declared(data['id'], by)"


def transform_web(text):
    if WEB_MARKER in text or "if action == 'declare':" in text:
        raise CandidateError('WEB_ALREADY_PATCHED')
    for anchor in (_W_STAFFPOST, _W_PAYHEAD, _W_CONFIRM):
        if text.count(anchor) != 1:
            raise CandidateError('WEB_ANCHOR:%r=%d' % (anchor[:28], text.count(anchor)))
    out = text.replace(_W_STAFFPOST, _W_STAFFPOST_NEW, 1)
    out = out.replace(_W_PAYHEAD, _W_PAYHEAD_NEW, 1)
    out = out.replace(_W_CONFIRM, _W_CONFIRM_NEW, 1)
    checks = {
        'staff_post': out.count("'doc_delete', 'price', 'declare', 'declare_delete')") == 1,
        'price_branch': out.count("if action == 'price':") == 1 and out.count('store.set_price(') == 1,
        'declare_branch': out.count("if action == 'declare':") == 1 and out.count('store.declare_payment(') == 1,
        'declare_delete_branch': out.count("if action == 'declare_delete':") == 1 and out.count('store.delete_declared(') == 1,
        'pay_confirm': out.count('store.confirm_declared(') == 1,
        'confirm_payment_unreachable': out.count('store.confirm_payment(') == 0,
        'pay_branch_kept': out.count("    if action == 'pay':") == 1,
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

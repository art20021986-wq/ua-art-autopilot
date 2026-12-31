"""Build the CRM-SERVER-001 candidate (owner 2026-12-29, server release stage 1): two small, additive, display-only
anchor-based patches to the live logistics backend. No schema change, no money logic change, no new table.

  ua_logistics.py (store):
    • _declared_list returns the declarer label `by` next to amount/at, so the order card can show WHO recorded a
      pending prepayment (owner 2026-12-29: «там должно быть, кто зафиксировал эту предоплату, какой управляющий»).
      pay_declared.by already exists and is already written at declare time — this only surfaces it; nothing else
      reads or writes it. Confirmed `payments` are untouched.

  ua_logistics_web.py (web):
    • the 'declare' branch records the declarer's NAME (from their login) instead of the bare phone, so the surfaced
      `by` reads as a manager name; falls back to the phone when the login carries no name. Display only.
    • GET board adds `me` = {name, is_owner, is_admin} of the viewer (name from their login, owner flag from the
      existing ua_site_roles.is_owner). The foundation for «владелец видит всё» and the private per-manager bonus
      screen. Adds a key to the board JSON; the page ignores unknown keys, so nothing existing changes.

Both patches are surfacing/relabelling only: the confirm→pay flow, the OWNERPAY owner gate, the payments table and the
declared queue behave exactly as before. The deploy byte-backs-up logistics.db and preserves the money invariant.
"""
import hashlib

STORE = 'ua_logistics.py'
WEB = 'ua_logistics_web.py'
TARGETS = (STORE, WEB)

# markers proving each patch is present (detect an already-patched module)
STORE_MARKER = "'by': r['by'], 'srv': 'declarer-v1'"
WEB_MARKER = "me={'name': _full_name(real or client)"


class CandidateError(ValueError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


# ── store (ua_logistics.py) ───────────────────────────────────────────────────────────────────────────────────────
_S_DECLIST = ("    return [{'id': r['id'], 'amount': r['amount'], 'at': r['at']}\n"
              "            for r in connection.execute('SELECT * FROM pay_declared WHERE order_id = ? ORDER BY id', (int(order_id),))]")
_S_DECLIST_NEW = ("    return [{'id': r['id'], 'amount': r['amount'], 'at': r['at'], 'by': r['by'], 'srv': 'declarer-v1'}\n"
                  "            for r in connection.execute('SELECT * FROM pay_declared WHERE order_id = ? ORDER BY id', (int(order_id),))]")


def transform_store(text):
    if STORE_MARKER in text:
        raise CandidateError('STORE_ALREADY_PATCHED')
    if text.count(_S_DECLIST) != 1:
        raise CandidateError('STORE_ANCHOR:_declared_list=%d' % text.count(_S_DECLIST))
    out = text.replace(_S_DECLIST, _S_DECLIST_NEW, 1)
    checks = {
        'declist_by': out.count("'by': r['by'], 'srv': 'declarer-v1'") == 1,
        'declared_kept': out.count('def declared(connection, order_id):') == 1,
        'confirm_kept': out.count('def confirm_declared(') == 1,
        'paydeclared_table_kept': out.count('CREATE TABLE IF NOT EXISTS pay_declared') == 1,
        # money invariant: payments is still INSERTed in exactly the same two functions, none added/removed
        'payments_insert_two_funcs': out.count('INSERT INTO payments (order_id, amount, part, confirmed_at, confirmed_by)') == 2,
    }
    if not all(checks.values()):
        raise CandidateError('STORE_PATCH_FAILED:' + ','.join(k for k, v in checks.items() if not v))
    return out


# ── web (ua_logistics_web.py) ─────────────────────────────────────────────────────────────────────────────────────
_W_DECLARE = "        return {'id': store.declare_payment(data['id'], data.get('amount'), by)}"
_W_DECLARE_NEW = "        return {'id': store.declare_payment(data['id'], data.get('amount'), _full_name(user) or by)}  # srv-declarer-v1"

_W_BOARD = ("            if action == 'board' and staff:\n"
            "                return '200 OK', store.staff_view()")
_W_BOARD_NEW = ("            if action == 'board' and staff:\n"
                "                return '200 OK', dict(store.staff_view(), me={'name': _full_name(real or client), "
                "'is_owner': _roles.is_owner((real or client)['phone']), 'is_admin': staff})")


def transform_web(text):
    if WEB_MARKER in text or 'srv-declarer-v1' in text:
        raise CandidateError('WEB_ALREADY_PATCHED')
    for anchor, name in ((_W_DECLARE, 'declare'), (_W_BOARD, 'board')):
        if text.count(anchor) != 1:
            raise CandidateError('WEB_ANCHOR:%s=%d' % (name, text.count(anchor)))
    out = text.replace(_W_DECLARE, _W_DECLARE_NEW, 1)
    out = out.replace(_W_BOARD, _W_BOARD_NEW, 1)
    checks = {
        'declare_name': out.count('store.declare_payment(data[\'id\'], data.get(\'amount\'), _full_name(user) or by)') == 1,
        'board_me': out.count("me={'name': _full_name(real or client), 'is_owner': _roles.is_owner((real or client)['phone']), 'is_admin': staff}") == 1,
        'board_staff_view_kept': out.count('store.staff_view()') == 2,   # board + _stage_media
        # the owner-only pay gate and declare flow stay exactly as they were
        'owner_gate_kept': out.count("_roles.is_owner((real or client)['phone'])") == 2,  # pay gate + new board me
        'confirm_pay_kept': out.count('store.confirm_declared(') == 1,
        'declare_payment_called': out.count('store.declare_payment(') == 1,
    }
    if not all(checks.values()):
        raise CandidateError('WEB_PATCH_FAILED:' + ','.join(k for k, v in checks.items() if not v))
    return out


def transform(name, text):
    return transform_store(text) if name == STORE else transform_web(text)


def targets(root):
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

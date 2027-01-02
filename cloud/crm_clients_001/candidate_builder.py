"""Build the CRM-CLIENTS backend candidate (owner 02.01 «добавь клиентов, основа бизнеса»; approved «первая да»).

The CRM «Клиенты» screen currently lists only clients that have a logistics delivery order (from staff_view). Registered
site clients (the auction/autopoisk clients a manager creates after the contract — login = phone) live in a separate
base, /home/Carix/auction_clients/clients.db, reachable via the already-installed module ua_auction_clients.all_clients().
This makes them visible to managers in the CRM: the staff `board` response gains a `registered` list (phone, name, city,
blocked, created_at — PUBLIC fields only, never passwords). The frontend package crm_clients_front merges them into S.clients.

Web-only change to ua_logistics_web.py (marker clientsreg-v1), three surgical anchor edits:
  1. a defensive `import ua_auction_clients as _clients` (None if the module/DB is unavailable → board never breaks);
  2. a `_registered_clients()` helper — safe (try/except → []), returns PUBLIC fields only, no passwords;
  3. the staff `board` return dict gains `registered=_registered_clients()`.
No store/DB/money change; staff_view, the owner-only pay gate and every other action are untouched.
"""
import hashlib

WEB = 'ua_logistics_web.py'
TARGETS = (WEB,)
WEB_MARKER = 'def _registered_clients():  # clientsreg-v1'


class CandidateError(ValueError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


# ── edit 1: defensive import of the registered-clients module ───────────────────────────────────────────────────────
_W_IMPORT = 'import ua_logistics as store\n'
_W_IMPORT_NEW = ('import ua_logistics as store\n'
                 'try:  # clientsreg-v1 — registered (auction/autopoisk) clients, separate base\n'
                 '    import ua_auction_clients as _clients\n'
                 'except Exception:  # module or clients.db unavailable → board must still work\n'
                 '    _clients = None\n')

# ── edit 2: the safe helper, inserted just before _full_name ────────────────────────────────────────────────────────
_W_HELPER_ANCHOR = 'def _full_name(client, surname_first=False):'
_W_HELPER = ('def _registered_clients():  # clientsreg-v1\n'
             '    """Все зарегистрированные клиенты (автопоиск/аукцион), чтобы менеджер видел их в CRM. Безопасно:\n'
             '    если база клиентов недоступна — пустой список, board не падает. Только публичные поля, без паролей."""\n'
             '    if _clients is None:\n'
             '        return []\n'
             '    try:\n'
             '        rows = _clients.all_clients()\n'
             '    except Exception:\n'
             '        return []\n'
             '    out = []\n'
             '    for _r in rows:\n'
             "        _name = ' '.join(_p for _p in (_r.get('surname'), _r.get('name')) if _p).strip()\n"
             "        out.append({'phone': _r.get('phone'), 'name': _name, 'city': _r.get('city'),\n"
             "                    'blocked': _r.get('blocked'), 'created_at': _r.get('created_at')})\n"
             '    return out\n'
             '\n'
             '\n')

# ── edit 3: board return gains the registered list ──────────────────────────────────────────────────────────────────
_W_BOARD = ("return '200 OK', dict(store.staff_view(), me={'name': _full_name(real or client), "
            "'is_owner': _roles.is_owner((real or client)['phone']), 'is_admin': staff})")
_W_BOARD_NEW = ("return '200 OK', dict(store.staff_view(), me={'name': _full_name(real or client), "
                "'is_owner': _roles.is_owner((real or client)['phone']), 'is_admin': staff}, "
                "registered=_registered_clients())  # clientsreg-v1")


def transform_web(text):
    if WEB_MARKER in text:
        raise CandidateError('WEB_ALREADY_PATCHED')
    for anchor, name in ((_W_IMPORT, 'import'), (_W_HELPER_ANCHOR, 'helper'), (_W_BOARD, 'board')):
        if text.count(anchor) != 1:
            raise CandidateError('WEB_ANCHOR:%s=%d' % (name, text.count(anchor)))
    out = text.replace(_W_IMPORT, _W_IMPORT_NEW, 1)
    out = out.replace(_W_HELPER_ANCHOR, _W_HELPER + _W_HELPER_ANCHOR, 1)
    out = out.replace(_W_BOARD, _W_BOARD_NEW, 1)
    checks = {
        'import_clients': out.count('import ua_auction_clients as _clients') == 1,
        'helper_added': out.count(WEB_MARKER) == 1,
        'helper_calls_all_clients': out.count('rows = _clients.all_clients()') == 1,
        'board_registered': out.count('registered=_registered_clients())  # clientsreg-v1') == 1,
        # safety: no passwords exposed; owner-only pay gate + staff_view + confirm flow untouched
        'no_password_field': out.count('password') == text.count('password'),
        'owner_gate_kept': out.count("_roles.is_owner((real or client)['phone'])") >= 1,
        'staff_view_kept': out.count('store.staff_view()') == text.count('store.staff_view()'),
        'confirm_pay_kept': out.count('store.confirm_declared(') == text.count('store.confirm_declared('),
    }
    if not all(checks.values()):
        raise CandidateError('WEB_PATCH_FAILED:' + ','.join(k for k, v in checks.items() if not v))
    return out


def transform(name, text):
    return transform_web(text)


def targets(root):
    return {name: str((root / name)) for name in TARGETS}


def build(source):
    out = {}
    for name in TARGETS:
        current = source[name].decode('utf-8')
        patched = transform(name, current)
        if patched == current:
            raise CandidateError('NO_CHANGE:' + name)
        out[name] = patched.encode('utf-8')
    return out

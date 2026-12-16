"""Build the SELF-CLIENT-001 candidate: the owner (any manager) is in «👥 Люди → Клиенти» with his own client login and
opens it like every client (owner 15.12, Картинка 57 «да»: «мой кабинет точно такой же, как у всех»).

Three small edits on the LIVE files (anchors, not whole-file copies — another pending release may touch the same file),
each reversible byte for byte (unbuild):
  ua_cab_people.py      clients(own=None): staff logins stay out of «Клиенти», except the viewer's own client login;
                        own_client(phone): that client login (not blocked) or None.
  ua_lot_alerts_web.py  «👥 Люди» passes the viewer (the real person behind the screen) as `own`.
  ua_auction_web.py     act_as / current_client: entering one's own number opens one's own client login, with
                        «👁 Ви дивитеся як … ← До себе», exactly as for any client; no client login → as before.
Nothing else changes: no page, CRM, database or bot change.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
MARKER = 'SELF-CLIENT-001'

EDITS = {
    'ua_cab_people.py': [
        ("def clients():\n"
         "    \"\"\"Клиенты с логином для «👥 Люди»: имя, есть ли группа, заблокирован ли вход.\"\"\"\n",
         "def clients(own=None):\n"
         "    \"\"\"Клиенты с логином для «👥 Люди»: имя, есть ли группа, заблокирован ли вход. SELF-CLIENT-001: свой клиентский\n"
         "    логин смотрящего (`own`) — в списке, как у всех (владелец 15.12, Картинка 57).\"\"\"\n"),
        ("            for c in store.all_clients() if c['phone'] not in staff_phones]\n",
         "            for c in store.all_clients() if c['phone'] not in staff_phones or c['phone'] == own]\n\n\n"
         "def own_client(phone):\n"
         "    \"\"\"SELF-CLIENT-001: клиентский логин сотрудника с этим телефоном (не заблокированный), иначе None.\"\"\"\n"
         "    import ua_auction_clients as store\n"
         "    try:\n"
         "        client = store.get(phone)\n"
         "    except store.ClientError:\n"
         "        return None\n"
         "    return client if client is not None and not client.get('blocked') else None\n"),
    ],
    'ua_lot_alerts_web.py': [
        ("'people': cab.clients(),",
         "'people': cab.clients(own=(user.get('acting_by') or user)['phone']),  # SELF-CLIENT-001\n"
         "                         "),
    ],
    'ua_auction_web.py': [
        ("    return user if target is None or target['phone'] == user['phone'] else dict(target, acting_by=user)\n",
         "    if target is not None and target['phone'] == user['phone']:  # SELF-CLIENT-001: own client login, as for all\n"
         "        target = people.own_client(user['phone'])\n"
         "    return user if target is None else dict(target, acting_by=user)\n"),
        ("        if target['phone'] == user['phone']:\n"
         "            return '200 OK', {'ok': True}, [_set_cookie('', 0, AS_COOKIE)]\n",
         "        if target['phone'] == user['phone']:  # SELF-CLIENT-001: one's own client login, as for every client\n"
         "            target = people.own_client(user['phone'])\n"
         "            if target is None:\n"
         "                return '200 OK', {'ok': True}, [_set_cookie('', 0, AS_COOKIE)]\n"),
    ],
}
TARGETS = tuple(sorted(EDITS))
SOURCE_FILES = TARGETS
NEW = ()
DEPENDENCY_SHA256 = {}


def targets(root):
    return TARGETS


def edit(name, src):
    """The live file with this release's edits, each anchor found exactly once."""
    if MARKER in src:
        raise ValueError('SELF_CLIENT_ALREADY_APPLIED:' + name)
    for old, new in EDITS[name]:
        if src.count(old) != 1:
            raise ValueError('SELF_CLIENT_SHAPE:' + name)
        src = src.replace(old, new, 1)
    return src


def unedit(name, src):
    """The exact file before the install."""
    for old, new in reversed(EDITS[name]):
        src = src.replace(new, old, 1)
    return src


def build(source, dependencies):
    """{name: new bytes} from the live bytes."""
    return {name: edit(name, source[name].decode('utf-8')).encode('utf-8') for name in TARGETS}


def is_page(name):
    return name.endswith('.html')

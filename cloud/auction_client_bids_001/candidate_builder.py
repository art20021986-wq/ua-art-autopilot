"""Build the AUCTION-CLIENT-BIDS candidate from the exact installed sources (owner 2026-12-19, picture 59, variant 1).

Per-client control «клиент может / не может ставить ставки» (separate from the full block) and a per-client daily bid
limit, managed in the CRM bot next to «⛔ Заблокировать»/«💵 Депозит» (мirrored to managers, rule 12.11), enforced on
the server: a bids-blocked client is refused on POST /api/auction/bid (403) and in «🔨 Ставка за клиента».
- ua_auction_clients.py: columns bids_blocked, bid_limit (additive migration); set_bids_blocked / set_bid_limit.
- ua_auction_bids.py: check() refuses a bids-blocked client ('bids_blocked') and a per-client day limit ('client_limit').
- ua_auction_clients_view.py / ua_auction_clients_bot.py: read live and patched by anchors — the card status «Ставки: …» +
  «Лимит …», the «🚫 Запретить ставки» ⇄ «✅ Разрешить ставки» / «📊 Лимит ставок» buttons and their callback handlers,
  a per-client limit on «🔨 Ставка за клиента», BID_ERRORS/FIELD_ERRORS texts and a bid_limit_prompt. NOT pinned: these
  installed versions drift off-commit, so they are edited in place and the package only ADDS the bids UI and never reverts
  the live module (CLAUDE.md «карточки не меняются неожиданно»).
- ua_auction_web.py: one anchored, idempotent insert in AuctionApp.bid() — a bids-blocked client gets 403 before any
  record is written. The rest of the web module is left byte-for-byte unchanged (owner of the file: session 51).
Nothing else changes: no CRM, no HTML pages (korea.html/kabinet.html), no media, no bot identity.
"""
import base64
import hashlib
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
WEB = 'ua_auction_web.py'
VIEW = 'ua_auction_clients_view.py'
BOT = 'ua_auction_clients_bot.py'
# Installed versions this package was written against; any other live version stops the build (INPUT_HASH).
# clients -> invite_phone_001, bids -> auction_manager_bids_001 (current live).
SOURCE_SHA256 = {
    'ua_auction_clients.py': 'efbe9b1148e22b9b9f89b33f2c616f1b78cc66be44cb45af69a28bc224f8e034',
    'ua_auction_bids.py': 'e8a612675ff8609daf93dcda750afbf4bc6375e95ddb8a815e3a380fdf3c280f',
}
PINNED = tuple(SOURCE_SHA256)  # shipped whole from this package, only when the live sha matches the pin
PATCHED = (WEB, VIEW, BOT)     # read live and edited in place by anchors (their exact bytes drift and are not pinned)
SOURCE_FILES = PINNED + PATCHED
MODULES = PINNED  # kept for callers/tests that list the pinned, shipped modules
DEPENDENCY_SHA256 = {}

# The anchor is the manager-refusal in AuctionApp.bid(); the guard goes right after it (before parsing or recording).
WEB_ANCHOR = (
    "        if client.get('role') == 'manager':  # a site manager does not bid (AUTOSEARCH-003)\n"
    "            return '403 Forbidden', {'error': 'manager'}, []\n"
)
WEB_INSERT = (
    "        record = store.get(client['phone'])  # AUCTION-CLIENT-BIDS-001: ставки клиенту запрещены -> отказ\n"
    "        if record is None or record.get('bids_blocked'):\n"
    "            return '403 Forbidden', {'error': 'bids_blocked'}, []\n"
    "        client = record\n"
)


def patch_web(text):
    """Insert the bids_blocked guard into AuctionApp.bid(); idempotent; raise if the anchor is gone."""
    if "'error': 'bids_blocked'" in text:
        return text  # already patched (idempotent re-run)
    if WEB_ANCHOR not in text:
        raise ValueError('WEB_ANCHOR')
    if text.count(WEB_ANCHOR) != 1:
        raise ValueError('WEB_ANCHOR_AMBIGUOUS')
    if 'import ua_auction_clients as store' not in text:
        raise ValueError('WEB_STORE_IMPORT')
    return text.replace(WEB_ANCHOR, WEB_ANCHOR + WEB_INSERT)


# Each (tag, anchor, replacement) is an exact, single-occurrence edit of the live client-view module. The anchors are
# the parts the bids feature touches (the callback list, the two error tables, the card body and its buttons); they are
# stable across the live drift. A missing or doubled anchor stops the build loudly (VIEW_<TAG>) so the shadow preview
# flags it instead of shipping a half-patch. bid_limit_prompt is appended at the end (top-level order is irrelevant).
VIEW_EDITS = (
    ('DOC',
     "'ac:block:<phone>', 'ac:unblock:<phone>', 'ac:dep:<phone>', 'ac:list', 'ac:days' (bids by date),\n",
     "'ac:block:<phone>', 'ac:unblock:<phone>', 'ac:dep:<phone>', 'ac:list', 'ac:days' (bids by date),\n"
     "'ac:bidsoff:<phone>' / 'ac:bidson:<phone>' (запретить/разрешить ставки клиенту), 'ac:blim:<phone>' (лимит ставок),\n"),
    ('BIDERR',
     "              'blocked': 'Клиент заблокирован — ставка за него невозможна.'}",
     "              'blocked': 'Клиент заблокирован — ставка за него невозможна.',\n"
     "              'bids_blocked': 'Клиенту запрещены ставки — снимите запрет кнопкой «✅ Разрешить ставки».',\n"
     "              'client_limit': 'У клиента исчерпан его дневной лимит ставок.'}"),
    ('FIELD',
     "                'city': 'Напишите город.', 'deposit': 'Передоплата — число от 1000, например 1000.',\n",
     "                'city': 'Напишите город.', 'deposit': 'Передоплата — число от 1000, например 1000.',\n"
     "                'bid_limit': 'Лимит ставок — целое число от 0 до 1000 (0 — без личного лимита).',\n"),
    ('STATS',
     "             'Статус: ' + state, '', '<b>Ставки</b> (время Кореи): %s' % (len(bids) if bids else 'пока нет')]",
     "             'Статус: ' + state,\n"
     "             'Ставки: ' + ('🚫 запрещены' if client.get('bids_blocked') else '✅ разрешены'),\n"
     "             'Лимит ставок в день: ' + ('%d' % client['bid_limit'] if client.get('bid_limit') else '30 (по умолчанию)'),\n"
     "             '', '<b>Ставки</b> (время Кореи): %s' % (len(bids) if bids else 'пока нет')]"),
    ('BTN',
     "    return {'text': _fit('\\n'.join(lines)),\n"
     "            'buttons': [[('🔁 Сменить пароль', 'ac:pw:' + phone), block], [('💵 Депозит', 'ac:dep:' + phone)],\n"
     "                        [('🔨 Ставка за клиента', 'ac:bid:' + phone)], [('К списку клиентов', LIST)]]}",
     "    bids_toggle = (('✅ Разрешить ставки', 'ac:bidson:' + phone) if client.get('bids_blocked')\n"
     "                   else ('🚫 Запретить ставки', 'ac:bidsoff:' + phone))\n"
     "    return {'text': _fit('\\n'.join(lines)),\n"
     "            'buttons': [[('🔁 Сменить пароль', 'ac:pw:' + phone), block],\n"
     "                        [('💵 Депозит', 'ac:dep:' + phone), ('📊 Лимит ставок', 'ac:blim:' + phone)],\n"
     "                        [bids_toggle],\n"
     "                        [('🔨 Ставка за клиента', 'ac:bid:' + phone)], [('К списку клиентов', LIST)]]}"),
)
VIEW_FUNC = (
    "\n\ndef bid_limit_prompt(client):\n"
    '    """«📊 Лимит ставок»: a per-client daily limit on bids; 0 removes the client\'s own limit (AUCTION-CLIENT-BIDS-001)."""\n'
    "    current = '%d' % client['bid_limit'] if client.get('bid_limit') else '30 (по умолчанию)'\n"
    "    return {'text': 'Личный лимит ставок в день для клиента %s %s (сейчас %s).\\n'\n"
    "                    'Напишите число от 0 до 1000 (0 — без личного лимита, останется общий лимит аккаунта 30).%s'\n"
    "                    % (escape(client['surname']), escape(client['name']), current, CANCEL_HINT),\n"
    "            'buttons': []}\n"
)


def patch_view(text):
    """Add the bids UI to the live client-view module in place; idempotent; raise VIEW_<TAG> if an anchor is gone."""
    if 'def bid_limit_prompt(' in text:
        return text  # already patched (idempotent re-run)
    for tag, anchor, replacement in VIEW_EDITS:
        count = text.count(anchor)
        if count != 1:
            raise ValueError('VIEW_%s%s' % (tag, '_AMBIGUOUS' if count else ''))
        text = text.replace(anchor, replacement)
    return text.rstrip('\n') + '\n' + VIEW_FUNC


# The live CRM bot (b85f62a2…) edited in place: the manager-side refusal in _bidder, the two callback branches that
# toggle «ставки» and open the limit prompt, and the limit answer in _answer. Same stable-anchor contract as the view.
BOT_EDITS = (
    ('BIDDER',
     "    if client['blocked']:\n"
     "        raise bids.BidError('blocked')\n"
     "    return client\n",
     "    if client['blocked']:\n"
     "        raise bids.BidError('blocked')\n"
     "    if client.get('bids_blocked'):  # AUCTION-CLIENT-BIDS-001: ставки клиенту запрещены — и за него тоже\n"
     "        raise bids.BidError('bids_blocked')\n"
     "    return client\n"),
    ('CALLBACK',
     "            context.user_data[WAIT] = {'deposit_for': client['phone']}\n"
     "            await _show(query.message, view.deposit_prompt(client))\n"
     "    except store.ClientError as error:\n",
     "            context.user_data[WAIT] = {'deposit_for': client['phone']}\n"
     "            await _show(query.message, view.deposit_prompt(client))\n"
     "        elif action in ('bidsoff', 'bidson'):  # AUCTION-CLIENT-BIDS-001: запретить/разрешить ставки клиенту\n"
     "            context.user_data.pop(WAIT, None)\n"
     "            await asyncio.to_thread(store.set_bids_blocked, arg, action == 'bidsoff')\n"
     "            screen = await asyncio.to_thread(_client_screen, arg, viewer)\n"
     "            screen['text'] = ('🚫 Ставки запрещены.\\n\\n' if action == 'bidsoff' else '✅ Ставки разрешены.\\n\\n') + screen['text']\n"
     "            await _show(query.message, screen, query)\n"
     "        elif action == 'blim':  # «📊 Лимит ставок»: задать личный дневной лимит клиенту\n"
     "            client = await asyncio.to_thread(store.get, arg)\n"
     "            if client is None:\n"
     "                raise store.ClientError('not_found')\n"
     "            context.user_data[WAIT] = {'bidlimit_for': client['phone']}\n"
     "            await _show(query.message, view.bid_limit_prompt(client))\n"
     "    except store.ClientError as error:\n"),
    ('ANSWER',
     "        screen['text'] = '💵 Депозит обновлён.\\n\\n' + screen['text']\n"
     "        await _show(message, screen)\n"
     "        return\n",
     "        screen['text'] = '💵 Депозит обновлён.\\n\\n' + screen['text']\n"
     "        await _show(message, screen)\n"
     "        return\n"
     "    if 'bidlimit_for' in draft:  # AUCTION-CLIENT-BIDS-001: личный дневной лимит ставок\n"
     "        context.user_data.pop(WAIT, None)\n"
     "        client = await asyncio.to_thread(store.set_bid_limit, draft['bidlimit_for'], text)\n"
     "        screen = await asyncio.to_thread(_client_screen, client['phone'], update.effective_user.id)\n"
     "        screen['text'] = '📊 Лимит ставок обновлён.\\n\\n' + screen['text']\n"
     "        await _show(message, screen)\n"
     "        return\n"),
)


def patch_bot(text):
    """Add the bids callbacks to the live CRM bot in place; idempotent; raise BOT_<TAG> if an anchor is gone."""
    if 'AUCTION-CLIENT-BIDS-001' in text:
        return text  # already patched (idempotent re-run)
    for tag, anchor, replacement in BOT_EDITS:
        count = text.count(anchor)
        if count != 1:
            raise ValueError('BOT_%s%s' % (tag, '_AMBIGUOUS' if count else ''))
        text = text.replace(anchor, replacement)
    return text


def build(source, dependencies):
    # Fail closed on any pinned-baseline drift, and name every mismatch with the live sha so a preview pins it exactly.
    # When a pinned module is not the pinned one, also carry its exact bytes out on the exception as `.livedump`
    # (name -> zlib+base64) so the untracked live baseline can be captured and the edit rebased onto it — the shadow
    # preview is the only reader of the live source. This rides deployment_remote's value['livedump'] (an untruncated
    # field), never the 180-char value['error']; it writes nothing and does not relax the fail-closed drift check.
    mismatches, dump = [], {}
    for name, digest in SOURCE_SHA256.items():
        live = hashlib.sha256(source[name]).hexdigest()
        if live != digest:
            mismatches.append('%s pinned=%s live=%s' % (name, digest, live))
            dump[name] = base64.b64encode(zlib.compress(source[name], 9)).decode('ascii')
    if mismatches:
        error = ValueError('INPUT_HASH: ' + ' ; '.join(mismatches))
        error.livedump = dump
        raise error
    candidate = {name: (HERE / name).read_bytes() for name in PINNED}
    candidate[WEB] = patch_web(source[WEB].decode('utf-8')).encode('utf-8')
    candidate[VIEW] = patch_view(source[VIEW].decode('utf-8')).encode('utf-8')
    candidate[BOT] = patch_bot(source[BOT].decode('utf-8')).encode('utf-8')
    return candidate

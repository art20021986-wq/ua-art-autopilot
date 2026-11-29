"""Build the AUTOSEARCH-004 candidate from the exact installed sources (AUTOSEARCH-003, read by AUTOSEARCH4-PROBE-20261129).

Owner 29.11 (tasks/AUTOSEARCH-004.md, mockups 51-AUTOSEARCH4-*.png, «да»): one cabinet for all site managers, clients
from a clean slate, a client and the first request in one form with auctions Korea/Japan/USA, the client's Telegram group
filled by the client bot @UA_artcompany_LLC_bot; owner and managing admin log in by «📱 Отправить мой номер».
- new: ua_lot_sources.py, ua_lot_alerts_telegram.py, ua_lot_alerts_bot.py, ua_site_managers_join.py,
  ua_lot_ai.py («🤖 ШІ-пошук»), ua_ai_key.py (Claude key by message), ua_tg_nick.py («🔎 Перевірити» nick),
  ua_lot_alerts_photo.jpg (from group_photo.py);
- ua_auction_web.py: a larger body (600 KB) only for «alerts/ai» (a photo reduced in the browser);
- replaced: ua_lot_alerts.py (schema 4), ua_lot_alerts_web.py, ua_site_managers.py, ua_site_managers_bot.py,
  ua_site_managers_view.py;
- lead_bot.py: one guarded register call of ua_lot_alerts_bot before the lead desk;
- video/kabinet.html: the AUTOSEARCH-003 manager section removed (back to the exact page before it), then v3 added;
- removed: ua_lot_alerts_whatsapp.py (owner 29.11: WhatsApp out of the cabinet).
Nothing else changes; every edit of a live file must match exactly once.
"""
import hashlib
from pathlib import Path

import cabinet_manager
import cabinet_old
import group_photo

HERE = Path(__file__).resolve().parent
CABINET, LEAD, PHOTO = 'video/kabinet.html', 'lead_bot.py', 'ua_lot_alerts_photo.jpg'
REPLACED = ('ua_lot_alerts.py', 'ua_lot_alerts_web.py', 'ua_site_managers.py', 'ua_site_managers_bot.py',
            'ua_site_managers_view.py', 'ua_auction_web.py')
NEW = ('ua_lot_sources.py', 'ua_lot_alerts_telegram.py', 'ua_lot_alerts_bot.py', 'ua_site_managers_join.py',
       'ua_lot_ai.py', 'ua_ai_key.py', 'ua_tg_nick.py')
REMOVED = ('ua_lot_alerts_whatsapp.py',)
# Installed versions read by AUTOSEARCH4-PROBE-20261129 (run 46231995111); any other version stops the build.
SOURCE_SHA256 = {
    'ua_lot_alerts.py': '9861118983b87d5614ebfa071e9858a0fa3db27fedd95c42810885c2ba20969f',
    'ua_lot_alerts_web.py': '815731f944957d487be5b57c2ac6d6397249109ab1d74cf8ca22efb582d9551b',
    'ua_lot_alerts_whatsapp.py': 'e21a36b27e3ee031cb2ac9aaed9708dab92495cba17904bcfa37675b8f77d4e5',
    'ua_site_managers.py': 'de83034ab097d10aa18bc54097a0097e0c11f93c346ebfecc978b732f044480f',
    'ua_site_managers_bot.py': '009c8584346c723ec7bf3636f9dcea8eb1b15855c6e3e200d54a613c041c7b03',
    'ua_site_managers_view.py': '43a66bed3bdb78b6000c6d9987e04a42f7aca34771d203e5325722bb1842f759',
    LEAD: 'ead9a9a405c4ea32aa921e247f7f1f05f76846d1ca1560af7184e88e3f409240',
    'ua_auction_web.py': '2514859f932a342ffe1d3d4ba256db80a76ad755971f406a7fa506caa48e3df3',
    CABINET: 'c4971837cd70cd913dee0ac84561f6f47ae4d89a37e08510c182260b65745a2e',
}
# Unchanged modules the new code relies on (same probe): pinned, a different version stops the build.
DEPENDENCY_SHA256 = {
    'ua_auction_clients.py': 'b11af703b02c2b078db7e4bea55e95643f0c0d5a8232e259582664dbf312a797',
    'ua_auction_clients_bot.py': 'a564a89956f3d54480b7c8c9e11ddec14617854f3cb74a1d01564caec4da55c0',
    'ua_lot_alerts_view.py': 'e7535e63d280efcb9cb0f9673389e86504a7a95f49ea02574319a10e06dbc10a',
}
# The exact page before any manager section (removing the AUTOSEARCH-003 section must give it back).
CABINET_BEFORE = 'b74c5ba586b6071c930eb3bd53f502ca2ff23c708ac6cff7912c6243d63fb212'
SOURCE_FILES = tuple(SOURCE_SHA256)
LEAD_MARK = '    # LEAD-FOLDERS-001: the lead desk'
LEAD_HOOK = ('    # AUTOSEARCH-004: client Telegram groups (link from the manager cabinet, branded group, matching cars)\n'
             '    try:\n'
             '        import ua_lot_alerts_bot\n'
             '        ua_lot_alerts_bot.register(app)\n'
             '    except Exception as e:\n'
             "        logging.error('ua_lot_alerts_bot не подключён: %s', e)\n")


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def lead(text):
    if text.count(LEAD_MARK) != 1 or 'ua_lot_alerts_bot' in text:
        raise ValueError('LEAD_BOT_UNEXPECTED')
    return text.replace(LEAD_MARK, LEAD_HOOK + LEAD_MARK)


def cabinet(page):
    """«Мій кабінет» without the AUTOSEARCH-003 manager section, then with the AUTOSEARCH-004 cabinet."""
    for part in (cabinet_old.SECTION, cabinet_old.STYLE, cabinet_old.SCRIPT):
        if page.count(part) != 1:
            raise ValueError('CABINET_V2_UNEXPECTED')
        page = page.replace(part, '')
    return page, cabinet_manager.cabinet(page)


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise ValueError('INPUT_HASH:' + name)
    for name, digest in DEPENDENCY_SHA256.items():
        if _sha(dependencies[name]) != digest:
            raise ValueError('DEPENDENCY_HASH:' + name)
    candidate = {name: (HERE / name).read_bytes() for name in REPLACED + NEW}
    candidate[PHOTO] = group_photo.PHOTO
    candidate[LEAD] = lead(source[LEAD].decode('utf-8')).encode('utf-8')
    restored, page = cabinet(source[CABINET].decode('utf-8'))
    if _sha(restored.encode('utf-8')) != CABINET_BEFORE:
        raise ValueError('CABINET_NOT_RESTORED')
    candidate[CABINET] = page.encode('utf-8')
    candidate.update({name: None for name in REMOVED})
    return candidate

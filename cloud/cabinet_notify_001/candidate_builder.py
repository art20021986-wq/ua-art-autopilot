"""Build the CABINET-NOTIFICATIONS-001 part B candidate from the live «Мій кабінет» (after CABINET-SEARCH-V2).

Owner 14.12 («Да, пусть будет» to pictures cabinet-notifications-1/-2): a «🔔 Сповіщення» section above «Ваші запити на
пошук» shows the client the same car notifications the bot sends to his Telegram group.
- video/kabinet.html only: the new client layer ua-cab-notify-v1 is added on top; join-v4, mirror-v4, manager-v13,
  search-v2 and ref-v1 stay (nothing is stripped). No application/CRM change — the two feed endpoints are part A
  (ua_lot_alerts_web.py), owned by session CABINET-NOTIFICATIONS-001.
"""
import hashlib

import cabinet_notify

CABINET = 'video/kabinet.html'
REPLACED, NEW = (), ()
SOURCE_SHA256 = {CABINET: '8f1da44b93c4481f27190b2a005af6158bfa47a3e2d8aeafe6a137cb12e06678'}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    return cabinet_notify.apply(live)


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise ValueError('INPUT_HASH:' + name)
    return {CABINET: page(source[CABINET].decode('utf-8')).encode('utf-8')}

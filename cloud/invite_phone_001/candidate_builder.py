"""Build the INVITE-PHONE-001 candidate from the installed files (after REFERRAL-001 stage 2).

Owner 06.12: a client without a Telegram @nick — the phone goes into «Telegram @нік або телефон» as copied (spaces and
the invisible marks iPhone/Telegram add); without a nick the work Telegram account checks the number before the link.
- replaced: ua_auction_clients.py (phone(): invisible marks dropped), ua_work_tg.py (has_telegram), ua_lot_alerts_web.py
  (alerts/invite: phone in the Telegram field, the Telegram check, «tg_missing» / «tg_other»);
- video/kabinet.html: ua-manager-v11 taken off byte for byte, v12 (field label, «Перевіряю Telegram…», messages) put in.
"""
import hashlib
from pathlib import Path

import cabinet_manager
import page_strip

HERE = Path(__file__).resolve().parent
CABINET = 'video/kabinet.html'
REPLACED = ('ua_auction_clients.py', 'ua_work_tg.py', 'ua_lot_alerts_web.py')
NEW = ()
SOURCE_SHA256 = {
    'ua_auction_clients.py': 'b11af703b02c2b078db7e4bea55e95643f0c0d5a8232e259582664dbf312a797',
    'ua_work_tg.py': '0369abc7fbbdd482556726ae437bc4218cc834dcce04c8efc414c6abcd462048',
    'ua_lot_alerts_web.py': 'c284e0f2b414a3c42af87ad13dd16ba8f7722847abdb53490736980dd0f9a6ef',
    CABINET: '490dce3b5a185ce4c1f816d57695c47c5acc42c453e787421ae7e98e7911571f',
}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    return cabinet_manager.cabinet(page_strip.strip(live))


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise ValueError('INPUT_HASH:' + name)
    candidate = {name: (HERE / name).read_bytes() for name in REPLACED + NEW}
    candidate[CABINET] = page(source[CABINET].decode('utf-8')).encode('utf-8')
    return candidate

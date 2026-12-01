"""Build the REFERRAL-001 stage 2 candidate from the installed files (stage 1, CLIENT-SEARCH-001, CRM bot bids module).

Owner 01.12 (through the coordinator: mockup 93, «first car» = the friend's first contract in the CRM): the owner's
«🎁 Рекомендації», an hourly read-only check of crm_orders by the friend's phone, «$100 до виплати» to the owner in the
CRM bot and «✅ Позначити виплаченим».
- new: ua_referrals_bot.py (CRM bot: the hourly check, the owner's message, the paid button);
- replaced: ua_referrals.py (first contract, notices, paid, owner summary), ua_lot_alerts_web.py (referrals in the
  owner's state, alerts/ref_paid), ua_auction_bids_bot.py (one hook: registers ua_referrals_bot);
- video/kabinet.html: ua-manager-v10 taken off byte for byte, v11 (tab «🎁 Рекомендації») put in; other layers stay.
"""
import hashlib
from pathlib import Path

import cabinet_manager
import page_strip

HERE = Path(__file__).resolve().parent
CABINET = 'video/kabinet.html'
REPLACED = ('ua_referrals.py', 'ua_lot_alerts_web.py', 'ua_auction_bids_bot.py')
NEW = ('ua_referrals_bot.py',)
SOURCE_SHA256 = {
    'ua_referrals.py': '541cb0b7e45aaa17af9f4c6a55fce6d0b8302fcf322f1053c884cb258623bcb9',
    'ua_lot_alerts_web.py': '2ba7e1bbf0bb39eafadd7f16d86290f23f774167c5664337905d00726a6303fa',
    'ua_auction_bids_bot.py': '0e33bcde0f6ec3b8e79082589864bca9f73c6f4df23a0cc9c95bb8cae01ae8f5',
    CABINET: '95d8b3c45b71aa9957f3a2b6dc373a1c011005f144c44dce70c31adb71336ecc',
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

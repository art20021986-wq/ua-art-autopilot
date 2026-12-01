"""Build the REFERRAL-001 stage 1 candidate from the installed files (CLIENT-SEARCH-001, CABINET-FIX-001 stage 3).

Owner 01.12 (through the coordinator; mockup 93, places and terms «да»): every client invites friends from «Мій
кабінет» («🎁 Запросіть друга»); who invited whom is kept; $100 for a friend's first car comes with stage 2.
- new: ua_referrals.py (auction_clients/referrals.db: referrer → friend, guards);
- replaced: ua_lot_alerts_web.py (GET alerts/ref, POST alerts/ref_invite — for the client only);
- video/kabinet.html: the layer ua-cab-ref-v1 added after «🔎 Автопошук авто»; nothing else changes.
"""
import hashlib
from pathlib import Path

import cabinet_referral

HERE = Path(__file__).resolve().parent
CABINET = 'video/kabinet.html'
REPLACED = ('ua_lot_alerts_web.py',)
NEW = ('ua_referrals.py',)
SOURCE_SHA256 = {
    'ua_lot_alerts_web.py': '4526410a84a3be64f9c86853754667be7339a19b984749ec7d6dbc3f4b05039c',
    CABINET: '55ffd26befebf1f7ec7a1eab0100f97ec2697b5d05cef9b020e4a46c5b597c09',
}
DEPENDENCY_SHA256 = {
    'ua_client_invite.py': '9fcd8afe58f9c3cbe6808f0529a6dd439f8979f4f3a3b4cec10a10cfb4374981',
}
SOURCE_FILES = tuple(SOURCE_SHA256)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise ValueError('INPUT_HASH:' + name)
    for name, digest in DEPENDENCY_SHA256.items():
        if _sha(dependencies[name]) != digest:
            raise ValueError('DEPENDENCY_HASH:' + name)
    candidate = {name: (HERE / name).read_bytes() for name in REPLACED + NEW}
    candidate[CABINET] = cabinet_referral.apply(source[CABINET].decode('utf-8')).encode('utf-8')
    return candidate

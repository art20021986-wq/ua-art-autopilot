"""Build the CABINET-FIX-001 stage 3 candidate from the installed files (stage 1 and stage 2).

Owner 30.11 (tasks/CABINET-FIX-001.md, pictures 3, 4 = mockups 72, 71, 82; mockup 83; «Да. Номер 1, 2. Да.»):
«➕ Новий клієнт» for the owner and Oleg — surname, name, phone, @nick, wholesale or retail, how many car searches
(1 by default) -> an invite link for 7 days; the client signs in with Google (ID token checked on the server, RS256 with
Google's keys), gets a site login, the search limit, a place in the client base and his group «Ім'я · Автоподбор UA
ART» (the work account, if connected; protected from forwarding); in «🗂 Клієнти та групи» wholesale/retail and
«− N +» right in the list; in a client's cabinet «✏» has wholesale/retail; the work Telegram block for the owner.
- new: ua_client_invite.py, ua_google_id.py, ua_client_join.py;
- replaced: ua_auction_web.py (invite page, Google sign-in), ua_lot_alerts_web.py (alerts/invite, alerts/client_edit),
  ua_lot_alerts.py (add_contact), ua_lot_alerts_telegram.py (group title), ua_work_tg.py (no forwarding);
- video/kabinet.html: v7 and mirror-v2 taken off byte for byte (page_strip), then v8, mirror-v3 and the Google layer.
Nothing else changes.
"""
import hashlib
from pathlib import Path

import cabinet_join
import cabinet_manager
import cabinet_mirror
import page_strip

HERE = Path(__file__).resolve().parent
CABINET = 'video/kabinet.html'
REPLACED = ('ua_auction_web.py', 'ua_lot_alerts_web.py', 'ua_lot_alerts.py', 'ua_lot_alerts_telegram.py', 'ua_work_tg.py')
NEW = ('ua_client_invite.py', 'ua_google_id.py', 'ua_client_join.py')
SOURCE_SHA256 = {
    'ua_auction_web.py': '64e2682122e108808df72dc3add4c3fe9cec20df2688acb653a2c4d6db5928af',
    'ua_lot_alerts_web.py': '26fa0d34149724e1a7b55806191d39b8c3bdee1c0a6cb68e2815cd7d3e88760e',
    'ua_lot_alerts.py': '25c273cf00adf0b1f720d35cbfdcada9c3073b50de2c14cfeb3becef17f97d53',
    'ua_lot_alerts_telegram.py': '5f4b3ea278bf496e16df2524e9ea3d7d09a3cf2d2b3da9ea8eed8f58b87430ac',
    'ua_work_tg.py': '1529ac5d918758025c3f8a29cecefbed58bb7c6e6f51d7321d6d44502dd484e5',
    CABINET: '47db8f5d27abd1f44f958bff5d23ec8166f08555224467c62b6876aef738b0de',
}
DEPENDENCY_SHA256 = {
    'ua_auction_clients.py': 'b11af703b02c2b078db7e4bea55e95643f0c0d5a8232e259582664dbf312a797',
    'ua_client_future.py': 'c485bdffe65830c3fbe3fcd06941d39049e7263b905b002ad48605496a8b7de9',
    'ua_site_roles.py': '1bd072bff2fa27e4d48ecb6273409453922298629faea2dd9db4bf7b42916488',
    'ua_site_managers.py': 'bf4e7b675b82380bcc40c5265566ca69a4d47be2ad2689b71802c4a25ad5662f',
    'ua_tg_nick.py': '5a9f98e83faf078d2a1f1575e2780343a20d3f97e3cca5ebb655b8cb354e9c4a',
    'ua_cab_people.py': '646dc6d37ecccf6be80fe508ee2aa45cf542962562458393f35810ea8c8c216c',
}
SOURCE_FILES = tuple(SOURCE_SHA256)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    """The new «Мій кабінет» from the live one (after stage 2)."""
    return cabinet_mirror.apply(cabinet_join.apply(cabinet_manager.cabinet(page_strip.strip(live))))


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise ValueError('INPUT_HASH:' + name)
    for name, digest in DEPENDENCY_SHA256.items():
        if _sha(dependencies[name]) != digest:
            raise ValueError('DEPENDENCY_HASH:' + name)
    candidate = {name: (HERE / name).read_bytes() for name in REPLACED + NEW}
    candidate[CABINET] = page(source[CABINET].decode('utf-8')).encode('utf-8')
    return candidate

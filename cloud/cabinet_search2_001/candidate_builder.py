"""Build the CABINET-SEARCH-V2 candidate from the installed files (CLIENT-SEARCH-001, INVITE-PHONE-001, JOIN-WELCOME-001).

Owner 11.12: in «Мій кабінет» the client's search block is tidied up —
- «➕ Новий пошук» becomes collapsible: a header cap on top, the form in its own framed box below;
- each saved search becomes collapsible too (cap → «де шукаємо · надіслано N» + «✏ Редагувати» / «✕ Видалити»);
- «Пробіг до, км» accepts an exact number or a step from a datalist;
- «✏ Редагувати» opens the same form filled with the saved search and saves it (id and the «надіслано» count kept).
Changes:
- replaced ua_client_search.py (expose each request's criteria), ua_lot_alerts.py (update_request),
  ua_lot_alerts_web.py (alerts/my_edit);
- video/kabinet.html: the client layer ua-cab-search-v1 taken off byte for byte, ua-cab-search-v2 put in;
  join-v4, mirror-v4, manager-v12 and ref-v1 stay.
"""
import hashlib
from pathlib import Path

import cabinet_search
import page_strip

HERE = Path(__file__).resolve().parent
CABINET = 'video/kabinet.html'
REPLACED = ('ua_client_search.py', 'ua_lot_alerts.py', 'ua_lot_alerts_web.py')
NEW = ()
SOURCE_SHA256 = {
    'ua_client_search.py': '3dd2fb4084b465f77e8e78d7b4d9a7c01aaa7026664aea9a40a4678a539dd1dc',
    'ua_lot_alerts.py': '4cb79d049cd40897d6302b3abdba7f6613c9d1b5fc7ebcd87779fc3ad7dfbace',
    'ua_lot_alerts_web.py': '0a2da666822618bb15e2128f4214e0bcf1e604df981b334dd8db78dca5904300',
    CABINET: '39e375ad4eb8cf52827b73e18e858e71ca6b462c24f0d343791424243476a6a1',
}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    return cabinet_search.apply(page_strip.strip(live))


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise ValueError('INPUT_HASH:' + name)
    candidate = {name: (HERE / name).read_bytes() for name in REPLACED + NEW}
    candidate[CABINET] = page(source[CABINET].decode('utf-8')).encode('utf-8')
    return candidate

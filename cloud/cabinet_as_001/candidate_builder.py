"""Build the CABINET-AS-001 candidate from the installed files (after CLIENT-SEARCH-001).

Owner 11.12: entering someone's cabinet must look exactly as that person sees it, with one small button back to one's own
cabinet; a client's future car and visible blocks are edited in «👥 Люди» instead of inside that view.
- video/kabinet.html: ua-manager-v10 and ua-cab-mirror-v4 taken off byte for byte (page_strip), then ua-cab-mirror-v5
  (one-to-one view + «↩ Повернутися до свого кабінету») and ua-manager-v11 («✏ Авто та блоки» in «Люди») put in; the
  client search layer ua-cab-search-v1 and the Google layer join-v1 stay unchanged.
- replaced: ua_lot_alerts_web.py (alerts/future edits a client's future car/blocks by phone from «Люди»; the acting-as
  view renders one-to-one — staff list hides only oneself, each client carries its future for the editor).
"""
import hashlib
from pathlib import Path

import cabinet_manager
import cabinet_mirror
import cabinet_search
import page_strip

HERE = Path(__file__).resolve().parent
CABINET = 'video/kabinet.html'
REPLACED = ('ua_lot_alerts_web.py',)
NEW = ()
SOURCE_SHA256 = {
    'ua_lot_alerts_web.py': '4526410a84a3be64f9c86853754667be7339a19b984749ec7d6dbc3f4b05039c',
    CABINET: '55ffd26befebf1f7ec7a1eab0100f97ec2697b5d05cef9b020e4a46c5b597c09',
}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    return cabinet_search.apply(cabinet_manager.cabinet(cabinet_mirror.apply(page_strip.strip(live))))


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise ValueError('INPUT_HASH:' + name)
    candidate = {name: (HERE / name).read_bytes() for name in REPLACED + NEW}
    candidate[CABINET] = page(source[CABINET].decode('utf-8')).encode('utf-8')
    return candidate

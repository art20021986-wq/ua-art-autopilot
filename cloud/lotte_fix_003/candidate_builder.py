"""Build the LOTTE-SCORE-001 package (owner «Да» 30.11 03:14Z, event 1a0c0ed5: the condition grade written like the Korea lots, «A/C» -> «AC»).

Earlier: the AUCTION-AUTO-FIX2 package (follow-up of AUCTION-AUTO-FIX, same owner «Да» 39fcc463; coordinator 29.11 23:42Z:
13 of 710 cars still had no name — probe LOTTE-NAMES-PROBE-20261130: their name is the English line, no maker bracket).

Earlier: the AUCTION-AUTO-FIX package (AUCTION-AUTO-001 follow-up, owner «да» 586dd6d6 to the Lotte cars on the site;
coordinator: fix what the first live run showed, 29.11 16:2xZ).

Replaced: lotte_auction/listing.py only — the maker found by the model when Lotte's Korean name is not in the list (45
cars), Korean trim words in Latin letters and any other Hangul word dropped (nothing Korean on the page), the year before
the model skipped («2023 TIVOLI …», 19 cars), engine sizes like 1.35. The installed listing.py must be the one
AUCTION-AUTO-INSTALL-20261129 installed; nothing else changes (the page, the bot, the task stay).
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
LISTING = 'lotte_auction/listing.py'
REPLACED = {LISTING: 'lauc_listing.py'}
NEW, NEW_BYTES, EDITS = {}, {}, {}
INSTALLED_LISTING = '28a447260b3897a7c61dd20215731be30cec654ad40abf443502342ff2bd4a46'  # AUCTION-AUTO-FIX2-INSTALL-20261130
DEPENDENCY_SHA256 = {}
# The Korea page as AUCTION-AUTO-001 left it (public check only; this release does not touch it).
KOREA_JSON = 'fetch("/video/korea/lots.json",{cache:"no-cache"}).then(function(r){return r.ok?r.json():{lots:[]};})'
LOTTE_JSON = ('fetch("/video/lotte/lots.json",{cache:"no-cache"}).then(function(r){return r.ok?r.json():{lots:[]};})'
              '.catch(function(){return {lots:[]};})')
LOAD = (KOREA_JSON + '.then(function(d){lots=d.lots||[];',
        'Promise.all([' + KOREA_JSON + ',' + LOTTE_JSON + ']).then(function(a){var d=a[0];'
        'd.lots=(d.lots||[]).concat(a[1].lots||[]);return d;}).then(function(d){lots=d.lots||[];')
GALLERY = ("if (id) fetch('/video/korea/gallery/' + encodeURIComponent(id) + '.json')",
           "if (id) fetch((/^7\\d{15}$/.test(id) ? '/video/lotte/gallery/' : '/video/korea/gallery/') + "
           "encodeURIComponent(id) + '.json')")


def targets(root):
    return tuple(REPLACED)


def undo(text, pairs):
    return text


def build(source, dependencies):
    if hashlib.sha256(source[LISTING]).hexdigest() != INSTALLED_LISTING:
        raise ValueError('AUCTION_AUTO_FIX_LISTING_UNEXPECTED')
    return {name: (HERE/local).read_bytes() for name, local in REPLACED.items()}


def is_page(name):
    return name.endswith('.html')

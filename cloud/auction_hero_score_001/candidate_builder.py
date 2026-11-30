"""Build the AUCTION-HERO-SCORE package: two owner-approved changes in one install (owner asked to combine installs).

1. AUCTION-HERO-001 (owner 30.11 04:13:39Z, event 1571c6ca, coordinator chat; mockup v2): video/korea.html,
   video/japan.html, video/usa.html — the yellow strip and the picture hero go; the hero h1 and its paragraph (texts
   unchanged, agreed with session 44 for search) stand first in section#lots, then the country switcher
   «Корея / Японія / США»; the block «Два способи…» stays. Exact edits from hero_edits.py (live pages of 30.11).
2. LOTTE-SCORE-001 (owner «Да» 30.11 03:14Z, event 1a0c0ed5): lotte_auction/listing.py writes the Lotte condition
   grade like the Korea lots («A/C» -> «AC»). The installed listing.py must be AUCTION-AUTO-FIX2's.
Every page edit must match exactly once; the page without the edits is the page as it was.
"""
import hashlib
from pathlib import Path

from hero_edits import EDITS

HERE = Path(__file__).resolve().parent
LISTING = 'lotte_auction/listing.py'
REPLACED = {LISTING: 'lauc_listing.py'}
NEW, NEW_BYTES = {}, {}
PAGES = tuple(sorted(EDITS))
MARK = '<style id="ua-auction-hero-v1">'
INSTALLED_LISTING = '28a447260b3897a7c61dd20215731be30cec654ad40abf443502342ff2bd4a46'  # AUCTION-AUTO-FIX2-INSTALL-20261130
DEPENDENCY_SHA256 = {}
# The Korea page as AUCTION-AUTO-001 left it (public check only; this release keeps it).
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
    """Existing files the candidate replaces."""
    return tuple(REPLACED) + PAGES


def apply(text, pairs, name):
    if MARK in text:
        raise ValueError('AUCTION_HERO_ALREADY_APPLIED:' + name)
    for old, new in pairs:
        if text.count(old) != 1:
            raise ValueError('AUCTION_HERO_ANCHOR:' + name + ':' + old[:40])
        text = text.replace(old, new)
    return text


def undo(text, name):
    """The page with the edits taken out (the exact page before the install)."""
    for old, new in reversed(EDITS[name]):
        text = text.replace(new, old, 1)
    return text


def build(source, dependencies):
    """{name: new bytes}."""
    if hashlib.sha256(source[LISTING]).hexdigest() != INSTALLED_LISTING:
        raise ValueError('AUCTION_AUTO_FIX_LISTING_UNEXPECTED')
    result = {name: (HERE/local).read_bytes() for name, local in REPLACED.items()}
    for name in PAGES:
        result[name] = apply(source[name].decode('utf-8'), EDITS[name], name).encode('utf-8')
    return result


def is_page(name):
    return name.endswith('.html')

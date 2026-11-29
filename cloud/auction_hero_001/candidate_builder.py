"""Build the AUCTION-HERO-001 candidate: the three auction pages without the yellow strip and the hero, with a country
switcher first in section#lots.

video/korea.html, video/japan.html: the strip #ua-korea-offer and the hero .kr-hero go; its h1 and its paragraph (texts
unchanged, agreed with session 44 for search) stand first in section#lots, then the switcher «Корея / Японія / США».
video/usa.html: the strip .ua-us-offer goes; the switcher stands first in section#lots. The block «Два способи…» stays.
Exact edits from hero_edits.py; each live text must occur exactly once; the page without the edits is the page as it was.
No writer rewrites these pages, so rollback restores them byte for byte.
"""
from hero_edits import EDITS

PAGES = tuple(sorted(EDITS))
MARK = '<style id="ua-auction-hero-v1">'
DEPENDENCY_SHA256 = {}


def targets(root):
    """Existing files the candidate replaces."""
    return PAGES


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
    return {name: apply(source[name].decode('utf-8'), EDITS[name], name).encode('utf-8') for name in PAGES}


def is_page(name):
    return name.endswith('.html')

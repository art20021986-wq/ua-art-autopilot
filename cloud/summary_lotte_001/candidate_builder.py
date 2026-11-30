"""Build the SUMMARY-LOTTE-001 package (owner «да» 2026-11-30T07:24:09Z, session 40 chat, event dceaeefd: the home page
Korea count includes the Lotte cars, so it matches the Korea page).

Replaced: ua_auction_summary.py only (the hourly summary video/auctions/summary.json): Korea = video/korea/lots.json +
video/lotte/lots.json; a country's total = every car of its lists. The installed module must be SEARCH-HOME-001 B's;
nothing else changes (the page, the bot, the hourly task stay; the next hourly run writes the new numbers).
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODULE = 'ua_auction_summary.py'
REPLACED = {MODULE: 'ua_auction_summary.py'}
NEW, NEW_BYTES, EDITS = {}, {}, {}
INSTALLED_MODULE = 'cc2894e593a733db1595f27acec34880858c097f896299720d94af139a8c242b'  # SEARCH-HOME-001 B (cloud/search_home_b_001)
DEPENDENCY_SHA256 = {}


def targets(root):
    return tuple(REPLACED)


def undo(text, pairs):
    return text


def build(source, dependencies):
    if hashlib.sha256(source[MODULE]).hexdigest() != INSTALLED_MODULE:
        raise ValueError('SUMMARY_MODULE_UNEXPECTED')
    return {name: (HERE/local).read_bytes() for name, local in REPLACED.items()}


def is_page(name):
    return name.endswith('.html')

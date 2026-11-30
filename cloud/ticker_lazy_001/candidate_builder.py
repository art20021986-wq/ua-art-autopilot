"""Build the TICKER-LAZY-001 candidate (owner 2026-11-30: the home page photos load only when scrolled to): only
korea_auction/ticker.py changes — every card picture of the common ticker (video/korea/ticker.html, the home page) gets
loading="lazy" (decoding="async" and the 240x180 size stay as they are). The ticker imports only country_tabs.py and
fuel.py; they and the live ticker.py must be exactly as USA-PAGE-INSTALL-20261128-R2 left them; the build refuses a
server where they differ. Zipped flat as kauc_ticker.py.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
KOREA_MODULES = ('ticker',)  # every other korea_auction file stays as installed
INSTALLED_SHA256 = {
    'korea_auction/__init__.py': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
    'korea_auction/country_tabs.py': '100334b589f8b8e59e78860207ac296dbccece42c357fc2cbee545a520db15c4',
    'korea_auction/fuel.py': '4a51b053b72dec115e5a5468f843199071598229a0bdce56ee46562404e8c676',
    'korea_auction/ticker.py': '325c80f2bb25fcaff476f35fea7bf053a24770f9d9be8ac9abcbae586a9545bb',
}
SOURCE_FILES = tuple(sorted(INSTALLED_SHA256))
DEPENDENCY_SHA256 = {}


def build(source, dependencies, here=HERE, sha=None):
    if sha is not None and {name: sha(source[name]) for name in INSTALLED_SHA256} != INSTALLED_SHA256:
        raise ValueError('KOREA_INSTALLED_TICKER_UNEXPECTED')
    return {'korea_auction/%s.py' % name: (here / ('kauc_%s.py' % name)).read_bytes() for name in KOREA_MODULES}


def is_page(name):
    return False  # no page is part of this release (the Korea hourly task redraws video/korea/ticker.html)

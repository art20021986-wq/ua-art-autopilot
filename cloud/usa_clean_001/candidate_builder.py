"""Build the USA-CLEAN candidate (owner 2026-12-21, coordinator chat): only usa_auction/views.py, which cleans two
condition values in lots.json (airbags without the next section's heading, the start code without IAAI's explanation).
Every other collector file and usa_ticker_job.py stay exactly as USA-MAX-INSTALL-20261219-R4 left them; the build
refuses a server where any collector file differs. Zipped flat as uauc_<module>.py.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
USA_MODULES = ('views',)  # every other collector file and usa_ticker_job.py stay as installed
# state/receipts/USA-MAX-INSTALL-20261219-R4.json code_sha256 (run 50739690273): the collector as installed today
# (__init__.py and usa_ticker_job.py: unchanged since USA-RESTORE-INSTALL-20261219).
INSTALLED_SHA256 = {
    'usa_auction/__init__.py': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
    'usa_auction/fetch.py': '178ef079c07b6ff975dd5faefddfcb2da4480dbf641024b90969fe464570db90',
    'usa_auction/job.py': 'fe55427f887851485895f6a3ed8187a0a2eb405c7419291eac327e281e59a88f',
    'usa_auction/pages.py': '529a9795150e86ebd5be3d935ac2dec9332739dbec1040cd12aab7ce72765ce3',
    'usa_auction/selection.py': 'b88999e5aebb02ee07e659b514844048601605ec55bef31e182f9e7f14332a6b',
    'usa_auction/views.py': '7a685ec6e379178de7fcbc92fb1415f6c66cbef29a2faecc21a3bc2ddc467ce4',
    'usa_ticker_job.py': '080f34f1efff843e59afdb33d734cb8a42bc521b639d206f18ac9f06088c6f34',
}
SOURCE_FILES = tuple(sorted(INSTALLED_SHA256))
DEPENDENCY_SHA256 = {}


def build(source, dependencies, here=HERE, sha=None):
    """{server path: bytes} of the replaced module; refuses unless every installed collector file is as
    USA-MAX-INSTALL-20261219-R4 left it."""
    if sha is not None and {name: sha(source[name]) for name in INSTALLED_SHA256} != INSTALLED_SHA256:
        raise ValueError('USA_INSTALLED_COLLECTOR_UNEXPECTED')
    return {'usa_auction/%s.py' % name: (here / ('uauc_%s.py' % name)).read_bytes() for name in USA_MODULES}


def is_page(name):
    return False  # no page is part of this release

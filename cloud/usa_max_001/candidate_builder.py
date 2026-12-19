"""Build the USA-MAX candidate (owner 2026-12-19: «покажи максимальное количество»): usa_auction/selection.py (the
wider model and damage lists, from 2013, 10 of a model, up to 500 lots), job.py (240 gentle requests a run, every
model address of IAAI's sitemap, a listing that does not answer waits its turn, a lot page read before the condition
fields read once more), fetch.py (Imperva's «Pardon Our Interruption» page stops the run like any refusal), pages.py
and views.py (the condition fields of the USA card: start code, airbags, keys, loss type, odometer status, secondary
damage, title). __init__.py and usa_ticker_job.py stay exactly as USA-RESTORE-INSTALL-20261219 left them; the build
refuses a server where any collector file differs. Zipped flat as uauc_<module>.py.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
USA_MODULES = ('fetch', 'job', 'pages', 'selection', 'views')  # __init__.py and usa_ticker_job.py stay as installed
# state/receipts/USA-RESTORE-INSTALL-20261219.json code_sha256 (run 50457310118): the collector as installed today.
INSTALLED_SHA256 = {
    'usa_auction/__init__.py': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
    'usa_auction/fetch.py': 'bc172cd46dde788345a7a67d0dbd89b4d8def0b8afbb17d7c99d024a133370e0',
    'usa_auction/job.py': '154451c2178b9c8673154098f2841dd5c8a259decd5a0bb35e4f15e92557e9bf',
    'usa_auction/pages.py': '8f8e437ab2a69b4c6c621c31579cb2ae6167cdc02ded906bf89fa1616f9bf550',
    'usa_auction/selection.py': '9d436345f5f1103b2b19e47e5888e9b65f58d1c6b0351ed46c8d2f1215eca49d',
    'usa_auction/views.py': 'f904f912f241ce46246855b4634acb3b5cf0fd0392965c27662f345815013768',
    'usa_ticker_job.py': '080f34f1efff843e59afdb33d734cb8a42bc521b639d206f18ac9f06088c6f34',
}
SOURCE_FILES = tuple(sorted(INSTALLED_SHA256))
DEPENDENCY_SHA256 = {}


def build(source, dependencies, here=HERE, sha=None):
    """{server path: bytes} of the five replaced modules; refuses unless every installed collector file is as
    USA-RESTORE-INSTALL-20261219 left it."""
    if sha is not None and {name: sha(source[name]) for name in INSTALLED_SHA256} != INSTALLED_SHA256:
        raise ValueError('USA_INSTALLED_COLLECTOR_UNEXPECTED')
    return {'usa_auction/%s.py' % name: (here / ('uauc_%s.py' % name)).read_bytes() for name in USA_MODULES}


def is_page(name):
    return False  # no page is part of this release

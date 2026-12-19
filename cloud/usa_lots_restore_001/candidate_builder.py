"""USA-RESTORE: put back on the server only the USA IAAI lots collector that USA-REMOVE-INSTALL-20261211 removed.

Restored exactly as it was last installed (USA-LOTS-FIX6-INSTALL-20261128; nothing changed it afterwards):
usa_auction/ (__init__, fetch, job, pages, selection, views; zipped flat as uauc_<module>.py), its hourly launcher
usa_ticker_job.py (the bytes USA-LOTS-INSTALL-20261127 wrote) and its hourly scheduled task. usa_auction_data/ and the
published lots (video/usa/lots.json, feed.json, gallery/, lots/) are written by the job's own first run.
Not restored (removed by the owner, they stay removed): usa_costs.py, usa_tariffs_sync.py and its task,
video/usa/tariffs.json, video/usa/usa-calc.js and the lots block of video/usa.html. No page, korea_auction, CRM or bot
change.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
USA_MODULES = ('__init__', 'fetch', 'job', 'pages', 'selection', 'views')
LAUNCHER = 'usa_ticker_job.py'
LAUNCHER_SOURCE = (b'"""Hourly PythonAnywhere task: the USA lots of IAAI\'s open pages (usa_auction.job)."""\n'
                   b'import sys\n\nfrom usa_auction import job\n\nsys.exit(job.main())\n')
# The files as the server held them until USA-REMOVE (cloud/usa_lots_fix_006/candidate_builder.py INSTALLED_SHA256 and
# its deployment_plan.json "after" for job.py and selection.py).
RESTORED_SHA256 = {
    'usa_auction/__init__.py': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
    'usa_auction/fetch.py': 'bc172cd46dde788345a7a67d0dbd89b4d8def0b8afbb17d7c99d024a133370e0',
    'usa_auction/job.py': '154451c2178b9c8673154098f2841dd5c8a259decd5a0bb35e4f15e92557e9bf',
    'usa_auction/pages.py': '8f8e437ab2a69b4c6c621c31579cb2ae6167cdc02ded906bf89fa1616f9bf550',
    'usa_auction/selection.py': '9d436345f5f1103b2b19e47e5888e9b65f58d1c6b0351ed46c8d2f1215eca49d',
    'usa_auction/views.py': 'f904f912f241ce46246855b4634acb3b5cf0fd0392965c27662f345815013768',
    'usa_ticker_job.py': '080f34f1efff843e59afdb33d734cb8a42bc521b639d206f18ac9f06088c6f34',
}
# The hourly task, as USA-LOTS-INSTALL-20261127 created it (USA-REMOVE matched it by this exact command).
JOB_COMMAND = 'python3.10 /home/Carix/usa_ticker_job.py'
JOB_DESCRIPTION = 'UA ART USA auctions (IAAI open pages)'
JOB_DELAY_MINUTES = 2  # first run within minutes of the install, then hourly at that minute (as USA-LOTS-INSTALL)
FOLDER = 'usa_auction'
DATA = 'usa_auction_data'
WEB = 'video/usa'
# What the job writes and only that (a rollback removes it with the collector); video/usa.html and every other file
# under video/ stay.
OUTPUTS = ('video/usa/lots.json', 'video/usa/feed.json', 'video/usa/gallery', 'video/usa/lots', DATA)
# Nothing of the collector may be on the server before the install.
ABSENT = (FOLDER, LAUNCHER, DATA) + OUTPUTS[:4]
# lots.json, as the USA list, the home search summary (ua_auction_summary.py: maker, title) and client alerts read it.
LOT_KEYS = ('id', 'title', 'maker', 'model', 'year', 'mileage_km', 'damage', 'runs', 'fuel', 'engine', 'drive',
            'transmission', 'location', 'auction_start', 'auction', 'start_usd', 'value_usd', 'photos')
DEPENDENCY_SHA256 = {}


def build(here=HERE, sha=None):
    """{server path: bytes}; refuses unless every file is byte for byte the one last installed."""
    files = {'%s/%s.py' % (FOLDER, name): (here / ('uauc_%s.py' % name)).read_bytes() for name in USA_MODULES}
    files[LAUNCHER] = LAUNCHER_SOURCE
    if sha is not None and {name: sha(value) for name, value in files.items()} != RESTORED_SHA256:
        raise ValueError('USA_RESTORE_CANDIDATE_UNEXPECTED')
    return files


def is_page(name):
    return False  # no page is part of this release

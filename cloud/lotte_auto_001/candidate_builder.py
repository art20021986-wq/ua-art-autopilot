"""Build the AUCTION-AUTO-001 package (owner «да» 2026-11-29, event 586dd6d6, session 40 chat, to the mockup: the bot
checks a new auction login itself and the auction's cars go to the Korea page by themselves).

1. New: lotte_auction/ (listing, site, accounts, check, job — zipped flat as lauc_<module>.py) and its hourly launcher
   lotte_job.py: the Lotte exhibited-car list -> video/lotte/lots.json, video/lotte/gallery/, video/lotte/lots/.
2. Replaced: ua_auction_login.py (GLOVIS-LOTTE-001 form): after the password «Принято, проверяю вход…», the check in the
   background, its result to the owner and the managing admin; the button shows each login's state.
3. Exact edits of video/korea.html: the lot list also reads video/lotte/lots.json; a Lotte lot's gallery is read from
   video/lotte/gallery/. The page shows no auction name (owner).
Every edit of a live file must match exactly once; the file without the edits is the file as it was.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
KOREA, LOGIN_FORM = 'video/korea.html', 'ua_auction_login.py'
MODULES = ('listing', 'site', 'accounts', 'check', 'job')
LAUNCHER = 'lotte_job.py'
LAUNCHER_SOURCE = (b'"""Hourly PythonAnywhere task: the Lotte auction cars on the Korea page (lotte_auction.job)."""\n'
                   b'import sys\n\nfrom lotte_auction import job\n\nsys.exit(job.main())\n')
NEW = {'lotte_auction/%s.py' % name: 'lauc_%s.py' % name for name in MODULES}
NEW_BYTES = {'lotte_auction/__init__.py': b'', LAUNCHER: LAUNCHER_SOURCE}
REPLACED = {LOGIN_FORM: 'ua_auction_login.py'}
KOREA_JSON = 'fetch("/video/korea/lots.json",{cache:"no-cache"}).then(function(r){return r.ok?r.json():{lots:[]};})'
LOTTE_JSON = ('fetch("/video/lotte/lots.json",{cache:"no-cache"}).then(function(r){return r.ok?r.json():{lots:[]};})'
              '.catch(function(){return {lots:[]};})')
LOAD = (KOREA_JSON + '.then(function(d){lots=d.lots||[];',
        'Promise.all([' + KOREA_JSON + ',' + LOTTE_JSON + ']).then(function(a){var d=a[0];'
        'd.lots=(d.lots||[]).concat(a[1].lots||[]);return d;}).then(function(d){lots=d.lots||[];')
GALLERY = ("if (id) fetch('/video/korea/gallery/' + encodeURIComponent(id) + '.json')",
           "if (id) fetch((/^7\\d{15}$/.test(id) ? '/video/lotte/gallery/' : '/video/korea/gallery/') + "
           "encodeURIComponent(id) + '.json')")
EDITS = {KOREA: (LOAD, GALLERY)}
DEPENDENCY_SHA256 = {}
# The form as AUCTION-LOGIN-INSTALL-20261129 installed it (cloud/glovis_lotte_001/deployment_plan.json).
INSTALLED_FORM = '3826b4135bcb34e7d576e6ad1ea4549ef40488ef4b577304f1dd100493df3603'


def targets(root):
    """Existing files the candidate edits or replaces (the new files are added beside them)."""
    return tuple(EDITS) + tuple(REPLACED)


def apply(text, pairs, name):
    for old, new in pairs:
        if new in text:
            raise ValueError('AUCTION_AUTO_ALREADY_APPLIED:' + name)
        if text.count(old) != 1:
            raise ValueError('AUCTION_AUTO_ANCHOR:' + name + ':' + old[:40])
        text = text.replace(old, new)
    return text


def undo(text, pairs):
    """The file with the edits taken out (the exact file before the install)."""
    for old, new in reversed(pairs):
        text = text.replace(new, old, 1)
    return text


def build(source, dependencies):
    """{name: new bytes}."""
    if hashlib.sha256(source[LOGIN_FORM]).hexdigest() != INSTALLED_FORM:
        raise ValueError('AUCTION_AUTO_FORM_UNEXPECTED')
    result = {name: (HERE/local).read_bytes() for name, local in {**NEW, **REPLACED}.items()}
    result.update(NEW_BYTES)
    for name, pairs in EDITS.items():
        result[name] = apply(source[name].decode('utf-8'), pairs, name).encode('utf-8')
    return result


def is_page(name):
    return name.endswith('.html')

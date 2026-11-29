"""Hourly server job: the Lotte auction cars on the Korea page (AUCTION-AUTO-001, owner «да» 29.11 586dd6d6).

Runs at RUN_HOURS Korea time (and at any hour while the site has no Lotte list yet). Uses only a login that already
worked on Lotte with its password (accounts.working; the bot's check made that one attempt); a refusal or a second step
on the way is recorded and the job stops until the owner gives a new password. Reads every page of the exhibited-car
list (100 cars a page, a pause between requests), copies each car's photo to the site (video/lotte/lots/, so no other
domain shows on the page) and writes video/lotte/lots.json and video/lotte/gallery/<id>.json — the Korea page reads
them next to its own list. The auction's name is not shown (owner). Nothing else is written; no bid, no button.
"""
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import json
from pathlib import Path
import sys
import time
import urllib.request

from korea_auction import job as korea_job
from korea_auction import nbu
from korea_auction import names

from . import accounts, listing, site

KST = timezone(timedelta(hours=9))
ROOT = Path('/home/Carix')
OUT = ROOT / 'video/lotte'
LOCK = ROOT / '.lotte_auction_job.lock'
STATUS = ROOT / 'lotte_status.json'  # the last run, for the bot's «🔑 Доступ к аукционам» screen
RUN_HOURS = (8, 11, 14, 17, 20, 23)
MAX_PAGES = 15
PHOTO_URL = '/video/lotte/lots/'
PHOTO_SECONDS = 25 * 60
MAX_PHOTO = 4 * 1024 * 1024


def due(now, published):
    return now.hour in RUN_HOURS or not published


def photo_name(lot_id, url):
    return '%s-%s.jpg' % (lot_id, hashlib.sha256(url.encode('utf-8')).hexdigest()[:12])


def fetch_photo(url):
    request = urllib.request.Request(url, headers={'User-Agent': site.UA})
    with urllib.request.urlopen(request, timeout=30) as response:
        if not response.headers.get('Content-Type', '').startswith('image/'):
            raise ValueError('NOT_AN_IMAGE')
        data = response.read(MAX_PHOTO + 1)
    if len(data) > MAX_PHOTO:
        raise ValueError('PHOTO_TOO_LARGE')
    return data


def copy_photos(lots, folder, fetch=fetch_photo, deadline=None, clock=time.monotonic):
    """Each lot's photo copied once (kept while the lot is listed; copies of lots no longer listed removed).
    -> {lot id: copy name} of the lots that have their copy"""
    folder.mkdir(parents=True, exist_ok=True)
    wanted = {lot['id']: photo_name(lot['id'], lot['photo_url']) for lot in lots if lot.get('photo_url')}
    done = {}
    for lot in lots:
        name = wanted.get(lot['id'])
        if not name:
            continue
        path = folder / name
        if not path.exists():
            if deadline is not None and clock() > deadline:
                continue
            try:
                korea_job.write(path, fetch(lot['photo_url']))
            except (OSError, ValueError):
                continue
        done[lot['id']] = name
    for old in folder.glob('*.jpg'):
        if old.name not in wanted.values():
            old.unlink()
    return done


def view(lot, rates, photo):
    shown = {k: v for k, v in lot.items() if k != 'photo_url'}
    shown['maker'] = names.make(lot['maker']) if lot['maker'] else ''
    shown['gear_tr'] = names.gear(lot['transmission'])
    shown['start_usd'] = nbu.krw_to_usd(lot['start_krw'], rates) if lot['start_krw'] else 0
    shown['photos'] = [PHOTO_URL + photo]
    return shown


def publish(lots, rates, copies, now, folder=OUT):
    shown = [view(lot, rates, copies[lot['id']]) for lot in lots if copies.get(lot['id'])]
    shown.sort(key=lambda v: (v['auction_start'], v['lot_no'].zfill(6)))
    value = {'generated_at': now.isoformat(timespec='minutes'),
             'nbu': {'date': rates['date'], 'usd_uah': rates['USD'], 'krw_uah': rates['KRW']}, 'lots': shown}
    korea_job.write(folder / 'lots.json', json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode('utf-8'))
    gallery = folder / 'gallery'
    gallery.mkdir(parents=True, exist_ok=True)
    keep = set()
    for item in shown:
        path = gallery / ('%s.json' % item['id'])
        keep.add(path.name)
        data = json.dumps({'photos': item['photos']}, separators=(',', ':')).encode('utf-8')
        if not path.exists() or path.read_bytes() != data:
            korea_job.write(path, data)
    for old in gallery.glob('*.json'):
        if old.name not in keep:
            old.unlink()
    return len(shown)


def collect(account, browser=None):
    """Every car of the list. Raises site.LoginError."""
    browser = browser or site.Browser()
    site.login(browser, account['login'], account['password'])
    values, html = site.first_page(browser)
    start = site.auction_start(html, values)
    total = listing.total(html)
    lots, seen = [], set()
    for number in range(1, MAX_PAGES + 1):
        batch = [lot for lot in listing.parse(site.page(browser, values, number), start) if lot['id'] not in seen]
        if not batch:
            break
        seen.update(lot['id'] for lot in batch)
        lots += batch
        if len(lots) >= total:
            break
    return lots, total, browser.requests


def status(value, path=None):
    korea_job.write(path or STATUS, json.dumps(value, ensure_ascii=False).encode('utf-8'), mode=0o600)


def main(now=None):
    now = now or datetime.now(KST)
    if not due(now, (OUT / 'lots.json').exists()):
        return 0
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    with open(LOCK, 'a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        found = accounts.working()
        if not found:
            status({'at': now.isoformat(timespec='minutes'), 'status': 'no_login'})
            return 0
        account = found[0]
        started = time.monotonic()
        try:
            lots, total, requests = collect(account)
        except site.LoginError as error:
            accounts.record(account, error.args[0])
            status({'at': now.isoformat(timespec='minutes'), 'status': error.args[0]})
            return 0
        copies = copy_photos(lots, OUT / 'lots', deadline=started + PHOTO_SECONDS)
        shown = publish(lots, nbu.fetch_rates(), copies, now)
        value = {'at': now.isoformat(timespec='minutes'), 'status': 'ok', 'listed': total, 'read': len(lots),
                 'shown': shown, 'requests': requests}
        status(value)
    print(json.dumps(value))
    return 0


if __name__ == '__main__':
    sys.exit(main())

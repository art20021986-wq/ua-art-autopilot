"""Read-only horizon probe for Lotte (owner 2026-12-01: show auction cars up to a week ahead, not only the nearest).

The installed lotte_auction collector reads one auction — the list form's default date (the current week). This run, under
the collector's own lock and with the login that already works, asks the same list page for the current auction date and for
each of the next HORIZON days, and reports the exhibited-car count and the auction-day label it gets back. From that we learn
which upcoming auction dates already have cars and how far ahead Lotte posts its lots. Read only: no bid, nothing written but
this run's receipt, no login or password in the report.
"""
import argparse
import datetime
import fcntl
import json
import os
from pathlib import Path
import re
import resource
import sys

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')
HORIZON = 7


def clean(value, secrets=()):
    text = str(value)
    for secret in secrets:
        if secret:
            text = text.replace(secret, '[SECRET]')
    return re.sub(r'\s+', ' ', text).strip()[:80]


def count(listing, html):
    try:
        value = listing.total(html)
    except Exception:
        return None
    try:
        return int(str(value).replace(',', ''))
    except (TypeError, ValueError):
        return None


def label(html, secrets):
    plain = re.sub(r'<[^>]+>', ' ', html)
    found = (re.search(r'경매일.{0,40}?일정', plain)
             or re.search(r'경매일[^0-9]{0,6}\d{1,2}\D{0,4}\d{1,2}일', plain))
    return clean(found.group(0), secrets) if found else ''


def days_ahead(today, date):
    try:
        return (datetime.datetime.strptime(date, '%Y%m%d').date() - today).days
    except ValueError:
        return None


def report(home=HOME, modules=None, today=None):
    if modules is None:
        sys.path.insert(0, str(home))
        from lotte_auction import accounts, job, listing, site
    else:
        accounts, job, listing, site = modules
    working = accounts.working()
    if not working:
        return {'status': 'NO_WORKING_LOGIN'}
    account = working[0]
    secrets = (account['login'], account['password'])
    today = today or datetime.date.today()
    with open(job.LOCK, 'a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return {'status': 'COLLECTOR_BUSY'}
        browser = site.Browser()
        site.login(browser, account['login'], account['password'])
        values, html = site.first_page(browser)
        current_day = dict(values).get('searchAuctDt', '')
        rows, seen = [], set()
        for offset in range(HORIZON + 1):
            date = (today + datetime.timedelta(days=offset)).strftime('%Y%m%d')
            if date in seen:
                continue
            seen.add(date)
            try:
                page = html if date == current_day else site.page(
                    browser, [(k, date if k == 'searchAuctDt' else v) for k, v in values], 1)
                rows.append({'date': date, 'cars': count(listing, page), 'label': label(page, secrets)})
            except Exception as error:
                rows.append({'date': date, 'error': type(error).__name__ + ':' + clean(str(error), secrets)})
        schedule_links = sorted(set(re.findall(r'/[\w/]*(?:[Ss]chedule|경매일정|AuctDt|Calendar)[\w/]*\.do', html)))[:10]
    with_cars = [r for r in rows if r.get('cars')]
    return {'status': 'PASS', 'today': today.strftime('%Y%m%d'),
            'current': {'date': current_day, 'cars': count(listing, html), 'label': label(html, secrets)},
            'horizon': rows, 'dates_with_cars': len(with_cars),
            'furthest_days': max((days_ahead(today, r['date']) or 0 for r in with_cars), default=0),
            'schedule_links': schedule_links}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.run):
        raise SystemExit('RUN_ID')
    resource.setrlimit(resource.RLIMIT_CPU, (150, 160))
    work = HERE / 'runs' / args.run
    work.mkdir(parents=True, exist_ok=True, mode=0o700)
    receipt = work / 'receipt-probe.json'
    if receipt.exists():
        return 0
    try:
        value = report()
    except Exception as error:
        value = {'status': 'FAIL', 'error': type(error).__name__ + ':' + str(error)[:160]}
    data = json.dumps(value, ensure_ascii=False, sort_keys=True)
    try:
        sys.path.insert(0, str(HOME))
        from lotte_auction import accounts
        if any(s and s in data for a in accounts.logins() for s in (a.get('login'), a.get('password'))):
            value = {'status': 'FAIL', 'error': 'SECRET_IN_REPORT'}
    except Exception as error:
        value = {'status': 'FAIL', 'error': 'SECRET_CHECK:' + type(error).__name__}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

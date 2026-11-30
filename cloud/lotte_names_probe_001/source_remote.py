"""Read-only probe on the server (AUCTION-AUTO-FIX follow-up): which Lotte cars the installed collector cannot name.

After AUCTION-AUTO-FIX 13 of 710 cars have an empty name. This run uses the installed lotte_auction exactly as its
hourly task does (the login that already works, one login, the same list pages) under the collector's own lock, and
reports for each car whose name stays empty the list fields as Lotte writes them (name, model line, year line), plus
every maker bracket the collector does not know. Car names only: no login or password, no bid, nothing written except
this run's receipt.
"""
import argparse
import collections
import fcntl
import json
import os
from pathlib import Path
import re
import resource
import sys

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')
LIMIT = 60


def clean(value, secrets=()):
    for secret in secrets:
        if secret:
            value = value.replace(secret, '[SECRET]')
    return value[:200]


def report(home=HOME, modules=None):
    if modules is None:
        sys.path.insert(0, str(home))
        from lotte_auction import accounts, job, listing, site
    else:
        accounts, job, listing, site = modules
    found = accounts.working()
    if not found:
        return {'status': 'NO_WORKING_LOGIN'}
    account = found[0]
    secrets = (account['login'], account['password'])
    with open(job.LOCK, 'a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return {'status': 'COLLECTOR_BUSY'}
        browser = site.Browser()
        site.login(browser, account['login'], account['password'])
        values, html = site.first_page(browser)
        start = site.auction_start(html, values)
        total = listing.total(html)
        cars, blank, brackets, seen = 0, [], collections.Counter(), set()
        for number in range(1, job.MAX_PAGES + 1):
            blocks = listing.CAR.findall(site.page(browser, values, number))
            new = 0
            for block in blocks:
                lots = listing.parse('<li class="exhibition-car">' + block + '</li>', start)
                if not lots or lots[0]['id'] in seen:
                    continue
                lot, new = lots[0], new + 1
                seen.add(lot['id'])
                name = listing.field(block, 'name')
                bracket = re.match(r'\s*\[([^\]]+)\]', name)
                if bracket and bracket.group(1).strip() not in listing.MAKERS:
                    brackets[clean(bracket.group(1).strip(), secrets)] += 1
                if not lot['title'] and len(blank) < LIMIT:
                    blank.append({'id': lot['id'], 'name': clean(name, secrets),
                                  'sub': clean(listing.field(block, 'sub'), secrets),
                                  'meta': clean(listing.field(block, 'meta'), secrets),
                                  'fields': sorted(set(re.findall(r'exhibition-car__([a-z_-]+)', block)))})
            cars += new
            if not new or cars >= total:
                break
    return {'status': 'PASS', 'total': total, 'cars': cars, 'requests': browser.requests, 'blank_count': len(blank),
            'blank': blank, 'unknown_brackets': dict(brackets.most_common())}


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

"""Read-only keyword search volumes (KW-METRICS, AUCTION-SEO-001 for session 44; later KOREA-KW-MILLION).

With the keys file on the server (never copied, never in the report): a fresh access token, then only reading calls:
- googleAds:search — the account currency (bids are reported in UAH; another currency stops the run);
- KeywordPlanIdeaService.GenerateKeywordHistoricalMetrics (customers/{id}:generateKeywordHistoricalMetrics) for
  Ukraine (geoTargetConstants/2804), Google Search, the last 12 full months — one request per language
  (languageConstants/1036 Ukrainian, 1031 Russian: the request takes a single language) and per chunk of at most
  10,000 keywords. Quota: each request is one Keyword Planning request (rate-limited per account; a RESOURCE_EXHAUSTED
  answer is retried after 10 s and 30 s), chunks run one after another with a 1 s pause.
A planning call only returns numbers: no plan is saved, nothing is created, changed or spent — no mutate call
exists in this file. A Google error (e.g. Basic access not yet granted) is recorded per chunk with Google's code.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import resource
import time
import urllib.error
import urllib.request

import keywords as kw
import source_check as check

HERE = Path(__file__).resolve().parent
UKRAINE = check.UKRAINE
LANGUAGES = check.LANGUAGES
NETWORK = 'GOOGLE_SEARCH'
CURRENCY_QUERY = 'SELECT customer.currency_code FROM customer'
RETRY_WAITS = (10, 30)  # seconds, after HTTP 429 RESOURCE_EXHAUSTED
PAUSE = 1  # seconds between planning requests
MONTHS = ('JANUARY', 'FEBRUARY', 'MARCH', 'APRIL', 'MAY', 'JUNE', 'JULY', 'AUGUST', 'SEPTEMBER', 'OCTOBER', 'NOVEMBER',
          'DECEMBER')
NOTES = ['avg_monthly_searches: Google Keyword Planner, Ukraine, Google Search, average of the 12 months in "period"',
         'Google merges close variants (spelling, word order, plural) into one result: "close_variants" are the asked '
         'queries it merged; "not_returned" are queries Google gave no result for',
         'bids: top-of-page bid range (low = 20th, high = 80th percentile) in UAH; competition_index 0-100',
         'one request per language (languageConstants/1036 uk, 1031 ru) and per chunk of at most 10,000 keywords']


def period(today):
    """The last 12 full months (Google's yearMonthRange) for the given day."""
    end = today.replace(day=1) - datetime.timedelta(days=1)
    start_month = end.year * 12 + end.month - 1 - 11
    return {'start': {'year': start_month // 12, 'month': MONTHS[start_month % 12]},
            'end': {'year': end.year, 'month': MONTHS[end.month - 1]}}


def post(url, body, headers, opener=urllib.request.urlopen):
    """(status, parsed JSON) like check.call, with room for 10,000 keywords' answer (64 MB)."""
    request = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method='POST')
    try:
        with opener(request, timeout=120) as response:
            return response.status, json.loads(response.read(64 * 1024 * 1024) or b'{}')
    except urllib.error.HTTPError as error:
        try:
            return error.code, json.loads(error.read(65536) or b'{}')
        except ValueError:
            return error.code, {}


def historical(customer, headers, lang, words, months, opener=urllib.request.urlopen, sleep=time.sleep):
    body = {'language': LANGUAGES[lang], 'geoTargetConstants': [UKRAINE], 'keywordPlanNetwork': NETWORK,
            'historicalMetricsOptions': {'yearMonthRange': months, 'includeAverageCpc': True}, 'keywords': words}
    url = check.API + 'customers/%s:generateKeywordHistoricalMetrics' % customer
    for wait in RETRY_WAITS + (None,):
        status, answer = post(url, body, headers, opener)
        if status != 429 or wait is None:
            return status, answer
        sleep(wait)


def uah(micros):
    return round(int(micros) / 1e6, 2) if micros else None


def row(item, lang, asked, brands):
    """One result: the asked query it answers (exact text or a close variant), metrics and monthly volumes."""
    text = item.get('text') or ''
    variants = [v for v in item.get('closeVariants') or [] if isinstance(v, str)]
    query = asked.get(text.casefold()) or next((asked[v.casefold()] for v in variants if v.casefold() in asked), text)
    m = item.get('keywordMetrics') or {}
    monthly = [{'month': '%s-%02d' % (v.get('year'), MONTHS.index(v['month']) + 1 if v.get('month') in MONTHS else 0),
                'searches': int(v.get('monthlySearches') or 0)} for v in m.get('monthlySearchVolumes') or []]
    return {'query': query, 'text': text, 'lang': lang, 'group': 'brand' if query in brands else 'core',
            'avg_monthly_searches': int(m.get('avgMonthlySearches') or 0), 'competition': m.get('competition'),
            'competition_index': int(m['competitionIndex']) if m.get('competitionIndex') is not None else None,
            'low_top_of_page_bid_uah': uah(m.get('lowTopOfPageBidMicros')),
            'high_top_of_page_bid_uah': uah(m.get('highTopOfPageBidMicros')),
            'average_cpc_uah': uah(m.get('averageCpcMicros')),
            'monthly_searches': sorted(monthly, key=lambda x: x['month']), 'close_variants': variants}


def run(keys, words, opener=urllib.request.urlopen, today=None, sleep=time.sleep):
    words = kw.check(words)
    token, _ = check.access_token(keys, opener)
    headers = {'Authorization': 'Bearer ' + token, 'developer-token': keys['developer_token'],
               'login-customer-id': keys['login_customer_id'], 'Content-Type': 'application/json'}
    customer = keys['customer_id']
    status, answer = post(check.API + 'customers/%s/googleAds:search' % customer, {'query': CURRENCY_QUERY},
                          headers, opener)
    if status != 200:
        raise check.CheckError('READ_%s:%s' % (status, json.dumps(check.errors(answer), ensure_ascii=False)[:200]))
    currency = ((answer.get('results') or [{}])[0].get('customer') or {}).get('currencyCode')
    if currency != 'UAH':
        raise check.CheckError('CURRENCY_%s' % currency)
    months = period(today or datetime.date.today())
    rows, missing, errors, requests = [], {}, [], 0
    for lang in kw.LANGS:
        asked = {w.casefold(): w for w in words[lang]}
        answered = set()
        for number, chunk in enumerate(kw.chunks(words[lang])):
            if requests:
                sleep(PAUSE)
            requests += 1
            status, answer = historical(customer, headers, lang, chunk, months, opener, sleep)
            if status != 200:
                errors.append({'lang': lang, 'chunk': number, 'keywords': len(chunk), 'http': status,
                               **check.errors(answer)})
                answered |= {w.casefold() for w in chunk}  # not "not returned": the request failed
                continue
            for item in answer.get('results') or []:
                found = row(item, lang, asked, words['brands'])
                rows.append(found)
                answered |= {found['query'].casefold(), found['text'].casefold()}
                answered |= {v.casefold() for v in found['close_variants']}
        missing[lang] = [w for w in words[lang] if w.casefold() not in answered]
    state = 'PASS' if not errors else ('FAIL' if len(errors) == requests else 'PARTIAL')
    return {'status': state, 'geo': UKRAINE, 'network': NETWORK, 'languages': LANGUAGES, 'currency': currency,
            'period': {k: '%d-%02d' % (v['year'], MONTHS.index(v['month']) + 1) for k, v in months.items()},
            'requests': requests, 'asked': {lang: len(words[lang]) for lang in kw.LANGS}, 'brands': words['brands'],
            'keywords': rows, 'not_returned': missing, 'errors': errors, 'notes': NOTES}


def report(words, path=check.KEYS_PATH, opener=urllib.request.urlopen, today=None, sleep=time.sleep):
    keys = json.loads(Path(path).read_text(encoding='utf-8'))
    if not all(keys.get(n) for n in check.KEY_NAMES + ('login_customer_id', 'customer_id')):
        return json.dumps({'status': 'KEYS_INCOMPLETE'})
    try:
        value = run(keys, words, opener, today, sleep)
    except (check.CheckError, kw.KeywordError) as error:
        value = {'status': 'FAIL', 'error': str(error)}
    return check.clean(value, keys)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.run):
        raise SystemExit('RUN_ID')
    resource.setrlimit(resource.RLIMIT_CPU, (120, 130))
    work = HERE / 'runs' / args.run
    work.mkdir(parents=True, exist_ok=True, mode=0o700)
    receipt = work / 'receipt-probe.json'
    if receipt.exists():
        return 0
    try:
        value = json.loads(report(json.loads((HERE / 'keywords.json').read_text(encoding='utf-8'))))
    except Exception as error:
        value = {'status': 'FAIL', 'error': type(error).__name__ + ':' + str(error)[:80]}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=0)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

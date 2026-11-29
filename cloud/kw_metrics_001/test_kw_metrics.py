#!/usr/bin/env python3
"""KW-METRICS: plan parsing, only token/search/generateKeywordHistoricalMetrics calls, one request per language and chunk."""
import datetime
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
import urllib.error
import zipfile
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import controller as c  # noqa: E402
import keywords as kw  # noqa: E402
import make_request  # noqa: E402
import source_check as check  # noqa: E402
import source_remote as remote  # noqa: E402
import transport  # noqa: E402

KEYS = {'developer_token': 'DEVTOKEN' + 'x' * 14, 'client_id': '1' * 12 + '-abc.apps.' + 'googleusercontent.com',
        'client_secret': 'GOC' + 'SPX-' + 'q' * 28, 'refresh_token': '1//' + 'r' * 40,
        'login_customer_id': '9054959760', 'customer_id': '4680747874'}
ACCESS = 'ya' + '29.' + 'a' * 40
TODAY = datetime.date(2026, 11, 29)
PLAN = (HERE.parents[1] / make_request.PLAN).read_text(encoding='utf-8')
HISTORICAL = check.API + 'customers/4680747874:generateKeywordHistoricalMetrics'
SEARCH = check.API + 'customers/4680747874/googleAds:search'


def words(uk=('аукціон авто корея', 'авто з аукціону кореї'), ru=('аукцион авто корея',), brands=('Encar',)):
    return {'uk': list(uk) + list(brands), 'ru': list(ru) + list(brands), 'brands': list(brands)}


class Response(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def http_error(url, code, status, value):
    body = {'error': {'status': status, 'message': 'x', 'details': [{'errors': [{'errorCode': value, 'message': 'y'}]}]}}
    return urllib.error.HTTPError(url, code, 'x', {}, io.BytesIO(json.dumps(body).encode()))


def result(text, searches=1000, variants=()):
    return {'text': text, 'closeVariants': list(variants), 'keywordMetrics': {
        'avgMonthlySearches': str(searches), 'competition': 'MEDIUM', 'competitionIndex': '42',
        'lowTopOfPageBidMicros': '3500000', 'highTopOfPageBidMicros': '12340000', 'averageCpcMicros': '8000000',
        'monthlySearchVolumes': [{'month': 'OCTOBER', 'year': '2026', 'monthlySearches': '1300'},
                                 {'month': 'NOVEMBER', 'year': '2025', 'monthlySearches': '700'}]}}


class Google:
    """Stands in for Google: records every call; merges 'авто з аукціону кореї' into the first query as a close variant."""

    def __init__(self, currency='UAH', fail=None, busy=0):
        self.calls, self.currency, self.fail, self.busy = [], currency, fail, busy

    def __call__(self, request, timeout=None):
        url = request.full_url
        self.calls.append((request.get_method(), url, dict(request.header_items()), request.data))
        if url == check.TOKEN_ENDPOINT:
            return Response(json.dumps({'access_token': ACCESS, 'scope': 'adwords'}).encode())
        body = json.loads(request.data)
        if url == SEARCH:
            return Response(json.dumps({'results': [{'customer': {'currencyCode': self.currency}}]}).encode())
        if url != HISTORICAL:
            raise AssertionError(url)
        if self.busy:
            self.busy -= 1
            raise http_error(url, 429, 'RESOURCE_EXHAUSTED', {'quotaError': 'RESOURCE_EXHAUSTED'})
        if self.fail:
            raise http_error(url, 403, 'PERMISSION_DENIED', {'authorizationError': self.fail})
        asked = body['keywords']
        out = []
        for text in asked:
            if text == 'авто з аукціону кореї':
                continue
            if text == 'аукціон авто корея' and 'авто з аукціону кореї' in asked:
                out.append(result(text, variants=['авто з аукціону кореї']))
            elif text != 'Encar' or body['language'].endswith('1036'):
                out.append(result(text.lower(), 50 if text == 'Encar' else 1000))
        return Response(json.dumps({'results': out}).encode())


class KeywordTests(unittest.TestCase):
    def test_plan_section(self):
        value = kw.build(PLAN)
        brands = ['K Car', 'Lotte', 'Glovis', 'Encar']
        self.assertEqual(value['brands'], brands)
        self.assertEqual((len(value['uk']) - 4, len(value['ru']) - 4), (16, 15))
        self.assertEqual(value['uk'][0], 'аукціон авто корея')
        self.assertEqual(value['uk'][15], 'автоаукціони онлайн')
        self.assertEqual(value['ru'][14], 'автоаукционы онлайн')
        self.assertEqual(value['uk'][16:], brands)
        self.assertIn('iaai україна', value['uk'])
        self.assertFalse([w for w in value['uk'] + value['ru'] if w.endswith('.') or ';' in w])

    def test_extra_list_file(self):
        extra = '# extra\nuk: авто з кореї під ключ; аукціон авто корея\nru: авто из кореи\nbrand: SK Encar\n'
        value = kw.build(PLAN, extra)
        self.assertEqual(value['uk'].count('аукціон авто корея'), 1)
        self.assertIn('авто з кореї під ключ', value['uk'])
        self.assertIn('авто из кореи', value['ru'])
        self.assertEqual(value['brands'][-1], 'SK Encar')
        self.assertIn('SK Encar', value['ru'])

    def test_invalid_keywords_refused(self):
        for bad in ('x' * 81, ' '.join(['w'] * 11), 'a  b', ''):
            with self.assertRaises(kw.KeywordError):
                kw.check(words(uk=(bad,)))
        with self.assertRaisesRegex(kw.KeywordError, 'KEYWORDS_COUNT'):
            kw.check(words(uk=['k%d' % i for i in range(kw.RUN_LIMIT)]))
        with self.assertRaisesRegex(kw.KeywordError, 'PLAN_SECTION_MISSING'):
            kw.build('# no section\n')

    def test_chunks(self):
        self.assertEqual(kw.CHUNK, 10000)
        self.assertEqual([len(c) for c in kw.chunks(list(range(25001)))], [10000, 10000, 5001])


class RemoteTests(unittest.TestCase):
    def report(self, google, value=None):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'keys.json'
            path.write_text(json.dumps(KEYS))
            text = remote.report(value or words(), path, google, TODAY, sleep=lambda s: None)
        return text, json.loads(text)

    def test_volumes(self):
        text, value = self.report(Google())
        self.assertEqual(value['status'], 'PASS')
        self.assertEqual((value['period'], value['geo'], value['currency']),
                         ({'start': '2025-11', 'end': '2026-10'}, 'geoTargetConstants/2804', 'UAH'))
        first = value['keywords'][0]
        self.assertEqual(first, {
            'query': 'аукціон авто корея', 'text': 'аукціон авто корея', 'lang': 'uk', 'group': 'core',
            'avg_monthly_searches': 1000, 'competition': 'MEDIUM', 'competition_index': 42,
            'low_top_of_page_bid_uah': 3.5, 'high_top_of_page_bid_uah': 12.34, 'average_cpc_uah': 8.0,
            'monthly_searches': [{'month': '2025-11', 'searches': 700}, {'month': '2026-10', 'searches': 1300}],
            'close_variants': ['авто з аукціону кореї']})
        brand = [r for r in value['keywords'] if r['group'] == 'brand']
        self.assertEqual([(r['query'], r['text'], r['lang']) for r in brand], [('Encar', 'encar', 'uk')])
        self.assertEqual(value['not_returned'], {'uk': [], 'ru': ['Encar']})
        self.assertEqual(value['requests'], 2)
        for secret in list(KEYS.values())[:4] + [ACCESS]:
            self.assertNotIn(secret, text)

    def test_reading_calls_only(self):
        google = Google()
        self.report(google)
        urls = [u for _, u, _, _ in google.calls]
        self.assertEqual(set(urls), {check.TOKEN_ENDPOINT, SEARCH, HISTORICAL})
        self.assertEqual({m for m, _, _, _ in google.calls}, {'POST'})
        bodies = [json.loads(d) for _, u, _, d in google.calls if u == HISTORICAL]
        self.assertEqual([b['language'] for b in bodies], ['languageConstants/1036', 'languageConstants/1031'])
        for body in bodies:
            self.assertEqual((body['geoTargetConstants'], body['keywordPlanNetwork']),
                             (['geoTargetConstants/2804'], 'GOOGLE_SEARCH'))
            self.assertEqual(body['historicalMetricsOptions']['yearMonthRange'],
                             {'start': {'year': 2025, 'month': 'NOVEMBER'}, 'end': {'year': 2026, 'month': 'OCTOBER'}})
        self.assertEqual(json.loads([d for _, u, _, d in google.calls if u == SEARCH][0])['query'],
                         'SELECT customer.currency_code FROM customer')
        self.assertTrue(all(h['Login-customer-id'] == '9054959760' for _, u, h, _ in google.calls if u != check.TOKEN_ENDPOINT))
        for name in ('source_remote.py', 'keywords.py', 'controller.py', 'transport.py', 'bootstrap.py'):
            self.assertNotIn('mutate', (HERE / name).read_text().lower().replace('no mutate call', ''), name)

    def test_chunked_requests(self):
        google = Google()
        pauses = []
        value = words(uk=['k%d' % i for i in range(5)], ru=['r%d' % i for i in range(3)], brands=())
        with patch.object(kw, 'CHUNK', 2), tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'keys.json'
            path.write_text(json.dumps(KEYS))
            result = json.loads(remote.report(value, path, google, TODAY, sleep=pauses.append))
        sizes = [(json.loads(d)['language'][-4:], len(json.loads(d)['keywords'])) for _, u, _, d in google.calls
                 if u == HISTORICAL]
        self.assertEqual(sizes, [('1036', 2), ('1036', 2), ('1036', 1), ('1031', 2), ('1031', 1)])
        self.assertEqual((result['requests'], len(result['keywords']), pauses), (5, 8, [remote.PAUSE] * 4))

    def test_quota_retry(self):
        pauses = []
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'keys.json'
            path.write_text(json.dumps(KEYS))
            value = json.loads(remote.report(words(), path, Google(busy=2), TODAY, sleep=pauses.append))
        self.assertEqual(value['status'], 'PASS')
        self.assertEqual(pauses, [10, 30, remote.PAUSE])

    def test_no_planner_access_recorded(self):
        _, value = self.report(Google(fail='DEVELOPER_TOKEN_NOT_APPROVED'))
        self.assertEqual(value['status'], 'FAIL')
        self.assertEqual([(e['lang'], e['http']) for e in value['errors']], [('uk', 403), ('ru', 403)])
        self.assertIn('DEVELOPER_TOKEN_NOT_APPROVED', json.dumps(value['errors']))
        self.assertEqual(value['not_returned'], {'uk': [], 'ru': []})

    def test_other_currency_stops(self):
        _, value = self.report(Google(currency='USD'))
        self.assertEqual(value, {'status': 'FAIL', 'error': 'CURRENCY_USD'})


class FakeAPI:
    def __init__(self, report):
        self.report = report

    def run(self, mode, run_id, bundle):
        return self.report


class ControllerTests(unittest.TestCase):
    TASK = 'KW-METRICS-20261129'

    def env(self, root, request=None):
        path = root / 'tasks/requests' / (self.TASK + '.json')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(request or {'production_required': False, 'keywords': words()}))
        return {'UAART_TASK_ID': self.TASK, 'UAART_RECEIPT_PATH': 'state/receipts/%s.json' % self.TASK,
                'UAART_REQUEST_PATH': 'tasks/requests/%s.json' % self.TASK,
                'UAART_REQUEST_SHA256': c.sha(path.read_bytes()), 'UAART_RUN_ID': '7'}

    def test_report_saved_with_request_keywords(self):
        sent = []
        with tempfile.TemporaryDirectory() as temp:
            receipt = c.execute(self.env(Path(temp)), root=temp, api=FakeAPI({'status': 'PASS'}),
                                upload=lambda api, value: sent.append(value) or 'b' * 64)
            saved = json.loads((Path(temp) / 'cloud/kw_metrics_001/keywords-20261129.json').read_text())
        self.assertEqual((receipt['probe_status'], receipt['evidence_path']),
                         ('PASS', 'cloud/kw_metrics_001/keywords-20261129.json'))
        self.assertEqual((saved['task_id'], sent), (self.TASK, [words()]))

    def test_refusals(self):
        for request, code in (({'production_required': True, 'keywords': words()}, 'SCOPE'),
                              ({'production_required': False}, 'KEYWORDS_OBJECT')):
            with tempfile.TemporaryDirectory() as temp:
                with self.assertRaisesRegex(c.ProbeError, code):
                    c.execute(self.env(Path(temp), request), root=temp, api=FakeAPI({}), upload=lambda a, w: 'b' * 64)


class TransportTests(unittest.TestCase):
    def test_never_the_bot(self):
        api = transport.API('test-token')
        with patch.object(api, 'file', return_value=None), \
             patch.object(api, 'json', return_value={'id': transport.BOT_ID}):
            with self.assertRaisesRegex(transport.TransportError, 'TRIGGER_IDENTITY'):
                api.run('probe', '1', 'a' * 64)

    def test_bundle_holds_package_and_keywords(self):
        uploads = {}

        class Fake:
            def upload(self, path, payload):
                uploads[path] = payload

        digest = transport.upload_package(Fake(), words())
        archive = zipfile.ZipFile(io.BytesIO(uploads[transport.INBOX + '/kwmetrics-' + digest + '.zip']))
        names = archive.namelist()
        self.assertIn('keywords.json', names)
        self.assertEqual(json.loads(archive.read('keywords.json')), words())
        self.assertEqual(set(names) - {'keywords.json'}, {p.name for p in HERE.glob('*.py')})
        for name in names:
            self.assertRegex(name, re.compile(r'[a-z_]+\.py|keywords\.json'))
        self.assertIn(transport.INBOX + '/kwmetrics_bootstrap.py', uploads)

    def test_own_server_prefix(self):
        text = (HERE / 'transport.py').read_text() + (HERE / 'bootstrap.py').read_text()
        self.assertIn('kwmetrics-', text)
        self.assertNotIn('adsspend', text)


if __name__ == '__main__':
    unittest.main()

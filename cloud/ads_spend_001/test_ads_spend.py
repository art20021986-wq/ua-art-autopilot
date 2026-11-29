#!/usr/bin/env python3
"""ADS-SPEND: only reading calls, correct sums and overdelivery, billing errors never fail the run."""
import datetime
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
import urllib.error
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_check as check  # noqa: E402
import source_remote as remote  # noqa: E402
import transport  # noqa: E402

KEYS = {'developer_token': 'DEVTOKEN' + 'x' * 14, 'client_id': '1' * 12 + '-abc.apps.' + 'googleusercontent.com',
        'client_secret': 'GOC' + 'SPX-' + 'q' * 28, 'refresh_token': '1//' + 'r' * 40,
        'login_customer_id': '9054959760', 'customer_id': '4680747874'}
ACCESS = 'ya' + '29.' + 'a' * 40
TODAY = datetime.date(2026, 11, 29)
SETUP = 'customers/4680747874/billingSetups/8661262148'


def row(date, cid, name, cost, clicks, budget=300):
    return {'segments': {'date': date}, 'campaign': {'id': cid, 'name': name, 'status': 'ENABLED'},
            'campaignBudget': {'amountMicros': str(budget * 1000000)},
            'metrics': {'costMicros': str(cost), 'clicks': str(clicks), 'impressions': str(clicks * 10),
                        'averageCpc': str(cost // clicks) if clicks else None}}


ANSWERS = {
    'FROM customer': [{'customer': {'id': '4680747874', 'descriptiveName': 'UA ART', 'currencyCode': 'UAH',
                                    'timeZone': 'Europe/Kiev'}}],
    'FROM campaign WHERE segments.date DURING LAST_30_DAYS': [
        row('2026-11-25', '1', 'Korea', 150000000, 10), row('2026-11-27', '1', 'Korea', 450000000, 30),
        row('2026-11-28', '1', 'Korea', 280000000, 20), row('2026-11-28', '2', 'USA', 120500000, 5, budget=100)],
    'FROM campaign WHERE segments.date DURING TODAY': [row('2026-11-29', '1', 'Korea', 99990000, 7)],
    'FROM campaign': [{'campaign': {'id': '1', 'name': 'Korea', 'status': 'ENABLED', 'biddingStrategyType': 'TARGET_SPEND',
                                    'targetSpend': {'cpcBidCeilingMicros': '4550000'}},
                       'campaignBudget': {'amountMicros': '300000000', 'deliveryMethod': 'STANDARD'}},
                      {'campaign': {'id': '2', 'name': 'USA', 'status': 'ENABLED', 'biddingStrategyType': 'TARGET_SPEND',
                                    'targetSpend': {}}, 'campaignBudget': {'amountMicros': '100000000'}}],
    'FROM billing_setup': [{'billingSetup': {'resourceName': SETUP, 'status': 'APPROVED',
                                             'paymentsAccount': 'customers/4680747874/paymentsAccounts/1'}}],
    'FROM account_budget': [{'accountBudget': {'status': 'APPROVED', 'approvedSpendingLimitType': 'INFINITE',
                                               'amountServedMicros': '1100000000'}}],
}


class Response(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def denied(url, code='authorizationError', value='ACTION_NOT_PERMITTED'):
    body = {'error': {'status': 'PERMISSION_DENIED', 'message': 'denied', 'details': [
        {'errors': [{'errorCode': {code: value}, 'message': 'x'}]}]}}
    return urllib.error.HTTPError(url, 403, 'x', {}, io.BytesIO(json.dumps(body).encode()))


class Google:
    """Stands in for Google: answers GAQL by the FROM part, records every call, pages the daily query."""

    def __init__(self, fail=()):
        self.calls, self.fail = [], fail

    def __call__(self, request, timeout=None):
        self.calls.append((request.get_method(), request.full_url, dict(request.header_items()), request.data))
        url = request.full_url
        if url == remote.check.TOKEN_ENDPOINT:
            return Response(json.dumps({'access_token': ACCESS, 'scope': 'adwords'}).encode())
        if '/invoices?' in url:
            if 'invoices' in self.fail:
                raise denied(url, 'invoiceError', 'NOT_INVOICED_CUSTOMER')
            return Response(json.dumps({'invoices': [{'id': '1', 'totalAmountMicros': '1320000000'}]}).encode())
        body = json.loads(request.data)
        query, page = body['query'], body.get('pageToken')
        for part, rows in ANSWERS.items():
            if part in query:
                if any(f in part for f in self.fail):
                    raise denied(url)
                if 'LAST_30_DAYS' in part:  # two pages
                    return Response(json.dumps({'results': rows[2:]} if page else
                                               {'results': rows[:2], 'nextPageToken': 'p2'}).encode())
                return Response(json.dumps({'results': rows}).encode())
        raise AssertionError(query)


class RemoteTests(unittest.TestCase):
    def keys_file(self, temp, keys=KEYS):
        path = Path(temp) / 'keys.json'
        path.write_text(json.dumps(keys))
        path.chmod(0o600)
        return path

    def run_report(self, google):
        with tempfile.TemporaryDirectory() as temp:
            text = remote.report(self.keys_file(temp), google, TODAY)
        return text, json.loads(text)

    def test_spend_report(self):
        google = Google()
        text, value = self.run_report(google)
        self.assertEqual(value['status'], 'PASS')
        self.assertEqual(value['account'], {'id': '4680747874', 'name': 'UA ART', 'currency': 'UAH',
                                            'time_zone': 'Europe/Kiev'})
        self.assertEqual(value['campaigns']['1']['cpc_ceiling_uah'], 4.55)
        self.assertEqual(value['campaigns']['1']['daily_budget_uah'], 300.0)
        self.assertIsNone(value['campaigns']['2']['cpc_ceiling_uah'])
        self.assertEqual(len(value['days']), 5)
        self.assertEqual(value['days'][-1], {'date': '2026-11-29', 'campaign': 'Korea', 'campaign_id': '1',
                                             'status': 'ENABLED', 'cost_uah': 99.99, 'clicks': 7, 'impressions': 70,
                                             'average_cpc_uah': 14.28, 'daily_budget_uah': 300.0, 'budget_ratio': 0.33})
        since = value['totals']['since_2026-11-27']
        self.assertEqual((since['cost_uah'], since['clicks'], since['first_date'], since['last_date']),
                         (950.49, 62, '2026-11-27', '2026-11-29'))
        self.assertEqual(value['totals']['last_30_days_and_today']['cost_uah'], 1100.49)
        self.assertEqual(value['per_day']['2026-11-28'], {'cost_uah': 400.5, 'clicks': 25})
        self.assertEqual(value['overdelivery'], [
            {'date': '2026-11-27', 'campaign': 'Korea', 'cost_uah': 450.0, 'daily_budget_uah': 300.0, 'ratio': 1.5,
             'above_2x': False},
            {'date': '2026-11-28', 'campaign': 'USA', 'cost_uah': 120.5, 'daily_budget_uah': 100.0, 'ratio': 1.21,
             'above_2x': False}])
        billing = value['billing']
        self.assertTrue(billing['billing_setup']['available'] and billing['account_budget']['available'])
        self.assertEqual(billing['invoices'][SETUP]['invoices'][0]['totalAmountMicros'], '1320000000')
        for secret in list(KEYS.values())[:4] + [ACCESS]:
            self.assertNotIn(secret, text)

    def test_reading_calls_only(self):
        google = Google()
        self.run_report(google)
        urls = [url for _, url, _, _ in google.calls]
        self.assertFalse([u for u in urls if 'mutate' in u.lower()])
        self.assertTrue(all(u == check.TOKEN_ENDPOINT or u.startswith(check.API + 'customers/4680747874/') for u in urls))
        self.assertEqual({m for m, u, _, _ in google.calls if '/invoices?' in u}, {'GET'})
        self.assertIn('issueYear=2026&issueMonth=NOVEMBER', [u for u in urls if '/invoices?' in u][0])
        search = [(h, d) for _, u, h, d in google.calls if 'googleAds:search' in u]
        self.assertTrue(all(h['Login-customer-id'] == '9054959760' for h, _ in search))
        self.assertTrue(all(json.loads(d)['query'].startswith('SELECT ') for _, d in search))
        source = Path(remote.__file__).read_text().lower().replace('no mutate call', '')
        self.assertNotIn('mutate', source)

    def test_billing_errors_are_not_available(self):
        _, value = self.run_report(Google(fail=('billing_setup', 'account_budget', 'invoices')))
        self.assertEqual(value['status'], 'PASS')
        self.assertEqual(value['billing']['billing_setup']['available'], False)
        self.assertEqual(value['billing']['billing_setup']['http'], 403)
        self.assertEqual(value['billing']['account_budget']['available'], False)
        self.assertEqual(value['billing']['invoices'], {'available': False, 'reason': 'NO_BILLING_SETUP'})
        _, value = self.run_report(Google(fail=('invoices',)))
        self.assertEqual(value['status'], 'PASS')
        self.assertIn('NOT_INVOICED_CUSTOMER', json.dumps(value['billing']['invoices'][SETUP]))

    def test_main_read_error_fails(self):
        _, value = self.run_report(Google(fail=('DURING TODAY',)))
        self.assertEqual(value['status'], 'FAIL')
        self.assertTrue(value['error'].startswith('READ_403'))

    def test_missing_refresh_token(self):
        with tempfile.TemporaryDirectory() as temp:
            value = json.loads(remote.report(self.keys_file(temp, dict(KEYS, refresh_token='')), Google(), TODAY))
        self.assertEqual(value['status'], 'KEYS_INCOMPLETE')


class FakeAPI:
    def __init__(self, report):
        self.report = report

    def run(self, mode, run_id, bundle):
        return self.report


class ControllerTests(unittest.TestCase):
    TASK = 'ADS-SPEND-20261129'

    def env(self, root):
        request = root / 'tasks/requests' / (self.TASK + '.json')
        request.parent.mkdir(parents=True)
        request.write_text(json.dumps({'production_required': False}))
        return {'UAART_TASK_ID': self.TASK, 'UAART_RECEIPT_PATH': 'state/receipts/%s.json' % self.TASK,
                'UAART_REQUEST_PATH': 'tasks/requests/%s.json' % self.TASK,
                'UAART_REQUEST_SHA256': c.sha(request.read_bytes()), 'UAART_RUN_ID': '7'}

    def test_report_saved(self):
        with tempfile.TemporaryDirectory() as temp:
            receipt = c.execute(self.env(Path(temp)), root=temp, api=FakeAPI({'status': 'PASS'}), upload=lambda a: 'b' * 64)
            saved = json.loads((Path(temp) / 'cloud/ads_spend_001/20261129.json').read_text())
        self.assertEqual((receipt['probe_status'], receipt['evidence_path']), ('PASS', 'cloud/ads_spend_001/20261129.json'))
        self.assertEqual(saved['task_id'], self.TASK)

    def test_production_request_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            env = self.env(Path(temp))
            request = Path(temp) / env['UAART_REQUEST_PATH']
            request.write_text(json.dumps({'production_required': True}))
            env['UAART_REQUEST_SHA256'] = c.sha(request.read_bytes())
            with self.assertRaisesRegex(c.ProbeError, 'SCOPE'):
                c.execute(env, root=temp, api=FakeAPI({}), upload=lambda a: 'b' * 64)


class TransportTests(unittest.TestCase):
    def test_never_the_bot(self):
        api = transport.API('test-token')
        with patch.object(api, 'file', return_value=None), \
             patch.object(api, 'json', return_value={'id': transport.BOT_ID}):
            with self.assertRaisesRegex(transport.TransportError, 'TRIGGER_IDENTITY'):
                api.run('probe', '1', 'a' * 64)

    def test_own_server_prefix(self):
        text = Path(transport.__file__).read_text() + Path(__file__).with_name('bootstrap.py').read_text()
        self.assertIn('adsspend-', text)
        self.assertNotIn('adscheck', text)

    def test_bundle_names_pass_bootstrap_filter(self):
        for path in Path(__file__).resolve().parent.glob('*.py'):
            self.assertRegex(path.name, re.compile(r'[a-z_]+\.py'))


if __name__ == '__main__':
    unittest.main()

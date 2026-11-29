#!/usr/bin/env python3
"""ADS-PARTNERS: search partners on where off, one mutate, nothing else sent, verified after, re-run sends nothing."""
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402
import transport  # noqa: E402

KEYS = {'developer_token': 'DEVTOKEN' + 'x' * 14, 'client_id': '1' * 12 + '-abc.apps.' + 'googleusercontent.com',
        'client_secret': 'GOC' + 'SPX-' + 'q' * 28, 'refresh_token': '1//' + 'r' * 40,
        'login_customer_id': '9054959760', 'customer_id': '4680747874'}
KOREA, USA, JAPAN = remote.KOREA[0], remote.USA, remote.JAPAN


class Response(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def campaign(n, name, partners=False, ceiling='4550000', budget='300000000'):
    return {'campaign': {'resourceName': 'customers/1/campaigns/%d' % n, 'name': name, 'status': 'ENABLED',
                         'advertisingChannelType': 'SEARCH', 'biddingStrategyType': 'TARGET_SPEND',
                         'targetSpend': {'cpcBidCeilingMicros': ceiling},
                         'networkSettings': {'targetGoogleSearch': True, 'targetSearchNetwork': partners,
                                             'targetContentNetwork': False}},
            'campaignBudget': {'amountMicros': budget}}


class Google:
    def __init__(self, japan=False, apply=True, touch_budget=False):
        self.rows = [campaign(9, KOREA), campaign(10, USA, ceiling='2000000', budget='100000000')]
        if japan:
            self.rows.append(campaign(11, JAPAN, partners=True, ceiling='2000000', budget='100000000'))
        self.apply, self.touch_budget, self.calls = apply, touch_budget, []

    def __call__(self, request, timeout=None):
        if request.full_url == remote.check.TOKEN_ENDPOINT:
            return Response(json.dumps({'access_token': 'ya' + '29.' + 'a' * 30}).encode())
        body = json.loads(request.data)
        self.calls.append((request.full_url, body))
        if request.full_url.endswith('googleAds:mutate'):
            for op in body['mutateOperations']:
                assert set(op) == {'campaignOperation'}
                assert op['campaignOperation']['updateMask'] == remote.MASK
                update = op['campaignOperation']['update']
                assert update['networkSettings'] == {'targetSearchNetwork': True}
                row = next(r for r in self.rows if r['campaign']['resourceName'] == update['resourceName'])
                if self.apply:
                    row['campaign']['networkSettings']['targetSearchNetwork'] = True
                if self.touch_budget:
                    row['campaignBudget']['amountMicros'] = '1'
            return Response(json.dumps({'results': [{}] * len(body['mutateOperations'])}).encode())
        assert body['query'] == remote.CAMPAIGNS
        return Response(json.dumps({'results': self.rows}).encode())


class RemoteTests(unittest.TestCase):
    def report(self, google):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'keys.json'
            path.write_text(json.dumps(KEYS))
            return json.loads(remote.report(path, google))

    def mutates(self, google):
        return [b for u, b in google.calls if u.endswith(':mutate')]

    def test_partners_on_once(self):
        google = Google()
        first, second = self.report(google), self.report(google)
        self.assertEqual((first['status'], first['operations'], second['status'], second['operations']),
                         ('PASS', 2, 'PASS', 0))
        self.assertEqual(len(self.mutates(google)), 1)
        self.assertNotIn('partialFailure', self.mutates(google)[0])
        korea = first['campaigns'][KOREA]
        self.assertEqual((korea['before']['search_network'], korea['after']['search_network'], korea['result']),
                         (False, True, 'UPDATED'))
        self.assertEqual((korea['after']['google_search'], korea['after']['content_network'], korea['after']['budget'],
                          korea['after']['ceiling']), (True, False, '300000000', '4550000'))
        self.assertEqual(second['campaigns'][USA]['result'], 'ALREADY_ON')
        self.assertFalse(first['japan_present'])

    def test_japan_included_when_present(self):
        google = Google(japan=True)
        value = self.report(google)
        self.assertEqual((value['status'], value['operations'], value['japan_present']), ('PASS', 2, True))
        self.assertEqual(value['campaigns'][JAPAN]['result'], 'ALREADY_ON')
        sent = [o['campaignOperation']['update']['resourceName'] for o in self.mutates(google)[0]['mutateOperations']]
        self.assertEqual(sorted(sent), ['customers/1/campaigns/10', 'customers/1/campaigns/9'])

    def test_not_applied_is_unexpected(self):
        self.assertEqual(self.report(Google(apply=False))['status'], 'UNEXPECTED')

    def test_other_change_is_unexpected(self):
        value = self.report(Google(touch_budget=True))
        self.assertEqual(value['status'], 'UNEXPECTED')
        self.assertEqual(value['campaigns'][USA]['result'], 'UNEXPECTED')

    def test_missing_required_sends_nothing(self):
        google = Google()
        google.rows = google.rows[:1]
        value = self.report(google)
        self.assertEqual((value['status'], value['error']), ('FAIL', 'CAMPAIGNS_MISSING'))
        self.assertFalse(self.mutates(google))

    def test_display_on_sends_nothing(self):
        google = Google()
        google.rows[1]['campaign']['networkSettings']['targetContentNetwork'] = True
        self.assertEqual(self.report(google)['status'], 'FAIL')
        self.assertFalse(self.mutates(google))

    def test_names_match_campaign_sources(self):
        for folder, attr, expected in (('ads_bulk_001', 'usa', USA), ('ads_japan_001', 'source_remote', JAPAN)):
            text = (HERE.parent / folder / (attr + '.py')).read_text()
            self.assertIn("NAME = '%s'" % expected, text)
        self.assertIn(remote.check.CAMPAIGN, remote.KOREA)


class FakeAPI:
    def run(self, mode, run_id, bundle):
        return {'status': 'PASS'}


class ControllerTests(unittest.TestCase):
    TASK = 'ADS-PARTNERS-20261129'

    def test_report_saved(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            request = root / 'tasks/requests' / (self.TASK + '.json')
            request.parent.mkdir(parents=True)
            request.write_text(json.dumps({'production_required': False}))
            env = {'UAART_TASK_ID': self.TASK, 'UAART_RECEIPT_PATH': 'state/receipts/%s.json' % self.TASK,
                   'UAART_REQUEST_PATH': 'tasks/requests/%s.json' % self.TASK,
                   'UAART_REQUEST_SHA256': c.sha(request.read_bytes()), 'UAART_RUN_ID': '7'}
            receipt = c.execute(env, root=temp, api=FakeAPI(), upload=lambda a: 'b' * 64)
            self.assertTrue((root / 'cloud/ads_partners_001/20261129.json').exists())
        self.assertEqual(receipt['evidence_path'], 'cloud/ads_partners_001/20261129.json')


class TransportTests(unittest.TestCase):
    def test_never_the_bot(self):
        api = transport.API('test-token')
        with patch.object(api, 'file', return_value=None), \
             patch.object(api, 'json', return_value={'id': transport.BOT_ID}):
            with self.assertRaisesRegex(transport.TransportError, 'TRIGGER_IDENTITY'):
                api.run('probe', '1', 'a' * 64)

    def test_own_prefix(self):
        text = Path(transport.__file__).read_text() + (HERE / 'bootstrap.py').read_text()
        self.assertIn('adspartners-', text)
        self.assertNotIn('adsrsa', text)

    def test_bundle_names(self):
        for path in HERE.glob('*.py'):
            self.assertRegex(path.name, re.compile(r'[a-z_]+\.py'))


if __name__ == '__main__':
    unittest.main()

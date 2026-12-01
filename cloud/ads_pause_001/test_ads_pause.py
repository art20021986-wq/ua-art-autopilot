#!/usr/bin/env python3
"""ADS-PAUSE: campaigns paused (or resumed) by status only, one mutate, verified after, re-run sends nothing."""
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
import make_request  # noqa: E402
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


def campaign(n, name, status='ENABLED', ceiling='4550000', budget='300000000'):
    return {'campaign': {'resourceName': 'customers/1/campaigns/%d' % n, 'name': name, 'status': status,
                         'advertisingChannelType': 'SEARCH', 'biddingStrategyType': 'TARGET_SPEND',
                         'targetSpend': {'cpcBidCeilingMicros': ceiling},
                         'networkSettings': {'targetGoogleSearch': True, 'targetSearchNetwork': True,
                                             'targetContentNetwork': False}},
            'campaignBudget': {'amountMicros': budget}}


class Google:
    def __init__(self, status='ENABLED', japan=None, apply=True, touch_budget=False):
        self.rows = [campaign(9, KOREA, status), campaign(10, USA, status, ceiling='2000000', budget='100000000')]
        if japan:
            self.rows.append(campaign(11, JAPAN, japan, ceiling='2000000', budget='100000000'))
        self.apply, self.touch_budget, self.calls = apply, touch_budget, []

    def __call__(self, request, timeout=None):
        if request.full_url == remote.check.TOKEN_ENDPOINT:
            return Response(json.dumps({'access_token': 'ya' + '29.' + 'a' * 30}).encode())
        body = json.loads(request.data)
        self.calls.append((request.full_url, body))
        if request.full_url.endswith('googleAds:mutate'):
            for op in body['mutateOperations']:
                assert set(op) == {'campaignOperation'}
                assert op['campaignOperation']['updateMask'] == 'status'
                update = op['campaignOperation']['update']
                assert set(update) == {'resourceName', 'status'}
                row = next(r for r in self.rows if r['campaign']['resourceName'] == update['resourceName'])
                if self.apply:
                    row['campaign']['status'] = update['status']
                if self.touch_budget:
                    row['campaignBudget']['amountMicros'] = '1'
            return Response(json.dumps({'results': [{}] * len(body['mutateOperations'])}).encode())
        assert body['query'] == remote.CAMPAIGNS
        return Response(json.dumps({'results': self.rows}).encode())


class RemoteTests(unittest.TestCase):
    def report(self, google, action=None):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'keys.json'
            path.write_text(json.dumps(KEYS))
            return json.loads(remote.report(path, google) if action is None else remote.report(path, google, action))

    def mutates(self, google):
        return [b for u, b in google.calls if u.endswith(':mutate')]

    def test_pause_is_default_once(self):
        google = Google()
        first, second = self.report(google), self.report(google)
        self.assertEqual((first['action'], first['status'], first['operations'], second['status'], second['operations']),
                         ('pause', 'PASS', 2, 'PASS', 0))
        self.assertEqual(len(self.mutates(google)), 1)
        self.assertNotIn('partialFailure', self.mutates(google)[0])
        self.assertEqual({o['campaignOperation']['update']['status'] for o in self.mutates(google)[0]['mutateOperations']},
                         {'PAUSED'})
        korea = first['campaigns'][KOREA]
        self.assertEqual((korea['before']['status'], korea['after']['status'], korea['result']),
                         ('ENABLED', 'PAUSED', 'UPDATED'))
        self.assertEqual((korea['after']['budget'], korea['after']['ceiling'], korea['after']['bidding'],
                          korea['after']['search_network']), ('300000000', '4550000', 'TARGET_SPEND', True))
        self.assertEqual(second['campaigns'][USA]['result'], 'ALREADY_PAUSED')
        self.assertFalse(first['japan_present'])

    def test_resume_only_when_asked(self):
        google = Google(status='PAUSED')
        self.assertEqual(self.report(google)['operations'], 0)  # the default never resumes
        first, second = self.report(google, 'resume'), self.report(google, 'resume')
        self.assertEqual((first['action'], first['status'], first['operations'], second['operations']),
                         ('resume', 'PASS', 2, 0))
        self.assertEqual({o['campaignOperation']['update']['status'] for o in self.mutates(google)[0]['mutateOperations']},
                         {'ENABLED'})
        self.assertEqual(second['campaigns'][KOREA]['result'], 'ALREADY_ENABLED')

    def test_japan_included_when_present(self):
        google = Google(japan='PAUSED')
        value = self.report(google)
        self.assertEqual((value['status'], value['operations'], value['japan_present']), ('PASS', 2, True))
        self.assertEqual(value['campaigns'][JAPAN]['result'], 'ALREADY_PAUSED')
        sent = [o['campaignOperation']['update']['resourceName'] for o in self.mutates(google)[0]['mutateOperations']]
        self.assertEqual(sorted(sent), ['customers/1/campaigns/10', 'customers/1/campaigns/9'])
        google = Google(japan='ENABLED')
        self.assertEqual(self.report(google)['operations'], 3)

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

    def test_odd_status_sends_nothing(self):
        google = Google()
        google.rows[1]['campaign']['status'] = 'UNKNOWN'
        self.assertEqual(self.report(google)['error'], 'STATUS_UNKNOWN')
        self.assertFalse(self.mutates(google))

    def test_unknown_action_sends_nothing(self):
        google = Google()
        self.assertEqual(self.report(google, 'remove')['error'], 'ACTION')
        self.assertFalse(google.calls)

    def test_names_match_campaign_sources(self):
        for folder, attr, expected in (('ads_bulk_001', 'usa', USA), ('ads_japan_001', 'source_remote', JAPAN)):
            text = (HERE.parent / folder / (attr + '.py')).read_text()
            self.assertIn("NAME = '%s'" % expected, text)
        self.assertIn(remote.check.CAMPAIGN, remote.KOREA)


class FakeAPI:
    def __init__(self):
        self.actions = []

    def run(self, mode, run_id, bundle, action):
        self.actions.append(action)
        return {'status': 'PASS', 'action': action}


class ControllerTests(unittest.TestCase):
    TASK = 'ADS-PAUSE-20261201'

    def execute(self, raw):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            request = root / 'tasks/requests' / (self.TASK + '.json')
            request.parent.mkdir(parents=True)
            request.write_text(json.dumps(raw))
            env = {'UAART_TASK_ID': self.TASK, 'UAART_RECEIPT_PATH': 'state/receipts/%s.json' % self.TASK,
                   'UAART_REQUEST_PATH': 'tasks/requests/%s.json' % self.TASK,
                   'UAART_REQUEST_SHA256': c.sha(request.read_bytes()), 'UAART_RUN_ID': '7'}
            api = FakeAPI()
            receipt = c.execute(env, root=temp, api=api, upload=lambda a: 'b' * 64)
            self.assertTrue((root / 'cloud/ads_pause_001/20261201.json').exists())
        return receipt, api.actions

    def test_default_is_pause(self):
        receipt, actions = self.execute({'production_required': False})
        self.assertEqual((receipt['evidence_path'], receipt['action'], actions),
                         ('cloud/ads_pause_001/20261201.json', 'pause', ['pause']))

    def test_resume_from_request(self):
        receipt, actions = self.execute({'production_required': False, 'action': 'resume'})
        self.assertEqual((receipt['action'], actions), ('resume', ['resume']))

    def test_unknown_action_refused(self):
        with self.assertRaisesRegex(c.ProbeError, 'ACTION'):
            self.execute({'production_required': False, 'action': 'remove'})

    def test_saved_request_is_pause(self):
        raw = json.loads((HERE.parents[1] / 'tasks/requests' / (self.TASK + '.json')).read_text())
        self.assertEqual((raw['action'], raw['task_id']), ('pause', self.TASK))
        self.assertEqual(make_request.FROM_TO['pause'], remote.ACTIONS['pause'])


class TransportTests(unittest.TestCase):
    def test_never_the_bot(self):
        api = transport.API('test-token')
        with patch.object(api, 'file', return_value=None), \
             patch.object(api, 'json', return_value={'id': transport.BOT_ID}):
            with self.assertRaisesRegex(transport.TransportError, 'TRIGGER_IDENTITY'):
                api.run('probe', '1', 'a' * 64, 'pause')

    def test_action_on_command_line(self):
        api = transport.API('test-token')
        with patch.object(api, 'file', return_value=None), \
             patch.object(api, 'json', return_value={'id': transport.BOT_ID}) as call:
            with self.assertRaises(transport.TransportError):
                api.run('probe', '1', 'a' * 64, 'resume')
        self.assertTrue(call.call_args[0][2]['command'].endswith('--run 1 --action resume'))
        with self.assertRaisesRegex(transport.TransportError, 'RUN_IDENTITY'):
            api.run('probe', '1', 'a' * 64, 'remove')

    def test_own_prefix(self):
        text = Path(transport.__file__).read_text() + (HERE / 'bootstrap.py').read_text()
        self.assertIn('adspause-', text)
        self.assertNotIn('adspartners', text)

    def test_bundle_names(self):
        for path in HERE.glob('*.py'):
            self.assertRegex(path.name, re.compile(r'[a-z_]+\.py'))


if __name__ == '__main__':
    unittest.main()

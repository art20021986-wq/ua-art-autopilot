#!/usr/bin/env python3
"""ADS-JAPAN: the Japan campaign (100 UAH/day, 2 UAH ceiling, Search only) and its 7 133 keywords; nothing twice."""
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
FORBIDDEN = ('Ставк', ' ставк', 'Отримайте пропозицію', 'Получите предложение', 'щодня', 'ежедневно', 'каждый день',
             'НБУ', 'Курс')
QUOTA = {'error': {'code': 429, 'status': 'RESOURCE_EXHAUSTED', 'message': 'Resource has been exhausted',
                   'details': [{'errors': [{'errorCode': {'quotaError': 'RESOURCE_EXHAUSTED'}, 'message': 'Too many'}]}]}}


class Response(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class Google:
    """The account as the REST API answers it: USA and Korea campaigns, mutates applied, temp ids resolved."""
    def __init__(self, quota_after=None, refuse_ad=None):
        self.campaigns = {remote.USA: {'status': 'ENABLED', 'ceiling': '2000000', 'budget': '50000000'},
                          remote.KOREA: {'status': 'ENABLED', 'ceiling': '4550000', 'budget': '300000000'}}
        self.japan = None
        self.groups, self.ads, self.keywords, self.criteria, self.assets = {}, set(), [], [], []
        self.mutates, self.next_id = [], 100
        self.quota_after, self.refuse_ad = quota_after, refuse_ad  # mutate operations accepted before a 429

    def new(self, kind):
        self.next_id += 1
        return 'customers/%s/%s/%d' % (KEYS['customer_id'], kind, self.next_id)

    def search(self, q):
        if 'FROM campaign_asset' in q:
            return [{'asset': {'resourceName': 'customers/1/assets/%d' % n, 'sitelinkAsset': {'linkText': t}}}
                    for n, t in enumerate(['Авто в наявності', 'Підбір авто', 'Аукціони Кореї', 'Аукціони США',
                                           'Авто з Японії', 'Кредит і лізинг'])]
        if 'FROM campaign_criterion' in q:
            return [{'campaignCriterion': {'type': 'LOCATION', 'negative': False,
                                           'location': {'geoTargetConstant': 'geoTargetConstants/21118'}}},
                    {'campaignCriterion': {'type': 'LANGUAGE', 'language': {'languageConstant': 'languageConstants/1036'}}},
                    {'campaignCriterion': {'type': 'LANGUAGE', 'language': {'languageConstant': 'languageConstants/1031'}}},
                    {'campaignCriterion': {'type': 'AD_SCHEDULE', 'adSchedule': {
                        'dayOfWeek': 'MONDAY', 'startHour': 9, 'startMinute': 'ZERO', 'endHour': 24, 'endMinute': 'ZERO'}}},
                    {'campaignCriterion': {'type': 'KEYWORD', 'negative': True,
                                           'keyword': {'text': 'olx', 'matchType': 'PHRASE'}}},
                    {'campaignCriterion': {'type': 'DEVICE'}}]
        if q == remote.CAMPAIGN:
            return [{'campaign': {'resourceName': self.japan, 'status': self.campaigns[remote.NAME]['status']}}] \
                if self.japan else []
        if 'FROM ad_group_ad' in q:
            return [{'adGroup': {'name': n}, 'adGroupAd': {'status': 'ENABLED'}} for n in sorted(self.ads)]
        if 'FROM ad_group_criterion' in q:
            names = {r: n for n, r in self.groups.items()}
            return [{'adGroup': {'name': names[g]}, 'adGroupCriterion': {'keyword': {'text': k}}} for g, k in self.keywords]
        if 'FROM ad_group ' in q:
            return [{'adGroup': {'name': n, 'resourceName': r}} for n, r in self.groups.items()]
        rows = [{'campaign': {'name': n, 'status': v['status'], 'targetSpend': {'cpcBidCeilingMicros': v['ceiling']}},
                 'campaignBudget': {'amountMicros': v['budget']}} for n, v in self.campaigns.items()]
        return rows[::-1]

    def mutate(self, body):
        ops = body['mutateOperations']
        self.mutates.append(body)
        if self.quota_after is not None:
            if len(ops) > self.quota_after:
                return 429, QUOTA
            self.quota_after -= len(ops)
        temp, errors = {}, []
        for n, op in enumerate(ops):
            kind, value = next(iter(op.items()))
            item = value['create']
            if kind == 'campaignBudgetOperation':
                temp[item['resourceName']] = item['amountMicros']
            elif kind == 'campaignOperation':
                self.japan = temp[item['resourceName']] = self.new('campaigns')
                self.campaigns[item['name']] = {'status': item['status'], 'budget': temp[item['campaignBudget']],
                                                'ceiling': item['targetSpend']['cpcBidCeilingMicros']}
            elif kind == 'campaignCriterionOperation':
                self.criteria.append(item)
            elif kind == 'campaignAssetOperation':
                self.assets.append(item['asset'])
            elif kind == 'adGroupOperation':
                temp[item['resourceName']] = self.groups[item['name']] = self.new('adGroups')
            elif kind == 'adGroupAdOperation':
                group = temp.get(item['adGroup'], item['adGroup'])
                name = next(k for k, v in self.groups.items() if v == group)
                if name == self.refuse_ad:
                    errors.append({'errorCode': {'policyFindingError': 'POLICY_FINDING'}, 'message': 'disapproved',
                                   'location': {'fieldPathElements': [
                                       {'fieldName': 'mutate_operations', 'index': n},
                                       {'fieldName': 'ad_group_ad_operation'}, {'fieldName': 'create'},
                                       {'fieldName': 'ad'}, {'fieldName': 'responsive_search_ad'},
                                       {'fieldName': 'headlines', 'index': 0}, {'fieldName': 'text'}]},
                                   'details': {'policyFindingDetails': {'policyTopicEntries': [
                                       {'topic': 'GAMBLING', 'type': 'PROHIBITED',
                                        'evidences': [{'textList': {'texts': ['x']}}]}]}}})
                    continue
                self.ads.add(name)
            elif kind == 'adGroupCriterionOperation':
                self.keywords.append((item['adGroup'], item['keyword']['text']))
        answer = {'results': []}
        if errors:
            answer['partialFailureError'] = {'code': 3, 'details': [{'errors': errors}]}
        return 200, answer

    def __call__(self, request, timeout=None):
        if request.full_url == remote.check.TOKEN_ENDPOINT:
            return Response(json.dumps({'access_token': 'ya' + '29.' + 'a' * 30}).encode())
        body = json.loads(request.data)
        if request.full_url.endswith('googleAds:mutate'):
            status, answer = self.mutate(body)
            if status != 200:
                raise remote.check.urllib.error.HTTPError(request.full_url, status, 'x', {}, io.BytesIO(
                    json.dumps(answer).encode()))
            return Response(json.dumps(answer).encode())
        return Response(json.dumps({'results': self.search(body['query'])}).encode())


def run(google):
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / 'keys.json'
        path.write_text(json.dumps(KEYS))
        return json.loads(remote.report(path, google))


class RemoteTests(unittest.TestCase):
    def test_plan_is_the_approved_one(self):
        plan = remote.plan()
        self.assertEqual((len(plan), sum(map(len, plan.values()))), (42, 7133))
        self.assertEqual((HERE / 'keywords_jpus.py').read_bytes(),
                         (HERE.parent / 'ads_bulk_001' / 'keywords_jpus.py').read_bytes())

    def test_first_run_creates_everything_once(self):
        google = Google()
        first = run(google)
        self.assertEqual((first['status'], first['campaign']), ('PASS', 'CREATED'))
        self.assertEqual(first['copied'], {'location': 1, 'language': 2, 'adSchedule': 1, 'keyword': 1})
        self.assertEqual(first['sitelinks'], 6)
        campaign, groups, *chunks = google.mutates
        self.assertNotIn('partialFailure', campaign)
        ops = campaign['mutateOperations']
        camp = [o['campaignOperation']['create'] for o in ops if 'campaignOperation' in o][0]
        self.assertEqual((camp['name'], camp['status'], camp['advertisingChannelType'], camp['targetSpend']),
                         ('Пошук — Японія (UA ART)', 'PAUSED', 'SEARCH', {'cpcBidCeilingMicros': '2000000'}))
        self.assertEqual(camp['networkSettings'], {'targetGoogleSearch': True, 'targetSearchNetwork': True,
                                                   'targetContentNetwork': False})
        budget = [o['campaignBudgetOperation']['create'] for o in ops if 'campaignBudgetOperation' in o][0]
        self.assertEqual(budget['amountMicros'], '100000000')
        self.assertTrue(groups['partialFailure'])
        self.assertEqual(len(groups['mutateOperations']), 84)
        self.assertTrue(all(b['partialFailure'] and len(b['mutateOperations']) <= 600 for b in chunks))
        self.assertEqual(sum(len(b['mutateOperations']) for b in chunks), 7133)
        self.assertEqual(len(chunks), 12)
        self.assertEqual(len(google.keywords), len({k for _, k in google.keywords}))
        self.assertEqual(first['operations_accepted'], len(ops) + 84 + 7133)
        self.assertEqual(first['left'], {'groups_to_create': 0, 'keywords_to_send': 0})
        self.assertEqual(len(google.groups), 42)
        self.assertEqual(len(google.ads), 42)
        self.assertFalse([o for b in google.mutates for o in b['mutateOperations']
                          if 'update' in next(iter(o.values())) or 'remove' in next(iter(o.values()))])

    def test_rerun_creates_nothing(self):
        google = Google()
        run(google)
        count = len(google.mutates)
        second = run(google)
        self.assertEqual((second['status'], second['campaign'], second['keywords_to_send']), ('PASS', 'ALREADY_THERE', 0))
        self.assertEqual(len(google.mutates), count)

    def test_created_paused_and_resumed_later_still_passes(self):
        google = Google()
        self.assertEqual(run(google)['after'][0]['campaign']['status'], 'PAUSED')
        google.campaigns[remote.NAME]['status'] = 'ENABLED'  # turned on later by ADS-PAUSE action resume
        self.assertEqual(run(google)['status'], 'PASS')

    def test_created_enabled_is_unexpected(self):
        google = Google()
        original = google.mutate

        def mutate(body):
            answer = original(body)
            if remote.NAME in google.campaigns:
                google.campaigns[remote.NAME]['status'] = 'ENABLED'
            return answer
        google.mutate = mutate
        self.assertEqual(run(google)['status'], 'UNEXPECTED')

    def test_quota_stop_then_resume_without_doubles(self):
        google = Google(quota_after=13 + 84 + 1200)
        first = run(google)
        self.assertEqual(first['status'], 'PASS_PARTIAL')
        self.assertIn('RESOURCE_EXHAUSTED', first['quota_stop'])
        self.assertEqual(len(google.keywords), 1200)
        self.assertEqual(first['left']['keywords_to_send'], 7133 - 1200)
        sent = len(google.mutates)
        self.assertEqual(sent, 2 + 2 + 1)  # campaign, groups, two chunks, the refused one: nothing after it
        google.quota_after = None
        second = run(google)
        self.assertEqual((second['status'], second['campaign']), ('PASS', 'ALREADY_THERE'))
        self.assertEqual(len(google.keywords), 7133)
        self.assertEqual(len(google.keywords), len({k for _, k in google.keywords}))

    def test_policy_refusal_recorded_and_ad_retried(self):
        google = Google(refuse_ad='UA — Японія — Toyota')
        first = run(google)
        self.assertEqual(first['status'], 'PARTIAL')
        self.assertEqual(first['refused_by_google'], 1)
        self.assertEqual(first['end']['groups_without_ad'], ['UA — Японія — Toyota'])
        self.assertEqual(first['policy_refusals'], [{
            'operation': first['policy_refusals'][0]['operation'], 'group': 'UA — Японія — Toyota',
            'field': 'ad_group_ad_operation.create.ad.responsive_search_ad.headlines[0].text', 'text': 'Toyota з Японії',
            'topics': [{'topic': 'GAMBLING', 'type': 'PROHIBITED', 'evidence': ['x']}]}])
        google.refuse_ad = None
        second = run(google)
        self.assertEqual(second['status'], 'PASS')
        self.assertEqual(len(google.mutates[-1]['mutateOperations']), 1)  # only the missing ad

    def test_other_campaigns_unchanged_or_unexpected(self):
        google = Google()
        original = google.mutate

        def mutate(body):
            google.campaigns[remote.USA]['budget'] = '1'
            return original(body)
        google.mutate = mutate
        self.assertEqual(run(google)['status'], 'UNEXPECTED')

    def test_no_campaign_without_usa_targeting(self):
        google = Google()
        google.search = lambda q, s=google.search: [] if 'FROM campaign_criterion' in q else s(q)
        self.assertEqual(run(google), {'status': 'FAIL', 'error': 'USA_TARGETING_MISSING'})
        self.assertEqual(google.mutates, [])

    def test_pages_and_texts(self):
        for group in remote.plan():
            lang = 'uk' if group.startswith('UA') else 'ru'
            ad = remote.ad(group, 'g')['adGroupAdOperation']['create']['ad']
            rsa = ad['responsiveSearchAd']
            self.assertEqual(ad['finalUrls'], [remote.PAGE[lang]])
            heads = [h['text'] for h in rsa['headlines']]
            descs = [d['text'] for d in rsa['descriptions']]
            self.assertTrue(3 <= len(heads) <= 15 and all(len(h) <= 30 for h in heads), group)
            self.assertEqual(len(heads), len(set(heads)))
            self.assertTrue(2 <= len(descs) <= 4 and all(len(d) <= 90 for d in descs), group)
            self.assertTrue(len(rsa['path1']) <= 15 and len(rsa['path2']) <= 15)
            self.assertFalse([t for t in heads + descs for w in FORBIDDEN if w in t])
            if len(group.split(' — ')) > 2:
                self.assertTrue(heads[0].startswith(group.split(' — ')[2]))
        self.assertIn('seo/ua/', remote.PAGE['uk'])
        self.assertIn('seo/ru/', remote.PAGE['ru'])


class FakeAPI:
    def run(self, mode, run_id, bundle):
        return {'status': 'PASS'}


class ControllerTests(unittest.TestCase):
    TASK = 'ADS-JAPAN-20261129'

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
        self.assertEqual(receipt['evidence_path'], 'cloud/ads_japan_001/20261129.json')

    def test_identity(self):
        with self.assertRaisesRegex(c.ProbeError, 'IDENTITY'):
            c.validate_identity({'UAART_TASK_ID': 'ADS-USA-20261129'}, Path('.'))


class TransportTests(unittest.TestCase):
    def test_never_the_bot(self):
        api = transport.API('test-token')
        with patch.object(api, 'file', return_value=None), \
             patch.object(api, 'json', return_value={'id': transport.BOT_ID}):
            with self.assertRaisesRegex(transport.TransportError, 'TRIGGER_IDENTITY'):
                api.run('probe', '1', 'a' * 64)

    def test_own_prefix(self):
        text = Path(transport.__file__).read_text()
        self.assertIn('adsjapan-', text)
        self.assertNotIn('adsusa', text + (HERE / 'bootstrap.py').read_text())

    def test_bundle_names(self):
        for path in HERE.glob('*.py'):
            self.assertRegex(path.name, re.compile(r'[a-z_]+\.py'))


if __name__ == '__main__':
    unittest.main()

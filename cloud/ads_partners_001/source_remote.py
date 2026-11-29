"""Search campaigns: the Google Search Partner Network turned on (owner 2026-11-29, event
1e16ffa9-7505-4da3-888b-68046869dbcb; review on 2026-12-13).

Campaigns: «Пошук — Україна — Корея (UA ART)» (or its earlier name «Пошук — Київ — Корея (UA ART)») and «Пошук — США
(UA ART)» must exist; «Пошук — Японія (UA ART)» is included when it exists. Reads them, then one googleAds:mutate
(all or nothing) with one CampaignOperation update per campaign whose network_settings.target_search_network is false:
{resourceName, networkSettings: {targetSearchNetwork: true}}, update mask network_settings.target_search_network
(CampaignService; NetworkSettings.target_search_network = "ads will be served on partner sites in the Google Search
Network"). Google Search stays on and the display network off (never sent); budget, bidding, ceiling, status, ads,
keywords and negatives are not sent. Re-read after: partners on, everything else equal → PASS, otherwise UNEXPECTED.
A re-run sends 0 operations. No site, CRM or bot change.
"""
import argparse
import json
import os
from pathlib import Path
import re
import resource
import urllib.request

import source_check as check

HERE = Path(__file__).resolve().parent
KOREA = ('Пошук — Україна — Корея (UA ART)', 'Пошук — Київ — Корея (UA ART)')
USA = 'Пошук — США (UA ART)'
JAPAN = 'Пошук — Японія (UA ART)'  # optional: may not exist yet
NAMES = KOREA + (USA, JAPAN)
MASK = 'network_settings.target_search_network'
CAMPAIGNS = ("SELECT campaign.resource_name, campaign.name, campaign.status, campaign.advertising_channel_type, "
             "campaign.network_settings.target_google_search, campaign.network_settings.target_search_network, "
             "campaign.network_settings.target_content_network, campaign.bidding_strategy_type, "
             "campaign.target_spend.cpc_bid_ceiling_micros, campaign_budget.amount_micros FROM campaign "
             "WHERE campaign.name IN (%s) AND campaign.status != 'REMOVED'" % ', '.join("'%s'" % n for n in NAMES))


def read(customer, headers, query, opener=urllib.request.urlopen):
    rows, token = [], None
    while True:
        body = {'query': query, **({'pageToken': token} if token else {})}
        status, answer = check.call(check.API + 'customers/%s/googleAds:search' % customer, json.dumps(body).encode(),
                                    headers, opener)
        if status != 200:
            raise check.CheckError('READ_%s:%s' % (status, json.dumps(check.errors(answer))[:200]))
        rows += answer.get('results', [])
        token = answer.get('nextPageToken')
        if not token:
            return rows


def state(customer, headers, opener=urllib.request.urlopen):
    """{campaign name: its settings}; the Korea and USA campaigns exactly once each, Japan at most once."""
    found = {}
    for r in read(customer, headers, CAMPAIGNS, opener):
        c, net = r['campaign'], r['campaign'].get('networkSettings', {})
        if c['name'] in found:
            raise check.CheckError('DUPLICATE_CAMPAIGN')
        found[c['name']] = {
            'resource_name': c['resourceName'], 'status': c.get('status'), 'channel': c.get('advertisingChannelType'),
            'google_search': net.get('targetGoogleSearch') is True, 'search_network': net.get('targetSearchNetwork') is True,
            'content_network': net.get('targetContentNetwork') is True, 'bidding': c.get('biddingStrategyType'),
            'ceiling': c.get('targetSpend', {}).get('cpcBidCeilingMicros'),
            'budget': r.get('campaignBudget', {}).get('amountMicros')}
    if sum(n in found for n in KOREA) != 1 or USA not in found:
        raise check.CheckError('CAMPAIGNS_MISSING')
    return found


def plan(current):
    """One CampaignOperation update per Search campaign with the partners off."""
    ops = []
    for name in sorted(current):
        c = current[name]
        if c['channel'] != 'SEARCH' or not c['google_search'] or c['content_network']:
            raise check.CheckError('PRECONDITION_' + re.sub(r'\W+', '_', name).strip('_').upper()[:40])
        if not c['search_network']:
            ops.append({'campaignOperation': {'update': {'resourceName': c['resource_name'],
                                                         'networkSettings': {'targetSearchNetwork': True}},
                                              'updateMask': MASK}})
    return ops


def unchanged(before, after):
    """Every read field except target_search_network is the same."""
    def rest(c):
        return {k: v for k, v in c.items() if k != 'search_network'}
    return rest(before) == rest(after)


def run(keys, opener=urllib.request.urlopen):
    token, _ = check.access_token(keys, opener)
    headers = {'Authorization': 'Bearer ' + token, 'developer-token': keys['developer_token'],
               'login-customer-id': keys['login_customer_id'], 'Content-Type': 'application/json'}
    customer = keys['customer_id']
    before = state(customer, headers, opener)
    ops = plan(before)
    value = {'operations': len(ops), 'japan_present': JAPAN in before}
    if ops:
        status, answer = check.call(check.API + 'customers/%s/googleAds:mutate' % customer,
                                    json.dumps({'mutateOperations': ops}).encode(), headers, opener)
        if status != 200:
            value.update(status='FAIL', mutate={'http': status, **check.errors(answer)},
                         campaigns={n: {'before': c} for n, c in before.items()})
            return value
    after = state(customer, headers, opener)
    campaigns, good = {}, True
    for name, b in sorted(before.items()):
        a = after.get(name)
        ok = a is not None and a['search_network'] and unchanged(b, a)
        good = good and ok
        campaigns[name] = {'before': b, 'after': a, 'result': ('ALREADY_ON' if b['search_network'] else 'UPDATED')
                           if ok else 'UNEXPECTED'}
    good = good and set(after) == set(before)
    value.update(campaigns=campaigns, status='PASS' if good else 'UNEXPECTED')
    return value


def report(path=check.KEYS_PATH, opener=urllib.request.urlopen):
    keys = json.loads(Path(path).read_text(encoding='utf-8'))
    if not all(keys.get(n) for n in check.KEY_NAMES + ('login_customer_id', 'customer_id')):
        return json.dumps({'status': 'KEYS_INCOMPLETE'})
    try:
        value = run(keys, opener)
    except check.CheckError as error:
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
        value = json.loads(report())
    except Exception as error:
        value = {'status': 'FAIL', 'error': type(error).__name__ + ':' + str(error)[:80]}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=1 if value.get('operations') else 0)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

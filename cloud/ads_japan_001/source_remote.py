"""Search campaign «Пошук — Японія (UA ART)» with the Japan keyword plan (owner 29.11 «да»: 100 UAH/day, Maximize
clicks with a 2 UAH ceiling, the 7 133 keywords in 42 groups of keywords_jpus.plan('japan')); created PAUSED (owner
01.12, event b6acdca3: ads off for now, keywords keep loading) — turned on later by cloud/ads_pause_001 action resume.

1. Campaign and budget, if no campaign with this name exists: one all-or-nothing googleAds:mutate — budget 100 UAH/day,
   the campaign (Google Search and search partners (owner 29.11), no display network; Maximize clicks, 2 UAH ceiling,
   PAUSED),
   the places, languages, schedule and negative phrases of the USA campaign (read from it), and the USA campaign's
   sitelinks (its own assets, reused as they are). A campaign with this name is never created again or changed.
2. Every plan group missing in the campaign with one responsive search ad (uk group → the Ukrainian «під замовлення»
   page, ru group → the Russian «под заказ» page; ru/japan.html answers 404), and an ad for a group that has none;
   one mutate, partialFailure.
3. The plan's keywords not yet in the campaign (by text: never the same search twice), phrase match, in chunks of
   CHUNK operations, partialFailure; Google's refusals are counted, policy refusals listed with group, text and topic.
   A quota answer (HTTP 429 / RESOURCE_EXHAUSTED / quotaError) stops all sending at once: status PASS_PARTIAL; a
   re-run sends only what is still missing.
The USA and Korea campaigns are only read; their state before and after is compared. No site, CRM or bot change.
"""
import argparse
import json
import os
from pathlib import Path
import re
import resource
import urllib.request

import keywords_jpus
import source_check as check

HERE = Path(__file__).resolve().parent
NAME = 'Пошук — Японія (UA ART)'
USA = 'Пошук — США (UA ART)'
KOREA = 'Пошук — Україна — Корея (UA ART)'
BUDGET_MICROS = 100000000  # 100 UAH a day
CEILING_MICROS = 2000000  # 2 UAH a click
CHUNK = 600
SITE = 'https://www.uaart.com.ua/video/'
PAGE = {'uk': SITE + 'seo/ua/avto-z-yaponii-pid-zamovlennia.html', 'ru': SITE + 'seo/ru/avto-iz-yaponii-pod-zakaz.html'}
# Approved facts (cloud/ads_bulk_001/plan.py, the Japan pages of the site). Policy lessons kept: no «Ставка», no
# «Отримайте пропозицію» / «Получите предложение», no «лоти … щодня», no «Курс НБУ», no forced capitals.
UK_HEAD = ['Авто з Японії під ключ', 'Авто з Японії під замовлення', 'Пригон авто з Японії', 'Купити авто з Японії',
           'Лише з лівим кермом', 'Послуга — 600 $', 'Ціна фіксується в договорі', 'Офіс у Києві, Перемоги 20',
           'VIN, фото, відео, діагностика', 'Понад 5 років досвіду', 'Понад 130 проданих авто', 'Кредит і лізинг',
           'Офіційний договір']
UK_DESC = ['Купуємо авто на аукціонах Японії, перевіряємо й робимо пригон під ключ до Києва.',
           'Фіксована послуга 600 $. Ціна під ключ у договорі: викуп, доставка, розмитнення.',
           'Лише авто з лівим кермом. Фото, відео, VIN і перевірка історії кожного авто.',
           'Залиште заявку — менеджер напише у Viber або Telegram.']
RU_HEAD = ['Авто из Японии под ключ', 'Авто из Японии под заказ', 'Пригон авто из Японии', 'Купить авто из Японии',
           'Только с левым рулём', 'Услуга — 600 $', 'Цена фиксируется в договоре', 'Офис в Киеве, Победы 20',
           'VIN, фото, видео, диагностика', 'Более 5 лет опыта', 'Более 130 проданных авто', 'Кредит и лизинг',
           'Официальный договор']
RU_DESC = ['Покупаем авто на аукционах Японии, проверяем и делаем пригон под ключ в Киев.',
           'Фиксированная услуга 600 $. Цена под ключ в договоре: выкуп, доставка, растаможка.',
           'Только авто с левым рулём. Фото, видео, VIN и проверка истории каждого авто.',
           'Оставьте заявку — менеджер напишет в Viber или Telegram.']

STATE = ("SELECT campaign.name, campaign.status, campaign.target_spend.cpc_bid_ceiling_micros, "
         "campaign.network_settings.target_search_network, campaign.network_settings.target_content_network, "
         "campaign_budget.amount_micros FROM campaign WHERE campaign.name IN ('%s', '%s', '%s')" % (NAME, USA, KOREA))
CAMPAIGN = "SELECT campaign.resource_name, campaign.status FROM campaign WHERE campaign.name = '%s'" % NAME
USA_CRITERIA = ("SELECT campaign.name, campaign_criterion.type, campaign_criterion.negative, "
                "campaign_criterion.location.geo_target_constant, campaign_criterion.language.language_constant, "
                "campaign_criterion.ad_schedule.day_of_week, campaign_criterion.ad_schedule.start_hour, "
                "campaign_criterion.ad_schedule.start_minute, campaign_criterion.ad_schedule.end_hour, "
                "campaign_criterion.ad_schedule.end_minute, campaign_criterion.keyword.text, "
                "campaign_criterion.keyword.match_type FROM campaign_criterion WHERE campaign.name = '%s'" % USA)
USA_SITELINKS = ("SELECT campaign.name, asset.resource_name, asset.sitelink_asset.link_text FROM campaign_asset "
                 "WHERE campaign.name = '%s' AND campaign_asset.field_type = 'SITELINK' "
                 "AND campaign_asset.status = 'ENABLED'" % USA)
GROUPS = "SELECT ad_group.resource_name, ad_group.name FROM ad_group WHERE campaign.name = '%s'" % NAME
KEYWORDS = ("SELECT ad_group.name, ad_group_criterion.keyword.text FROM ad_group_criterion WHERE campaign.name = '%s' "
            "AND ad_group_criterion.type = 'KEYWORD' AND ad_group_criterion.negative = FALSE "
            "AND ad_group_criterion.status != 'REMOVED'" % NAME)
ADS = ("SELECT ad_group.name, ad_group_ad.status FROM ad_group_ad WHERE campaign.name = '%s' "
       "AND ad_group_ad.status != 'REMOVED'" % NAME)


class QuotaStop(check.CheckError):
    """Google refused for the daily quota: nothing more is sent in this run."""


def quota(status, answer):
    info = check.errors(answer)
    return status == 429 or info['status'] == 'RESOURCE_EXHAUSTED' or \
        any(e['code'].startswith('quotaError=') for e in info['errors'])


def read(customer, headers, query, opener=urllib.request.urlopen):
    rows, token = [], None
    while True:
        body = {'query': query, **({'pageToken': token} if token else {})}
        status, answer = check.call(check.API + 'customers/%s/googleAds:search' % customer, json.dumps(body).encode(),
                                    headers, opener)
        if status != 200:
            raise (QuotaStop if quota(status, answer) else check.CheckError)(
                'READ_%s:%s' % (status, json.dumps(check.errors(answer))[:200]))
        rows += answer.get('results', [])
        token = answer.get('nextPageToken')
        if not token:
            return rows


def plan():
    return keywords_jpus.plan('japan')


def copied(criteria, campaign):
    """The USA campaign's places, languages, schedule and negative phrases for the new campaign."""
    ops = []
    for row in criteria:
        c = row['campaignCriterion']
        kind = c.get('type')
        body = {'campaign': campaign}
        if kind == 'LOCATION':
            body['location'] = {'geoTargetConstant': c['location']['geoTargetConstant']}
            if c.get('negative'):
                body['negative'] = True
        elif kind == 'LANGUAGE':
            body['language'] = {'languageConstant': c['language']['languageConstant']}
        elif kind == 'AD_SCHEDULE':
            a = c['adSchedule']
            body['adSchedule'] = {'dayOfWeek': a['dayOfWeek'], 'startHour': a['startHour'], 'endHour': a['endHour'],
                                  'startMinute': a.get('startMinute', 'ZERO'), 'endMinute': a.get('endMinute', 'ZERO')}
        elif kind == 'KEYWORD' and c.get('negative'):
            body.update(negative=True, keyword={'text': c['keyword']['text'], 'matchType': c['keyword']['matchType']})
        else:
            continue
        ops.append({'campaignCriterionOperation': {'create': body}})
    return ops


def campaign_operations(customer, criteria, sitelinks):
    base = 'customers/%s/' % customer
    budget, campaign = base + 'campaignBudgets/-1', base + 'campaigns/-2'
    ops = [{'campaignBudgetOperation': {'create': {'resourceName': budget, 'name': NAME + ' — бюджет',
                                                   'amountMicros': str(BUDGET_MICROS), 'deliveryMethod': 'STANDARD',
                                                   'explicitlyShared': False}}},
           {'campaignOperation': {'create': {
               'resourceName': campaign, 'name': NAME, 'status': 'PAUSED', 'advertisingChannelType': 'SEARCH',
               'campaignBudget': budget, 'targetSpend': {'cpcBidCeilingMicros': str(CEILING_MICROS)},
               'networkSettings': {'targetGoogleSearch': True, 'targetSearchNetwork': True,
                                   'targetContentNetwork': False},
               'geoTargetTypeSetting': {'positiveGeoTargetType': 'PRESENCE', 'negativeGeoTargetType': 'PRESENCE'},
               'containsEuPoliticalAdvertising': 'DOES_NOT_CONTAIN_EU_POLITICAL_ADVERTISING'}}}]
    ops += copied(criteria, campaign)
    ops += [{'campaignAssetOperation': {'create': {'campaign': campaign, 'asset': r['asset']['resourceName'],
                                                   'fieldType': 'SITELINK'}}} for r in sitelinks]
    return ops


def ad(group, ad_group):
    """One responsive search ad: «<brand> з Японії» first for a brand group, then the approved headlines."""
    lang = 'uk' if group.startswith('UA') else 'ru'
    head, desc = (UK_HEAD, UK_DESC) if lang == 'uk' else (RU_HEAD, RU_DESC)
    parts = group.split(' — ')
    if len(parts) > 2:
        head = ['%s %s' % (parts[2], 'з Японії' if lang == 'uk' else 'из Японии')] + head
    head = [h for n, h in enumerate(head) if len(h) <= 30 and h not in head[:n]][:15]
    return {'adGroupAdOperation': {'create': {'adGroup': ad_group, 'status': 'ENABLED', 'ad': {
        'finalUrls': [PAGE[lang]], 'responsiveSearchAd': {'headlines': [{'text': h} for h in head],
                                                          'descriptions': [{'text': d} for d in desc],
                                                          'path1': 'japan', 'path2': 'kyiv' if lang == 'uk' else 'kiev'}}}}}


def state(customer, headers, opener=urllib.request.urlopen):
    rows = read(customer, headers, CAMPAIGN, opener)
    if len(rows) != 1:
        raise check.CheckError('CAMPAIGNS_%d' % len(rows))
    return {'campaign': rows[0]['campaign']['resourceName'],
            'groups': {r['adGroup']['name']: r['adGroup']['resourceName'] for r in read(customer, headers, GROUPS, opener)},
            'keywords': {r['adGroupCriterion']['keyword']['text'] for r in read(customer, headers, KEYWORDS, opener)},
            'with_ads': {r['adGroup']['name'] for r in read(customer, headers, ADS, opener)}}


def group_operations(customer, current):
    """Every missing plan group with one ad, and an ad for a plan group that has none."""
    ops = []
    for n, group in enumerate(g for g in plan() if g not in current['groups']):
        temp = 'customers/%s/adGroups/-%d' % (customer, 1000 + n)
        ops.append({'adGroupOperation': {'create': {'resourceName': temp, 'name': group, 'status': 'ENABLED',
                                                    'campaign': current['campaign'], 'type': 'SEARCH_STANDARD'}}})
        ops.append(ad(group, temp))
    ops += [ad(g, current['groups'][g]) for g in plan() if g in current['groups'] and g not in current['with_ads']]
    return ops


def keyword_operations(current):
    """The plan's keywords not yet in the campaign, for the groups that exist (nothing twice by text)."""
    return [{'adGroupCriterionOperation': {'create': {'adGroup': current['groups'][g], 'status': 'ENABLED',
                                                      'keyword': {'text': k, 'matchType': 'PHRASE'}}}}
            for g, ks in plan().items() if g in current['groups'] for k in ks if k not in current['keywords']]


def _list(value):
    return value if isinstance(value, list) else []


def _dict(value):
    return value if isinstance(value, dict) else {}


def _path(item):
    return [e for e in _list(_dict(item.get('location')).get('fieldPathElements')) if isinstance(e, dict)]


def findings(failure):
    found = []
    for detail in _list(_dict(failure).get('details')):
        for item in _list(_dict(detail).get('errors')):
            entry = {'code': json.dumps(item.get('errorCode', {})), 'message': str(item.get('message', ''))[:120]}
            path = _path(item)
            if path:
                entry['field'] = '.'.join('%s%s' % (e.get('fieldName'), '[%s]' % e['index'] if 'index' in e else '')
                                         for e in path)
            found.append(entry)
    return found


def _camel(name):
    return re.sub(r'_([a-z])', lambda m: m.group(1).upper(), str(name))


def _text_at(op, path):
    node = op
    for e in path:
        if not isinstance(node, dict):
            return None
        node = node.get(_camel(e.get('fieldName')), node.get(e.get('fieldName')))
        if 'index' in e:
            node = node[e['index']] if isinstance(node, list) and isinstance(e['index'], int) \
                and 0 <= e['index'] < len(node) else None
    return node if isinstance(node, str) else None


def policy_refusals(failure, ops, names=None):
    """Per refused operation with policy findings: the group, the refused field and its text, each topic with its type
    and evidence texts (as cloud/ads_bulk_001)."""
    names = dict(names or {})
    names.update({_dict(o.get('adGroupOperation')).get('create', {}).get('resourceName'):
                  _dict(o.get('adGroupOperation')).get('create', {}).get('name')
                  for o in ops if 'create' in _dict(o.get('adGroupOperation'))})
    found = []
    for detail in _list(_dict(failure).get('details')):
        for item in _list(_dict(detail).get('errors')):
            topics = _list(_dict(_dict(item.get('details')).get('policyFindingDetails')).get('policyTopicEntries'))
            if not topics:
                continue
            path = _path(item)
            index = path[0].get('index') if path else None
            op = ops[index] if isinstance(index, int) and 0 <= index < len(ops) else {}
            target = next((_dict(v).get('create', {}) for v in op.values() if 'create' in _dict(v)), {})
            group = target.get('name') or names.get(target.get('adGroup'), target.get('adGroup'))
            entry = {'operation': index, 'group': group,
                     'field': '.'.join('%s%s' % (e.get('fieldName'), '[%s]' % e['index'] if 'index' in e else '')
                                       for e in path[1:]) or None,
                     'text': _text_at(op, path[1:]), 'topics': []}
            for t in topics:
                t = _dict(t)
                evidence = []
                for ev in _list(t.get('evidences')):
                    ev = _dict(ev)
                    evidence += _list(_dict(ev.get('textList')).get('texts'))
                    evidence += _list(_dict(ev.get('destinationTextList')).get('destinationTexts'))
                    evidence += _list(_dict(ev.get('websiteList')).get('websites'))
                entry['topics'].append({'topic': t.get('topic'), 'type': t.get('type'),
                                        'evidence': [str(x)[:120] for x in evidence][:10]})
            found.append(entry)
    return found


def mutate(customer, headers, ops, opener, names=None, partial=True):
    body = {'mutateOperations': ops, **({'partialFailure': True} if partial else {})}
    status, answer = check.call(check.API + 'customers/%s/googleAds:mutate' % customer, json.dumps(body).encode(),
                                headers, opener)
    if status != 200:
        if quota(status, answer):
            raise QuotaStop('MUTATE_%s:%s' % (status, json.dumps(check.errors(answer), ensure_ascii=False)[:250]))
        return {'http': status, **check.errors(answer)}
    refused = findings(answer.get('partialFailureError'))
    result = {'sent': len(ops), 'refused': len(refused), 'codes': sorted({r['code'] for r in refused})[:8],
              'examples': refused[:8]}
    policy = policy_refusals(answer.get('partialFailureError'), ops, names)
    if policy:
        result['policy_refusals'] = policy
    return result


def summary(current):
    groups = sorted(current['groups'])
    return {'groups': len(groups), 'keywords': len(current['keywords']),
            'groups_without_ad': sorted(set(groups) - current['with_ads'])}


def others(rows):
    return sorted((r for r in rows if r['campaign']['name'] != NAME), key=lambda r: r['campaign']['name'])


def run(keys, opener=urllib.request.urlopen):
    token, _ = check.access_token(keys, opener)
    headers = {'Authorization': 'Bearer ' + token, 'developer-token': keys['developer_token'],
               'login-customer-id': keys['login_customer_id'], 'Content-Type': 'application/json'}
    customer = keys['customer_id']
    before = read(customer, headers, STATE, opener)
    value = {'before': before, 'steps': []}
    try:
        existing = read(customer, headers, CAMPAIGN, opener)
        if len(existing) > 1:
            raise check.CheckError('CAMPAIGNS_%d' % len(existing))
        if existing:
            value['campaign'] = 'ALREADY_THERE'
        else:
            criteria = read(customer, headers, USA_CRITERIA, opener)
            kinds = {r['campaignCriterion'].get('type') for r in criteria}
            if not {'LOCATION', 'LANGUAGE'} <= kinds:  # never a campaign without the USA campaign's places
                raise check.CheckError('USA_TARGETING_MISSING')
            ops = campaign_operations(customer, criteria, read(customer, headers, USA_SITELINKS, opener))
            value['copied'] = {k: sum(1 for o in ops if k in o.get('campaignCriterionOperation', {}).get('create', {}))
                               for k in ('location', 'language', 'adSchedule', 'keyword')}
            value['sitelinks'] = sum(1 for o in ops if 'campaignAssetOperation' in o)
            result = mutate(customer, headers, ops, opener, partial=False)
            value['steps'].append({'campaign': result})
            if 'http' in result:
                value['status'] = 'FAIL'
                return value
            value['campaign'] = 'CREATED'
        current = state(customer, headers, opener)
        value['start'] = summary(current)
        ops = group_operations(customer, current)
        if ops:
            result = mutate(customer, headers, ops, opener, {r: n for n, r in current['groups'].items()})
            value['steps'].append({'groups': result})
            current = state(customer, headers, opener)
        ops = keyword_operations(current)
        value['keywords_to_send'] = len(ops)
        for start in range(0, len(ops), CHUNK):
            result = mutate(customer, headers, ops[start:start + CHUNK], opener)
            value['steps'].append({'keywords_%d' % start: result})
            if 'http' in result:
                break
    except QuotaStop as error:
        value['quota_stop'] = str(error)[:300]
    value['operations_accepted'] = sum(r.get('sent', 0) - r.get('refused', 0) for s in value['steps'] for r in s.values())
    value['refused_by_google'] = sum(r.get('refused', 0) for s in value['steps'] for r in s.values())
    value['policy_refusals'] = [p for s in value['steps'] for r in s.values() for p in r.pop('policy_refusals', [])]
    try:
        after, final = read(customer, headers, STATE, opener), state(customer, headers, opener)
    except check.CheckError as error:  # a quota answer on the reads too: what was sent is what is known
        value.update(after_unreadable=str(error)[:300], status='PARTIAL')
        return value
    value['after'], value['end'] = after, summary(final)
    value['plan'] = {'groups': len(plan()), 'keywords': sum(map(len, plan().values()))}
    value['left'] = {'groups_to_create': sum(1 for g in plan() if g not in final['groups']),
                     'keywords_to_send': len(keyword_operations(final))}
    japan = [r for r in after if r['campaign']['name'] == NAME]
    # created now: PAUSED; created before: PAUSED, or ENABLED once resumed (never changed by this package)
    status = ('PAUSED',) if value.get('campaign') == 'CREATED' else ('PAUSED', 'ENABLED')
    safe = others(after) == others(before) and len(japan) == 1 and japan[0]['campaign'].get('status') in status \
        and japan[0]['campaign'].get('targetSpend', {}).get('cpcBidCeilingMicros') == str(CEILING_MICROS) \
        and japan[0].get('campaignBudget', {}).get('amountMicros') == str(BUDGET_MICROS)
    done = not any(value['left'].values()) and not value['end']['groups_without_ad']
    value['status'] = ('PASS_PARTIAL' if safe else 'UNEXPECTED') if 'quota_stop' in value else \
        'PASS' if safe and done else 'PARTIAL' if safe else 'UNEXPECTED'
    return value


def report(path=check.KEYS_PATH, opener=urllib.request.urlopen):
    keys = json.loads(Path(path).read_text(encoding='utf-8'))
    if not all(keys.get(n) for n in check.KEY_NAMES + ('login_customer_id', 'customer_id')):
        return json.dumps({'status': 'KEYS_INCOMPLETE'})
    try:
        value = run(keys, opener)
    except QuotaStop as error:  # the quota answered the first read: nothing was sent
        value = {'status': 'PASS_PARTIAL', 'quota_stop': str(error)[:300], 'operations_accepted': 0}
    except check.CheckError as error:
        value = {'status': 'FAIL', 'error': str(error)}
    return check.clean(value, keys)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.run):
        raise SystemExit('RUN_ID')
    resource.setrlimit(resource.RLIMIT_CPU, (240, 250))
    work = HERE / 'runs' / args.run
    work.mkdir(parents=True, exist_ok=True, mode=0o700)
    receipt = work / 'receipt-probe.json'
    if receipt.exists():
        return 0
    try:
        value = json.loads(report())
    except Exception as error:
        value = {'status': 'FAIL', 'error': type(error).__name__ + ':' + str(error)[:80]}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=1)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

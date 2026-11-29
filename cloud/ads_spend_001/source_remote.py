"""Read-only Google Ads spend report (ADS-SPEND, owner 2026-11-29: the card charges look bigger than the ad spend).

With the keys file on the server (never copied, never in the report): a fresh access token, then only reading calls:
- googleAds:search (GAQL) — the account (name, currency, time zone); every campaign with its daily budget and bid
  ceiling (campaign.target_spend.cpc_bid_ceiling_micros, Maximize clicks); cost, clicks, impressions and average CPC
  per day and per campaign for LAST_30_DAYS and TODAY; billing_setup and account_budget;
- InvoiceService.ListInvoices (GET) for this month — monthly invoicing only, a card account gets an error.
A billing read error is recorded as "not available" and never fails the run. Nothing is created, changed or spent:
no mutate call exists in this file. Money in UAH = micros / 1e6 (account currency in the report).
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import resource
import urllib.parse
import urllib.request

import source_check as check

HERE = Path(__file__).resolve().parent
REACTIVATED = '2026-11-27'  # campaigns enabled again (owner)
OVERDELIVERY_LIMIT = 2.0  # Google may spend up to 2x the average daily budget on one day
METRICS = ('segments.date, campaign.id, campaign.name, campaign.status, campaign_budget.amount_micros, '
           'metrics.cost_micros, metrics.clicks, metrics.impressions, metrics.average_cpc')
QUERIES = {
    'account': 'SELECT customer.id, customer.descriptive_name, customer.currency_code, customer.time_zone FROM customer',
    'campaigns': 'SELECT campaign.id, campaign.name, campaign.status, campaign.bidding_strategy_type, '
                 'campaign.bidding_strategy, campaign.target_spend.cpc_bid_ceiling_micros, '
                 'campaign_budget.amount_micros, campaign_budget.delivery_method FROM campaign',
    'daily': 'SELECT %s FROM campaign WHERE segments.date DURING LAST_30_DAYS' % METRICS,
    'today': 'SELECT %s FROM campaign WHERE segments.date DURING TODAY' % METRICS,
}
BILLING = {
    'billing_setup': 'SELECT billing_setup.id, billing_setup.status, billing_setup.payments_account, '
                     'billing_setup.start_date_time, billing_setup.end_date_time FROM billing_setup',
    'account_budget': 'SELECT account_budget.id, account_budget.status, account_budget.billing_setup, '
                      'account_budget.approved_spending_limit_micros, account_budget.approved_spending_limit_type, '
                      'account_budget.proposed_spending_limit_micros, account_budget.adjusted_spending_limit_micros, '
                      'account_budget.amount_served_micros, account_budget.total_adjustments_micros, '
                      'account_budget.proposed_start_date_time, account_budget.proposed_end_date_time, '
                      'account_budget.approved_start_date_time, account_budget.approved_end_date_time FROM account_budget',
}
MONTHS = ('JANUARY', 'FEBRUARY', 'MARCH', 'APRIL', 'MAY', 'JUNE', 'JULY', 'AUGUST', 'SEPTEMBER', 'OCTOBER', 'NOVEMBER',
          'DECEMBER')
NOTES = ['metrics.cost_micros is the ad cost without taxes, in the account currency',
         'campaign_budget.amount_micros is the current daily budget, not the budget of that day',
         'Google may spend up to 2x the daily budget on one day; the month stays within 30.4 x the daily budget']


def uah(micros):
    return round(int(micros or 0) / 1e6, 2)


def search(customer, headers, query, opener=urllib.request.urlopen):
    """(status, rows or Google's error) for one GAQL query, all pages."""
    rows, token = [], None
    while True:
        body = {'query': query, **({'pageToken': token} if token else {})}
        status, answer = check.call(check.API + 'customers/%s/googleAds:search' % customer, json.dumps(body).encode(),
                                    headers, opener)
        if status != 200:
            return status, {'http': status, **check.errors(answer)}
        rows += answer.get('results', [])
        token = answer.get('nextPageToken')
        if not token:
            return status, rows


def read(customer, headers, query, opener=urllib.request.urlopen):
    status, rows = search(customer, headers, query, opener)
    if status != 200:
        raise check.CheckError('READ_%s:%s' % (status, json.dumps(rows, ensure_ascii=False)[:200]))
    return rows


def optional(customer, headers, query, opener=urllib.request.urlopen):
    """Billing read: rows, or "not available" with Google's error; never stops the run."""
    try:
        status, rows = search(customer, headers, query, opener)
    except Exception as error:  # network or answer format: billing is optional
        return {'available': False, 'error': type(error).__name__}
    return {'available': True, 'rows': rows} if status == 200 else {'available': False, **rows}


def invoices(customer, headers, setups, today, opener=urllib.request.urlopen):
    """This month's invoices per billing setup (monthly invoicing only), else "not available"."""
    if not setups:
        return {'available': False, 'reason': 'NO_BILLING_SETUP'}
    value = {}
    for setup in setups:
        params = urllib.parse.urlencode({'billingSetup': setup, 'issueYear': str(today.year),
                                         'issueMonth': MONTHS[today.month - 1]})
        try:
            status, answer = check.call(check.API + 'customers/%s/invoices?%s' % (customer, params), None,
                                        headers, opener)
        except Exception as error:
            value[setup] = {'available': False, 'error': type(error).__name__}
            continue
        value[setup] = ({'available': True, 'invoices': [
            {k: i.get(k) for k in ('id', 'type', 'issueDate', 'dueDate', 'currencyCode', 'subtotalAmountMicros',
                                   'taxAmountMicros', 'totalAmountMicros', 'serviceDateRange')}
            for i in answer.get('invoices', [])]} if status == 200 else {'available': False, 'http': status,
                                                                          **check.errors(answer)})
    return value


def campaigns(rows):
    out = {}
    for row in rows:
        c, b = row.get('campaign', {}), row.get('campaignBudget', {})
        ceiling = (c.get('targetSpend') or {}).get('cpcBidCeilingMicros')
        out[str(c.get('id'))] = {'name': c.get('name'), 'status': c.get('status'),
                                 'bidding': c.get('biddingStrategyType'), 'portfolio': c.get('biddingStrategy'),
                                 'daily_budget_uah': uah(b.get('amountMicros')), 'delivery': b.get('deliveryMethod'),
                                 'cpc_ceiling_uah': uah(ceiling) if ceiling else None}
    return out


def days(rows):
    """One row per day and campaign (TODAY rows come last and win), sorted by date and name."""
    found = {}
    for row in rows:
        c, m = row.get('campaign', {}), row.get('metrics', {})
        date = row.get('segments', {}).get('date')
        cost, budget = int(m.get('costMicros') or 0), int(row.get('campaignBudget', {}).get('amountMicros') or 0)
        found[(date, str(c.get('id')))] = {
            'date': date, 'campaign': c.get('name'), 'campaign_id': str(c.get('id')), 'status': c.get('status'),
            'cost_micros': cost, 'cost_uah': uah(cost), 'clicks': int(m.get('clicks') or 0),
            'impressions': int(m.get('impressions') or 0), 'average_cpc_uah': uah(m.get('averageCpc')),
            'daily_budget_uah': uah(budget), 'budget_ratio': round(cost / budget, 2) if budget else None}
    return sorted(found.values(), key=lambda r: (r['date'] or '', r['campaign'] or ''))


def total(rows):
    cost = sum(r['cost_micros'] for r in rows)
    clicks = sum(r['clicks'] for r in rows)
    dates = sorted({r['date'] for r in rows})
    return {'cost_uah': uah(cost), 'clicks': clicks, 'impressions': sum(r['impressions'] for r in rows),
            'average_cpc_uah': uah(cost / clicks) if clicks else None,
            'first_date': dates[0] if dates else None, 'last_date': dates[-1] if dates else None}


def per_day(rows):
    out = {}
    for row in rows:
        day = out.setdefault(row['date'], {'cost_micros': 0, 'clicks': 0})
        day['cost_micros'] += row['cost_micros']
        day['clicks'] += row['clicks']
    return {d: {'cost_uah': uah(v['cost_micros']), 'clicks': v['clicks']} for d, v in sorted(out.items())}


def run(keys, opener=urllib.request.urlopen, today=None):
    token, _ = check.access_token(keys, opener)
    headers = {'Authorization': 'Bearer ' + token, 'developer-token': keys['developer_token'],
               'login-customer-id': keys['login_customer_id'], 'Content-Type': 'application/json'}
    customer = keys['customer_id']
    raw = {name: read(customer, headers, query, opener) for name, query in QUERIES.items()}
    account = (raw['account'] or [{}])[0].get('customer', {})
    rows = days(raw['daily'] + raw['today'])
    over = [dict(date=r['date'], campaign=r['campaign'], cost_uah=r['cost_uah'], daily_budget_uah=r['daily_budget_uah'],
                 ratio=r['budget_ratio'], above_2x=r['budget_ratio'] > OVERDELIVERY_LIMIT)
            for r in rows if r['budget_ratio'] is not None and r['budget_ratio'] > 1]
    billing = {name: optional(customer, headers, query, opener) for name, query in BILLING.items()}
    setups = [r.get('billingSetup', {}).get('resourceName') for r in billing['billing_setup'].get('rows', [])]
    billing['invoices'] = invoices(customer, headers, setups, today or datetime.date.today(), opener)
    value = {
        'status': 'PASS',
        'account': {'id': account.get('id'), 'name': account.get('descriptiveName'),
                    'currency': account.get('currencyCode'), 'time_zone': account.get('timeZone')},
        'campaigns': campaigns(raw['campaigns']),
        'totals': {'since_' + REACTIVATED: total([r for r in rows if r['date'] >= REACTIVATED]),
                   'last_30_days_and_today': total(rows)},
        'per_day': per_day(rows),
        'overdelivery': over,
        'billing': billing,
        'notes': NOTES,
        'queries': {**QUERIES, **BILLING},
    }
    for row in rows:
        row.pop('cost_micros')
    value['days'] = rows
    return value


def report(path=check.KEYS_PATH, opener=urllib.request.urlopen, today=None):
    keys = json.loads(Path(path).read_text(encoding='utf-8'))
    if not all(keys.get(n) for n in check.KEY_NAMES + ('login_customer_id', 'customer_id')):
        return json.dumps({'status': 'KEYS_INCOMPLETE'})
    try:
        value = run(keys, opener, today)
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
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=0)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

"""GROWTH-LEADS read-only report for the HEAD OF GROWTH agent (owner «Да» 2027-01-02): every enquiry with its status.

One row per lead of the client bot desk (site enquiries and the client bot's own): number, time, folder, car of
interest, source, page, status and when the status last changed. Names, phones, usernames, message texts and notes
never leave the server: only a yes/no test mark and a yes/no note mark.
The order storage answers with interruptions (LEAD-DESK-ERR-001), so reading is repeated a few times; a failed read
is reported as FAIL, never as «no enquiries».
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import resource
import sqlite3
import sys
import time

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')
COMPANY_PHONE = '380992222002'
TEST = re.compile(r'(?i)тест|test|claude|перевір|провер|smoke')
ATTEMPTS, PAUSE_SECONDS = 4, 15


def digits(value):
    return re.sub(r'\D', '', str(value or ''))


def safe(value, limit=60):
    """Short text without links, e-mails, usernames or long digit runs (a customer may type them into a free field)."""
    text = re.sub(r'\S*[@/]\S*', '…', str(value or ''))
    text = re.sub(r'\+?\d[\d\s()-]{6,}\d', '…', text)
    return ' '.join(text.split())[:limit]


def iso(seconds):
    return datetime.datetime.fromtimestamp(int(seconds), datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def is_test(lead):
    phone = digits(lead.phone)
    return bool(TEST.search(lead.name)) or (len(phone) >= 9 and COMPANY_PHONE.endswith(phone[-9:]))


def public_row(lead, state, enquiry):
    data = (enquiry or {}).get('data') or {}
    attribution = data.get('attribution') or {}
    source = 'Google Ads' if any(k in attribution for k in ('gclid', 'gbraid', 'wbraid')) else attribution.get('utm_source')
    status = state['status'] if state else 'new'
    changed = state['changed_at'] if state else None
    return {'number': (enquiry or {}).get('number') or lead.key, 'created_at': iso(lead.created_at),
            'folder': lead.folder, 'subject': safe(lead.subject), 'from': 'site' if enquiry else 'client_bot',
            'page': safe_path(data.get('source_path')), 'ad_source': safe(source) or None, 'status': status,
            'status_changed_at': iso(changed) if changed else None, 'has_note': bool(state and state['note']),
            'test_mark': is_test(lead)}


def safe_path(value):
    return value if isinstance(value, str) and re.fullmatch(r'/[A-Za-z0-9_./-]{1,120}', value) else None


def read_states(path):
    """{lead key: status, note, changed_at} of the desk; a lead without a row is new."""
    connection = sqlite3.connect('file:%s?mode=ro' % path, uri=True, timeout=10)
    try:
        rows = connection.execute('SELECT lead_key, status, note, changed_at FROM lead_state').fetchall()
    finally:
        connection.close()
    return {r[0]: {'status': r[1], 'note': r[2], 'changed_at': r[3]} for r in rows}


def read_leads():
    """(desk leads, {lead key: stored enquiry}) through the installed modules."""
    os.chdir(HOME)
    if str(HOME) not in sys.path:
        sys.path.insert(0, str(HOME))
    from ua_order import host
    from ua_order.crm import detail_view
    from ua_lead_sources import Sources
    import visits
    service = host.current().service
    enquiries = {}

    class Repository:
        """The installed repository; remembers the rows that Sources reads."""
        def list_requests(self, before=None):
            rows, following = service.repository.list_requests(before=before)
            enquiries.update(('or:%d' % row['id'], row) for row in rows)
            return rows, following
    leads = Sources(Repository(), service.catalog, detail_view, visits.all_leads, datetime.timezone.utc).all()
    return leads, enquiries


def repeated(step, attempts=ATTEMPTS, pause=PAUSE_SECONDS, sleep=time.sleep):
    for attempt in range(1, attempts + 1):
        try:
            return step()
        except Exception:
            if attempt == attempts:
                raise
            sleep(pause)


def report():
    leads, enquiries = repeated(read_leads)
    states = repeated(lambda: read_states(HOME / 'crm.db'))
    return {'status': 'PASS', 'read_at': iso(time.time()),
            'leads': [public_row(lead, states.get(lead.key), enquiries.get(lead.key)) for lead in leads]}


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
        value = report()
    except Exception as error:  # the message may hold customer data: only the type leaves the server
        value = {'status': 'FAIL', 'error': type(error).__name__}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=0)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

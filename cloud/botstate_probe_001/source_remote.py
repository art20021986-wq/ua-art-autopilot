"""BOTSTATE-PROBE on the server, read-only (coordinator 25.12 after the CRM-NSCLI install broke mid-run): is the client
bot delivering — searches not yet greeted (welcomed=0) with their group linked or not, cars posted in the last 24 h,
the newest post time, linked groups. The alerts database is opened read-only (mode=ro). The report holds ids, counts,
times and the last 4 digits of group ids only (no phone, name, title or criteria). Nothing is written.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import resource
import sqlite3
import time

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def db_path():
    import sys
    if str(HOME) not in sys.path:
        sys.path.insert(0, str(HOME))
    import ua_lot_alerts as alerts
    return Path(alerts.DB)


def report(path=None):
    path = Path(path or db_path())
    value = {'status': 'PASS', 'now': stamp(time.time()), 'db_mtime': stamp(path.stat().st_mtime)}
    con = sqlite3.connect('file:%s?mode=ro' % path, uri=True, timeout=10)
    con.row_factory = sqlite3.Row
    try:
        contacts = {r['id']: dict(r) for r in con.execute('SELECT id, phone, nick, chat_id FROM contacts')}
        reqs = [dict(r) for r in con.execute('SELECT id, contact_id, created_at, welcomed FROM requests ORDER BY id')]
        value['requests'] = len(reqs)
        value['not_welcomed'] = [{'request': r['id'], 'contact': r['contact_id'], 'created_at': r['created_at'],
                                  'group_linked': bool((contacts.get(r['contact_id']) or {}).get('chat_id')),
                                  'group_tail': str((contacts.get(r['contact_id']) or {}).get('chat_id') or '')[-4:],
                                  'purchase_group': not (contacts.get(r['contact_id']) or {}).get('phone')
                                  and not (contacts.get(r['contact_id']) or {}).get('nick')}
                                 for r in reqs if not r['welcomed']]
        value['linked_groups'] = sum(1 for c in contacts.values() if c['chat_id'])
        value['group_tails'] = sorted(str(c['chat_id'])[-4:] for c in contacts.values() if c['chat_id'])
        day = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=1)).isoformat()
        value['posted_24h'] = con.execute('SELECT COUNT(*) FROM posted WHERE posted_at > ?', (day,)).fetchone()[0]
        value['posted_last'] = con.execute('SELECT MAX(posted_at) FROM posted').fetchone()[0]
        value['welcomed_total'] = sum(1 for r in reqs if r['welcomed'])
    finally:
        con.close()
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.run):
        raise SystemExit('RUN_ID')
    resource.setrlimit(resource.RLIMIT_CPU, (60, 70))
    work = HERE / 'runs' / args.run
    work.mkdir(parents=True, exist_ok=True, mode=0o700)
    receipt = work / 'receipt-probe.json'
    if receipt.exists():
        return 0
    try:
        value = report()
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

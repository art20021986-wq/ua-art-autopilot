"""NAMEPROBE read-only probe: report whether the client's card first-name is exactly «Віталій», without leaking the name.

To finalise the greeting's vocative special-case we must know whether the card first-name the bot already uses for this
client is exactly «Віталій» (then «Вітаємо, Віталію!») or some other spelling (then nominative, as-is). The client is
found in the shared base by the SHA-256 of the phone ONLY (same key as GROUPREBIND; a one-way hash already in the repo),
and the report carries NO raw name, phone, title or any other personal data — only: how many contacts matched, whether a
linked group exists, whether a search exists, and for the FIRST NAME the greeting would use: its SHA-256 (one-way, so
alternate spellings can be matched offline) and the boolean «== Віталій». The raw name never leaves the server. This is a
pure CRM read via ua_lot_alerts; no Telegram, no site/CRM/source/bot write. remote_write_count = 0.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import sys
import time

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')
# Виталик — та же SHA-256 телефона, что в GROUPREBIND (одностороннее, уже в репо). Ключ поиска, не раскрывает телефон.
PHONE_SHA256 = '94a00c6e25f3beecbf1c34cf1a044a9efdf939a23aca3de65a24ff1ee2a0747f'
VITALII = 'Віталій'  # точное украинское имя, под которое владелец утвердил вокатив «Віталію»


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _alerts():
    if str(HOME) not in sys.path:
        sys.path.insert(0, str(HOME))
    import ua_lot_alerts as alerts
    return alerts


def _first(name):
    return (str(name).split() or [''])[0]


def report(alerts=None):
    alerts = alerts or _alerts()
    value = {'status': 'PASS', 'now': stamp(time.time())}
    found = [c for c in alerts.contacts() if c.get('phone')
             and hashlib.sha256(str(c['phone']).encode()).hexdigest() == PHONE_SHA256]
    value['matches'] = len(found)
    if len(found) != 1:
        value.update(status='FAIL', error='MATCHES')
        return value
    client = found[0]
    first = _first(client.get('name'))
    value['had_group'] = bool(client.get('chat_id'))
    value['has_search'] = bool(alerts.requests(contact_id=client['id']))
    value['first_name_is_vitalii'] = (first == VITALII)
    value['first_name_sha256'] = hashlib.sha256(first.encode('utf-8')).hexdigest()
    value['first_name_len'] = len(first)
    value['first_name_cyrillic'] = bool(first) and all('Ѐ' <= ch <= 'ӿ' for ch in first)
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

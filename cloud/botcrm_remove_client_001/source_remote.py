"""BOTCRM-REMOVE-CLIENT remote worker (runs once on the server via the scheduled-task transport).

mode 'preview' : read-only «before» of clients.db (+ separate managers.db, orphan-bid count). No write.
mode 'apply'   : back up clients.db, delete exactly the one target card (+380992222002) under guards,
                 verify the rest is unchanged. Only clients.db is written; managers.db and bids.db are not.

PII-safe report (initials + last-4 digits; the target's own number, already known; set fingerprints).
Writes runs/<run>/receipt-<mode>.json atomically; idempotent (a present receipt is left as is).
"""
import argparse
import json
import os
from pathlib import Path
import re
import resource

import client_delete as cd

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')
CLIENTS_DB = HOME / 'auction_clients' / 'clients.db'
MANAGERS_DB = HOME / 'auction_clients' / 'managers.db'
BIDS_DB = HOME / 'auction_clients' / 'bids.db'


def run_mode(mode, run_id):
    if mode == 'preview':
        value = cd.preview(CLIENTS_DB, MANAGERS_DB, BIDS_DB)
        value['crm_write'] = False
        return value
    backup = HERE / 'runs' / run_id / 'clients.db.bak'
    value = cd.apply_delete(CLIENTS_DB, MANAGERS_DB, BIDS_DB, backup)
    value['crm_write'] = True
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    parser.add_argument('--mode', required=True, choices=['preview', 'apply'])
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.run):
        raise SystemExit('RUN_ID')
    resource.setrlimit(resource.RLIMIT_CPU, (120, 130))
    work = HERE / 'runs' / args.run
    work.mkdir(parents=True, exist_ok=True, mode=0o700)
    receipt = work / ('receipt-%s.json' % args.mode)
    if receipt.exists():
        return 0
    try:
        value = run_mode(args.mode, args.run)
    except Exception as error:
        value = {'status': 'FAIL', 'error': type(error).__name__ + ':' + str(error)[:120], 'remote_write_count': 0}
    value.update(run_id=args.run, mode=args.mode, safe_to_stop=True)
    value.setdefault('remote_write_count', 0)
    temporary = work / ('.receipt-%s.tmp' % args.mode)
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

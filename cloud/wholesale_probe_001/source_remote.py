"""WHOLESALE-PROBE on the server (owner 2026-11-29: «переименуй в бот CRM клиенты… оптовые клиенты»).

Read-only: every installed Python file in /home/Carix (top level and ua_* folders) that shows «Клиенты аукциона» (any
case/form) or, R2, the «Клиенты» menu buttons «Кредиты и лизинг», «Индивидуальный заказ», «Аукционы онлайн» — file hash and the matching code lines, so the rename package edits the exact live text. Code only, no data.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')
WORDS = re.compile(r'[Кк]лиент\w*\s+аукцион\w*|[Аа]укцион\w*\s+клиент\w*|Кредиты и лизинг|Индивидуальный заказ|Аукционы онлайн'
                   r'|extra_rows|co:g:|ua_finance_crm|cards_clients')  # R3: the «Клиенты» screen and its finance row
LONG_NUMBER = re.compile(r'(?<!\d)\+?\d[\d\s()-]{8,}\d(?!\d)')


def files():
    found = [p for p in HOME.glob('*.py')]
    for folder in HOME.glob('ua_*'):
        if folder.is_dir() and not folder.is_symlink():
            found += list(folder.rglob('*.py'))
    return sorted(p for p in found if p.is_file() and not p.is_symlink())


def report():
    hits = {}
    for path in files():
        data = path.read_bytes()
        if len(data) > 4 * 1024 * 1024:
            continue
        lines = data.decode('utf-8', 'replace').splitlines()
        rows = [[n + 1, LONG_NUMBER.sub('[N]', line.strip())[:220]] for n, line in enumerate(lines) if WORDS.search(line)]
        if rows:
            hits[str(path.relative_to(HOME))] = {'sha256': hashlib.sha256(data).hexdigest(), 'lines': rows[:80]}
    return {'status': 'PASS', 'files': hits}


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
        value = {'status': 'FAIL', 'error': type(error).__name__ + ':' + LONG_NUMBER.sub('[N]', str(error))[:160]}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=0)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

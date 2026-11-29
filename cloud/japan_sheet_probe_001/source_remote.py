"""Read-only probe on the server for JAPAN-SHEET-001 (owner 2026-11-29: Japanese auction sheet photo -> CRM draft card).

Reads only: the hashes of the installed CRM bot files the next package builds on, chosen function bodies from them
(every top-level definition with that name, redefinitions included) with secrets masked, the column names of the cars
table (SQLite mode=ro, no rows), whether Pillow and python-telegram-bot import here (versions) and whether the AI key
file exists (never read). Nothing is written outside this run's own receipt.
"""
import argparse
import ast
from contextlib import closing
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import sqlite3

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')
WHOLE = ('ua_new_car_bot.py', 'photo_card.py', 'ua_car_country.py', 'ua_full_access.py', 'vin_brand.py')
FUNCTIONS = {
    'ai_filter.py': ('store', 'render', 'find_by_vin', 'clean_car', 'car_fields'),
    'ai_fast_schema.py': ('car_fields', 'fast_text_data', 'clean_car', 'parsed_from_data'),
    'db.py': ('connect', 'get_card', 'get_staff', 'update_card_field', 'log_action', 'now', 'create_card', 'insert_card'),
    'cars_ui.py': ('_v165_spool_enqueue', 'edit_ask', 'is_owner', 'card_kb', 'open_card', 'card_open', 'toggle_publish',
                   'drop_wait'),
    'cars_schema.py': ('order_photos', 'stage_of'),
}
CONSTANTS = {'cars_schema.py': ('PHOTO_LIMIT', 'STAGES', 'FUELS', 'GEARBOXES', 'DRIVES', 'COLORS'),
             'ua_lot_ai.py': ('MODEL', 'VERSION', 'URL')}
GREP = {'cars_ui.py': ('car_last', '_v165_drain', 'def _v165_', 'car_open', 'price_uah', 'japan')}
LIMIT = 16000
SECRETS = (re.compile(r'\d{8,10}:[A-Za-z0-9_-]{30,}'), re.compile(r'sk-[A-Za-z0-9_-]{10,}'),
           re.compile(r'(?i)(password|passwd|token|secret|api_key)(\s*[=:]\s*)([\'"])[^\'"]{4,}\3'),
           re.compile(r'[A-Za-z0-9_+/-]{40,}'), re.compile(r'[\w.+-]+@[\w-]+\.[\w.]+'),
           re.compile(r'(?<!\d)\+?\d[\d\s()-]{9,}\d(?!\d)'))


def mask(text):
    for number, pattern in enumerate(SECRETS):
        text = pattern.sub((lambda m: m.group(1) + m.group(2) + '"[MASKED]"') if number == 2 else '[MASKED]', text)
    return text


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def info(path):
    data = path.read_bytes()
    return data, {'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data), 'mtime': stamp(path.stat().st_mtime)}


def definitions(text, names):
    tree = ast.parse(text)
    lines = text.splitlines()
    found = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in names:
            start = min([d.lineno for d in node.decorator_list] + [node.lineno])
            body = '\n'.join(lines[start - 1:node.end_lineno])
            found.setdefault(node.name, []).append({'line': start, 'source': mask(body)[:LIMIT]})
    return found


def constants(text, names):
    found = {}
    for node in ast.parse(text).body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in names:
                    found[target.id] = mask(ast.get_source_segment(text, node) or '')[:4000]
    return found


def grep(text, words):
    lines = text.splitlines()
    return {w: [[n + 1, mask(line.strip())[:220]] for n, line in enumerate(lines) if w in line][:40] for w in words}


def sources():
    value = {}
    for name in sorted(set(WHOLE) | set(FUNCTIONS) | set(CONSTANTS) | set(GREP)):
        path = HOME / name
        if not path.is_file():
            value[name] = None
            continue
        data, entry = info(path)
        text = data.decode('utf-8', 'replace')
        if name in WHOLE:
            entry['source'] = mask(text)[:LIMIT * 2]
        try:
            if name in FUNCTIONS:
                entry['functions'] = definitions(text, FUNCTIONS[name])
            if name in CONSTANTS:
                entry['constants'] = constants(text, CONSTANTS[name])
        except SyntaxError as error:
            entry['parse_error'] = str(error)[:120]
        if name in GREP:
            entry['grep'] = grep(text, GREP[name])
        value[name] = entry
    return value


def columns():
    with closing(sqlite3.connect('file:%s?mode=ro' % (HOME / 'crm.db'), uri=True, timeout=10)) as connection:
        tables = [row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
        return {table: [row[1] for row in connection.execute('PRAGMA table_info("%s")' % table)]
                for table in tables if table in ('cars', 'car_country', 'inbox', 'additional_specs', 'car_specs')}


def runtime():
    value = {'anthropic_key_file': (HOME / 'anthropic_api.txt').is_file()}
    for module in ('PIL', 'telegram'):
        try:
            value[module] = getattr(__import__(module), '__version__', 'ok')
        except Exception as error:
            value[module] = 'missing:' + type(error).__name__
    return value


def report():
    value = {'status': 'PASS', 'now': stamp(datetime.datetime.now(datetime.timezone.utc).timestamp())}
    for key, call in (('sources', sources), ('columns', columns), ('runtime', runtime)):
        try:
            value[key] = call()
        except Exception as error:
            value[key] = {'error': type(error).__name__ + ':' + mask(str(error))[:160]}
    return value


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
    except Exception as error:
        value = {'status': 'FAIL', 'error': type(error).__name__ + ':' + mask(str(error))[:160]}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=0)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

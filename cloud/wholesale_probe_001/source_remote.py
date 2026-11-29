"""WHOLESALE-PROBE on the server (owner 2026-11-29: «переименуй в бот CRM клиенты… оптовые клиенты»).

Read-only: every installed Python file in /home/Carix (top level and ua_* folders) that shows «Клиенты аукциона» (any
case/form) or, R2, the «Клиенты» menu buttons (R4: every button line of the CRM menu files) «Кредиты и лизинг», «Индивидуальный заказ», «Аукционы онлайн» — file hash and the matching code lines, so the rename package edits the exact live text. Code only, no data.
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
# R4: the CRM bot menus — every button and menu line of the files that build them, to draw the exact main menu.
MENU_FILES = {'cars_ui.py', 'team_bot.py', 'ua_menu_extra.py', 'ua_auction_clients_bot.py', 'ua_auction_clients_view.py',
              'ua_site_managers_bot.py', 'ua_crm_orders.py', 'ua_finance_crm.py', 'ua_lead_desk.py', 'ua_lead_desk_view.py',
              'ua_pay_bot.py', 'ua_home_photo_bot.py', 'ua_lot_alerts_bot.py', 'lead_bot.py'}
MENU_WORDS = re.compile(r"InlineKeyboardButton\(|callback_data|\('[^']+',\s*'[a-z_:0-9]+'\)|^\s*(HIDE|MORE|RESTORED|AFTER|HOME|"
                        r"BUTTON|CALLBACK|TITLE|LABEL)\w*\s*=|def (main_menu|with_\w+|home\w*|more_screen|menu\w*)\b")
LONG_NUMBER = re.compile(r'(?<!\d)\+?\d[\d\s()-]{8,}\d(?!\d)')


def files():
    found = [p for p in HOME.glob('*.py')]
    for folder in HOME.glob('ua_*'):
        if folder.is_dir() and not folder.is_symlink():
            found += list(folder.rglob('*.py'))
    return sorted(p for p in found if p.is_file() and not p.is_symlink())


OWNER_PHONE = '+380992222002'  # the public company number, the owner's login (AUTOSEARCH-008)
LOGINS = HOME / 'auction_clients'


def _json(path):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def _has_login(name):
    import sqlite3
    path = LOGINS / name
    if not path.exists():
        return None
    connection = sqlite3.connect('file:%s?mode=ro' % path, uri=True, timeout=5)
    try:
        return connection.execute('SELECT 1 FROM clients WHERE phone = ?', (OWNER_PHONE,)).fetchone() is not None
    finally:
        connection.close()


def owner_login():
    """R4 (owner 29.11 via the coordinator: «дай меня управляющему, и мне пароли для входа»): yes/no only — is the owner's
    number among the managing users, is his Telegram known, which logins exist. No password, hash or other person."""
    admins = _json(LOGINS / 'site_admins.json')
    telegram = _json(LOGINS / 'manager_telegram.json')
    journal = _json(LOGINS / 'manager_issue_log.json')
    return {'admin': isinstance(admins, list) and OWNER_PHONE in admins,
            'admins_count': len(admins) if isinstance(admins, list) else None,
            'telegram_known': isinstance(telegram, dict) and OWNER_PHONE in telegram,
            'manager_login': _has_login('managers.db'), 'client_login': _has_login('clients.db'),
            'issued_to_owner': [{'by': x.get('by'), 'kind': x.get('kind'), 'at': x.get('at')} for x in journal or []
                                if isinstance(x, dict) and x.get('phone') == OWNER_PHONE][:5]}


def report():
    hits = {}
    for path in files():
        data = path.read_bytes()
        if len(data) > 4 * 1024 * 1024:
            continue
        lines = data.decode('utf-8', 'replace').splitlines()
        name = str(path.relative_to(HOME))
        menu = name in MENU_FILES
        rows = [[n + 1, LONG_NUMBER.sub('[N]', line.strip())[:220]] for n, line in enumerate(lines)
                if WORDS.search(line) or (menu and MENU_WORDS.search(line))]
        if rows:
            hits[name] = {'sha256': hashlib.sha256(data).hexdigest(), 'lines': rows[:400 if menu else 80]}
    return {'status': 'PASS', 'files': hits, 'owner_login': owner_login()}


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

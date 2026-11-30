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


# R6: the CRM bot main menu exactly as the bot builds it (cars_ui.with_stats_button(team_bot.main_menu(staff))), for the
# owner, the managing administrator and a manager — button labels and callbacks only. A separate python3.10 with file
# writes disabled (RLIMIT_FSIZE 0, SIGXFSZ ignored): importing the bot modules cannot change a file. No CRM row is shown.
MENU = r"""
import json, resource, signal, sys
signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
sys.path.insert(0, sys.argv[1])
import db, team_bot, cars_ui
def flat(markup):
    return [[[b.text, b.callback_data or b.url or ''] for b in row] for row in markup.inline_keyboard]
value = {}
for name in ('ROLE_OWNER', 'ROLE_ADMIN', 'ROLE_MANAGER'):
    staff = {'role': getattr(db, name), 'user_id': 0, 'active': 1, 'name': ''}
    value[name] = flat(cars_ui.with_stats_button(team_bot.main_menu(staff)))
print(json.dumps(value, ensure_ascii=False))
"""


def main_menu():
    import subprocess
    try:
        result = subprocess.run(['python3.10', '-B', '-c', MENU, str(HOME)], capture_output=True, text=True, timeout=120,
                                check=False, cwd=str(HERE))
    except (OSError, subprocess.SubprocessError) as error:
        return {'error': type(error).__name__}
    if result.returncode != 0:
        return {'error': LONG_NUMBER.sub('[N]', result.stderr.strip()[-400:])}
    return json.loads(result.stdout.strip().splitlines()[-1])


# R7 (owner 30.11 «да»: Oleg becomes a managing user like the owner): who has full rights in the CRM (owner, managing
# administrator) and whether each one has a site manager login and a Telegram mapping — first names and yes/no only, no
# phone, id or password. A separate python3.10 with file writes disabled.
STAFF = r"""
import json, resource, signal, sqlite3, sys
signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
root = sys.argv[1]
sys.path.insert(0, root)
import db
try:
    telegram = json.load(open(root + '/auction_clients/manager_telegram.json', encoding='utf-8'))
except Exception:
    telegram = {}
by_id = {}
for phone, tg in telegram.items():
    by_id.setdefault(int(tg), []).append(phone)
connection = sqlite3.connect('file:%s/auction_clients/managers.db?mode=ro' % root, uri=True)
managers = {row[0]: row[1] for row in connection.execute('SELECT phone, name FROM clients')}
connection.close()
out = []
for role in ('ROLE_OWNER', 'ROLE_ADMIN'):
    for i in db.staff_ids_by_role(getattr(db, role)):
        staff = db.get_staff(int(i))
        row = dict(staff) if staff is not None else {}
        name = next((str(row[k]).split()[0] for k in ('name', 'first_name', 'full_name') if row.get(k)), '')
        phones = by_id.get(int(i), [])
        out.append({'role': role, 'name': name, 'active': bool(row.get('active', 1)), 'telegram_mapped': bool(phones),
                    'manager_login': any(p in managers for p in phones)})
olegs = [p for p, n in managers.items() if str(n).strip().lower().startswith('олег')]
full = set()
for role in ('ROLE_OWNER', 'ROLE_ADMIN'):
    full |= {int(i) for i in db.staff_ids_by_role(getattr(db, role))}
print(json.dumps({'full_access': out, 'site_managers_named_oleg': [
    {'telegram_mapped': p in telegram, 'telegram_is_full_access': int(telegram.get(p, 0)) in full} for p in olegs]},
    ensure_ascii=False))
"""


def staff():
    import subprocess
    try:
        result = subprocess.run(['python3.10', '-B', '-c', STAFF, str(HOME)], capture_output=True, text=True, timeout=120,
                                check=False, cwd=str(HERE))
    except (OSError, subprocess.SubprocessError) as error:
        return {'error': type(error).__name__}
    if result.returncode != 0:
        return {'error': LONG_NUMBER.sub('[N]', result.stderr.strip()[-400:])}
    return json.loads(result.stdout.strip().splitlines()[-1])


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
    return {'status': 'PASS', 'files': hits, 'owner_login': owner_login(), 'main_menu': main_menu(), 'staff': staff()}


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

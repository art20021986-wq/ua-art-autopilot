"""LOGIN-LIST on the server (owner 2026-11-29: «дай мне нормальный номер, настоящий логин»).

Reads the site-manager logins (managers.db, SQLite read-only) and sends them through the CRM bot to the people with
full rights (ua_full_access: the owner and the managing admin), each with «Ваш логин» on top. Phones go only to
Telegram, never into the receipt: it holds counts and whether each message was sent. Nothing else is read or written.
"""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import re
import resource
import sqlite3
import sys
import urllib.parse
import urllib.request

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')
SITE = 'https://www.uaart.com.ua/video/kabinet.html'
LONG_NUMBER = re.compile(r'(?<!\d)\+?\d[\d\s()-]{8,}\d(?!\d)')


def readonly(path):
    return closing(sqlite3.connect('file:%s?mode=ro' % path, uri=True, timeout=10))


def logins(path=None):
    path = path or HOME / 'auction_clients/managers.db'
    with readonly(path) as connection:
        connection.row_factory = sqlite3.Row
        rows = []
        for (table,) in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'"):
            columns = {row[1] for row in connection.execute('PRAGMA table_info("%s")' % table)}
            if {'phone', 'name', 'surname'} <= columns:
                rows += [dict(row) for row in connection.execute('SELECT * FROM "%s"' % table)]
    return rows


def shared():
    """The shared password's salt and hash as the installed join module holds them (no password here)."""
    sys.path.insert(0, str(HOME))
    import ua_site_managers_join as join
    return join.SALT, join.PASSWORD_HASH


def telegram():
    try:
        return json.loads((HOME / 'auction_clients/manager_telegram.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def diagnose(rows, clients, chat, salt_hash, phones):
    """What stands in the way of this person's login: own record, shared password, a client with the same phone."""
    own = [r for r in rows if r['phone'] in phones or r.get('created_by') == chat]
    own = [r for r in own if r['surname'] != 'UA ART'] or own
    known = sorted(set(phones) | {r['phone'] for r in own})
    return {'own': own[0] if own else None, 'phones': known,
            'shared_password': bool(own) and (bytes(own[0]['salt']), bytes(own[0]['password_hash'])) == salt_hash,
            'blocked': bool(own and own[0].get('blocked')), 'client_phones': [p for p in known if p in clients]}


def text(rows, chat, found):
    own = found['own']
    lines = ['🔑 <b>Логины «🔎 Автопошук для клієнтів»</b>']
    if own:
        lines.append('Ваш логин: <b>%s</b>' % own['phone'])
        lines.append('Общий пароль на нём: %s' % ('✅ да' if found['shared_password'] else '❌ нет — Claude исправит'))
        if found['blocked']:
            lines.append('❌ Вход заблокирован — Claude исправит.')
    for phone in found['client_phones']:
        lines.append('⚠️ Номер %s записан на сайте как клиент аукциона — с ним входит пароль клиента, не общий.' % phone)
    lines.append('')
    for r in rows:
        name = ' '.join(x for x in (r.get('name'), r.get('surname')) if x and x != 'UA ART') or '—'
        lines.append('• %s — %s%s' % (name, r['phone'], ' (заблокирован)' if r.get('blocked') else ''))
    if not own:
        lines += ['', 'Вашего входа нет в списке — отправьте этому боту свой контакт (📎 → «Контакт» → себя).']
    lines += ['', 'Пароль — общий (присылал Claude). Вход: %s → «Вход для клиентов».' % SITE]
    return '\n'.join(lines)


def send(token, chat, message):
    data = urllib.parse.urlencode({'chat_id': chat, 'text': message, 'parse_mode': 'HTML',
                                   'disable_web_page_preview': 'true'}).encode()
    with urllib.request.urlopen('https://api.telegram.org/bot%s/sendMessage' % token, data, timeout=20) as response:
        return json.loads(response.read()).get('ok') is True


def report():
    rows = logins()
    clients = {r['phone'] for r in logins(HOME / 'auction_clients/clients.db')}
    salt_hash = shared()
    mapped = telegram()
    sys.path.insert(0, str(HOME))
    import ua_full_access
    chats = ua_full_access.ids()
    token = (HOME / 'team_token.txt').read_text(encoding='utf-8').strip()
    sent = []
    for chat in chats:
        found = diagnose(rows, clients, chat, salt_hash, [p for p, i in mapped.items() if i == chat])
        flags = {'own_login_found': found['own'] is not None, 'shared_password': found['shared_password'],
                 'blocked': found['blocked'], 'phone_is_client': bool(found['client_phones']),
                 'telegram_phones': len(found['phones'])}
        try:
            sent.append(dict(flags, sent=send(token, chat, text(rows, chat, found))))
        except Exception as error:
            sent.append(dict(flags, sent=False, error=type(error).__name__))
    return {'status': 'PASS' if sent and all(s['sent'] for s in sent) else 'FAIL', 'logins': len(rows),
            'blocked': sum(1 for r in rows if r.get('blocked')), 'recipients': len(chats), 'messages': sent}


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
    if receipt.exists():  # one message set per run, never twice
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

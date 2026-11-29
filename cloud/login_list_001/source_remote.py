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


def logins():
    path = HOME / 'auction_clients/managers.db'
    with closing(sqlite3.connect('file:%s?mode=ro' % path, uri=True, timeout=10)) as connection:
        connection.row_factory = sqlite3.Row
        rows = []
        for (table,) in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'"):
            columns = {row[1] for row in connection.execute('PRAGMA table_info("%s")' % table)}
            if {'phone', 'name', 'surname'} <= columns:
                rows += [dict(row) for row in connection.execute('SELECT * FROM "%s"' % table)]
    return rows


def text(rows, chat):
    own = [r for r in rows if r.get('created_by') == chat and r['surname'] != 'UA ART']
    lines = ['🔑 <b>Логины «🔎 Автопошук для клієнтів»</b>']
    if own:
        lines.append('Ваш логин: <b>%s</b>' % own[0]['phone'])
    lines.append('')
    for r in rows:
        name = ' '.join(x for x in (r.get('name'), r.get('surname')) if x and x != 'UA ART')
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
    sys.path.insert(0, str(HOME))
    import ua_full_access
    chats = ua_full_access.ids()
    token = (HOME / 'team_token.txt').read_text(encoding='utf-8').strip()
    sent = []
    for chat in chats:
        try:
            sent.append({'own_login_found': any(r.get('created_by') == chat for r in rows),
                         'sent': send(token, chat, text(rows, chat))})
        except Exception as error:
            sent.append({'sent': False, 'error': type(error).__name__})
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

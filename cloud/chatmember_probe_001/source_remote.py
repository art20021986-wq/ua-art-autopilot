"""CHATMEMBER-PROBE on the server, read-only (coordinator 25.12: the owner's logistics greeting does not arrive).

For every contact with a group (chat_id) or a logistics group (logistics_group) in the alerts database (opened
read-only), the client bot asks Telegram only getMe, getChat and getChatMember(bot) — nothing is sent, nothing is
written. The report holds the contact id, the last 4 digits of each group id, the chat type, the bot's member status
and whether it may post. No phone, name, title or token.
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
import urllib.error
import urllib.parse
import urllib.request

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')
TOKEN_FILE = HOME / 'bot_token.txt'
READ_METHODS = ('getMe', 'getChat', 'getChatMember')


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def db_path():
    import sys
    if str(HOME) not in sys.path:
        sys.path.insert(0, str(HOME))
    import ua_lot_alerts as alerts
    return Path(alerts.DB)


def telegram(token, method, **params):
    if method not in READ_METHODS:
        raise ValueError('READ_ONLY')
    url = 'https://api.telegram.org/bot%s/%s?%s' % (token, method, urllib.parse.urlencode(params))
    failure = 'none'
    for attempt in range(3):  # the host network drops connections today; read calls are safe to repeat
        try:
            with urllib.request.urlopen(url, timeout=20) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as error:
            try:
                return json.loads(error.read())
            except Exception:
                return {'ok': False, 'error_code': error.code}
        except Exception as error:
            failure = type(error).__name__   # never str(error): the URL carries the token
            time.sleep(3 * (attempt + 1))
    return {'ok': False, 'error_code': 'NET_' + failure}


def describe_chat(call, chat_id, bot_id):
    tail = str(chat_id)[-4:]
    chat = call('getChat', chat_id=chat_id)
    item = {'tail': tail, 'exists': bool(chat.get('ok'))}
    if not chat.get('ok'):
        item['error'] = '%s %s' % (chat.get('error_code'), str(chat.get('description') or '')[:80])
        return item
    item['type'] = chat['result'].get('type')
    member = call('getChatMember', chat_id=chat_id, user_id=bot_id)
    if not member.get('ok'):
        item['member_error'] = '%s %s' % (member.get('error_code'), str(member.get('description') or '')[:80])
        return item
    m = member['result']
    status = m.get('status')
    item['bot_status'] = status
    perms = chat['result'].get('permissions') or {}
    if status == 'administrator' or status == 'creator':
        item['can_post'] = True
    elif status == 'restricted':
        item['can_post'] = bool(m.get('can_send_messages'))
    elif status == 'member':
        item['can_post'] = perms.get('can_send_messages', True) is not False
    else:
        item['can_post'] = False
    return item


def report(path=None, call=None):
    path = Path(path or db_path())
    if call is None:
        token = TOKEN_FILE.read_text().strip()
        call = lambda method, **params: telegram(token, method, **params)  # noqa: E731
    value = {'status': 'PASS', 'now': stamp(time.time())}
    me = call('getMe')
    if not me.get('ok'):
        return {'status': 'FAIL', 'error': 'getMe %s' % me.get('error_code')}
    bot_id = me['result']['id']
    value['bot_username'] = me['result'].get('username')
    con = sqlite3.connect('file:%s?mode=ro' % path, uri=True, timeout=10)
    con.row_factory = sqlite3.Row
    try:
        columns = {r[1] for r in con.execute('PRAGMA table_info(contacts)')}
        group_col = 'logistics_group' if 'logistics_group' in columns else 'NULL'
        rows = [dict(r) for r in con.execute('SELECT id, chat_id, %s AS logistics_group FROM contacts' % group_col)]
    finally:
        con.close()
    value['contacts'] = []
    for row in rows:
        if not row['chat_id'] and not row['logistics_group']:
            continue
        entry = {'contact': row['id']}
        for key in ('chat_id', 'logistics_group'):
            if row[key]:
                entry[key] = describe_chat(call, row[key], bot_id)
        value['contacts'].append(entry)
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
        value = {'status': 'FAIL', 'error': type(error).__name__}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=0)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

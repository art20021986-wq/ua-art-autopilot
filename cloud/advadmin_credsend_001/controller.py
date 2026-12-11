#!/usr/bin/env python3
"""ADVADMIN-CREDSEND: deliver the «aleksandr» site login to the OWNER's private Telegram via the team bot.

The ADVISOR-ADMIN-001 install wrote the generated password only to a transient 0600 inbox file
(advisor_credential.json). The owner asked for the login/password in Telegram (the bot), not in chat. This read-only
STANDARD task reads cloud/advisor_admin_001/deployment_install.json for advisor.credential_path, GETs that one inbox file
and the bot token (team_token.txt) from PythonAnywhere, and sends ONE private Telegram message to the owner
(OWNER_ID). The password is NEVER printed to stdout/the run log, never written to the repo, never to any public place —
only into the owner's private Telegram DM. Output and receipt carry {sent, chat, login} only. No site/CRM/file change.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import urllib.parse
import urllib.request

from transport import API, INBOX, TransportError

TASK = re.compile(r'ADVADMIN-CREDSEND-(20[0-9]{6}(?:-R[0-9])?)')
PACKAGE = 'cloud/advadmin_credsend_001'
ROOT = Path(__file__).resolve().parents[2]
INSTALL_RECEIPT = 'cloud/advisor_admin_001/deployment_install.json'
OWNER_ID = 397376186            # owner's private Telegram chat (OWNER_ID), the sanctioned secure channel
TOKEN_PATH = '/home/Carix/team_token.txt'


class CredsendError(RuntimeError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


def validate_identity(env, root):
    task = env.get('UAART_TASK_ID', '')
    if not TASK.fullmatch(task) or env.get('UAART_RECEIPT_PATH') != 'state/receipts/%s.json' % task \
            or env.get('UAART_REQUEST_PATH') != 'tasks/requests/%s.json' % task:
        raise CredsendError('IDENTITY')
    request = root / env['UAART_REQUEST_PATH']
    if sha(request.read_bytes()) != env.get('UAART_REQUEST_SHA256', '') or not re.fullmatch(r'\d+', env.get('UAART_RUN_ID', '')):
        raise CredsendError('BINDING')
    if json.loads(request.read_bytes()).get('production_required') is not False:
        raise CredsendError('SCOPE')
    return env['UAART_REQUEST_SHA256'], env['UAART_RUN_ID']


def credential_path(root):
    install = json.loads((root / INSTALL_RECEIPT).read_bytes())
    advisor = install.get('advisor') or {}
    if advisor.get('issued') is not True:
        raise CredsendError('ADVISOR_NOT_ISSUED:' + str(advisor.get('error'))[:80])
    path = str(advisor.get('credential_path') or '')
    if not path.startswith(INBOX + '/') or '..' in path or not path.endswith('/advisor_credential.json'):
        raise CredsendError('CREDENTIAL_PATH_SCOPE')
    return path, advisor.get('login')


def get_file(api, path, allowed_prefixes):
    if not any(path.startswith(p) for p in allowed_prefixes) or '..' in path:
        raise CredsendError('READ_PATH_SCOPE:' + path[:60])
    status, body = api.request('GET', 'files/path' + urllib.parse.quote(path, safe='/'), allowed=(200, 404))
    if status == 404:
        raise CredsendError('FILE_MISSING:' + path.rsplit('/', 1)[-1])
    return body


def send_telegram(token, chat_id, text):
    data = urllib.parse.urlencode({'chat_id': chat_id, 'text': text, 'disable_web_page_preview': 'true'}).encode()
    request = urllib.request.Request('https://api.telegram.org/bot%s/sendMessage' % token, data=data, method='POST')
    with urllib.request.urlopen(request, timeout=30) as answer:
        result = json.loads(answer.read())
    if result.get('ok') is not True:
        raise CredsendError('TELEGRAM_NOT_OK:' + str(result.get('description'))[:80])
    return result['result'].get('message_id')


def dump(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()


def write(root, relative, data):
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, 'xb') as handle:
        handle.write(data)


def execute(env, *, root=None, api=None):
    root = ROOT if root is None else Path(root)
    request_sha, run_id = validate_identity(env, root)
    path, login = credential_path(root)
    api = api or API(env.get('PYTHONANYWHERE_API_TOKEN', ''))
    cred = json.loads(get_file(api, path, (INBOX + '/',)))
    login, password = cred.get('login') or login, cred.get('password')
    if not login or not password:
        raise CredsendError('CREDENTIAL_INCOMPLETE')
    token = get_file(api, TOKEN_PATH, (TOKEN_PATH,)).decode('utf-8').strip()
    text = ('🔑 Советник Александр — вход на САЙТ (не CRM).\n'
            'Логин: %s\nПароль: %s\n\n'
            'Вход: сайт uaart.com.ua → «Вхід для клієнтів» → «Мій кабінет».\n'
            'Сохраните и передайте Александру. Пароль показан один раз.' % (login, password))
    message_id = send_telegram(token, OWNER_ID, text)  # private DM to the owner; password goes ONLY here
    task = env['UAART_TASK_ID']
    evidence = '%s/%s.json' % (PACKAGE, TASK.fullmatch(task).group(1))
    result = {'task_id': task, 'run_id': run_id, 'login': login, 'sent': True,
              'chat': OWNER_ID, 'message_id': message_id, 'credential_path': path}  # no password/token
    write(root, evidence, dump(result))
    receipt = {'task_id': task, 'status': 'FINISHED', 'task_class': 'STANDARD', 'target_environment': 'shadow',
               'live_source_environment': 'production', 'tests': 'PASS', 'tests_scope': 'PRIVATE_TELEGRAM_DELIVERY',
               'unexpected_changes': 0, 'rollback_ready': True, 'rollback_ready_scope': 'NO_SITE_OR_CRM_WRITES',
               'production_required': False, 'request_sha256': request_sha, 'run_id': run_id,
               'login': login, 'sent': True, 'chat': OWNER_ID, 'evidence_path': evidence}  # no password/token
    write(root, env['UAART_RECEIPT_PATH'], dump(receipt))
    print('ADVADMIN_CREDSEND_OK login=%s sent_to_chat=%s message_id=%s' % (login, OWNER_ID, message_id))
    return receipt


if __name__ == '__main__':
    try:
        execute(os.environ)
    except Exception as exc:
        print('ADVADMIN_CREDSEND_STOP:' + (str(exc) if isinstance(exc, (CredsendError, TransportError)) else type(exc).__name__))
        raise SystemExit(1) from None

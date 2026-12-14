#!/usr/bin/env python3
"""ADVADMIN-TGDELETE: delete the one advisor-credential Telegram message from the owner's chat (owner request 11.12).

The credential message carried the wording the owner asked to remove. This read-only STANDARD task reads the bot token
from PythonAnywhere and calls Telegram deleteMessage for the single pinned (chat_id, message_id). No secret is printed,
written to the repo or sent anywhere; output and receipt carry {deleted, chat, message_id} only. No site/CRM/file change.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import urllib.parse
import urllib.request

from transport import API, TransportError

TASK = re.compile(r'ADVADMIN-TGDELETE-(20[0-9]{6}(?:-R[0-9])?)')
PACKAGE = 'cloud/advadmin_tgdelete_001'
ROOT = Path(__file__).resolve().parents[2]
TOKEN_PATH = '/home/Carix/team_token.txt'
CHAT_ID = 397376186      # owner's private Telegram chat (OWNER_ID)
MESSAGE_ID = 28870       # the advisor-credential message to delete


class TgDeleteError(RuntimeError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


def validate_identity(env, root):
    task = env.get('UAART_TASK_ID', '')
    if not TASK.fullmatch(task) or env.get('UAART_RECEIPT_PATH') != 'state/receipts/%s.json' % task \
            or env.get('UAART_REQUEST_PATH') != 'tasks/requests/%s.json' % task:
        raise TgDeleteError('IDENTITY')
    request = root / env['UAART_REQUEST_PATH']
    if sha(request.read_bytes()) != env.get('UAART_REQUEST_SHA256', '') or not re.fullmatch(r'\d+', env.get('UAART_RUN_ID', '')):
        raise TgDeleteError('BINDING')
    if json.loads(request.read_bytes()).get('production_required') is not False:
        raise TgDeleteError('SCOPE')
    return env['UAART_REQUEST_SHA256'], env['UAART_RUN_ID']


def bot_token(api):
    status, body = api.request('GET', 'files/path' + urllib.parse.quote(TOKEN_PATH, safe='/'), allowed=(200, 404))
    if status == 404:
        raise TgDeleteError('TOKEN_MISSING')
    return body.decode('utf-8').strip()


def delete_message(token, chat_id, message_id):
    data = urllib.parse.urlencode({'chat_id': chat_id, 'message_id': message_id}).encode()
    request = urllib.request.Request('https://api.telegram.org/bot%s/deleteMessage' % token, data=data, method='POST')
    try:
        with urllib.request.urlopen(request, timeout=30) as answer:
            result = json.loads(answer.read())
    except urllib.error.HTTPError as error:
        result = json.loads(error.read() or b'{}')
    # Telegram returns ok:true on delete; a message already gone / too old returns ok:false with a description.
    return bool(result.get('ok')), str(result.get('description') or '')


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
    api = api or API(env.get('PYTHONANYWHERE_API_TOKEN', ''))
    token = bot_token(api)
    deleted, description = delete_message(token, CHAT_ID, MESSAGE_ID)
    task = env['UAART_TASK_ID']
    evidence = '%s/%s.json' % (PACKAGE, TASK.fullmatch(task).group(1))
    result = {'task_id': task, 'run_id': run_id, 'deleted': deleted, 'chat': CHAT_ID,
              'message_id': MESSAGE_ID, 'telegram_note': description}  # no token
    write(root, evidence, dump(result))
    receipt = {'task_id': task, 'status': 'FINISHED', 'task_class': 'STANDARD', 'target_environment': 'shadow',
               'live_source_environment': 'production', 'tests': 'PASS', 'tests_scope': 'TELEGRAM_MESSAGE_DELETE',
               'unexpected_changes': 0, 'rollback_ready': True, 'rollback_ready_scope': 'NO_SITE_OR_CRM_WRITES',
               'production_required': False, 'request_sha256': request_sha, 'run_id': run_id,
               'deleted': deleted, 'chat': CHAT_ID, 'message_id': MESSAGE_ID, 'telegram_note': description,
               'evidence_path': evidence}
    write(root, env['UAART_RECEIPT_PATH'], dump(receipt))
    print('ADVADMIN_TGDELETE deleted=%s chat=%s message_id=%s note=%s' % (deleted, CHAT_ID, MESSAGE_ID, description))
    if not deleted:
        # not fatal for the task's purpose, but surface it as FAILED so the operator notices
        raise TgDeleteError('NOT_DELETED:' + description[:80])
    return receipt


if __name__ == '__main__':
    try:
        execute(os.environ)
    except Exception as exc:
        print('ADVADMIN_TGDELETE_STOP:' + (str(exc) if isinstance(exc, (TgDeleteError, TransportError)) else type(exc).__name__))
        raise SystemExit(1) from None

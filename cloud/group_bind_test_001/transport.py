"""Bounded PythonAnywhere transport for the BINDTEST read-only text probe via a one-shot scheduled task.

Same proven read-only mechanism as BOTSCHED (uploads the package, runs source_remote once on the server, reads back its
receipt), triggered through the PythonAnywhere schedule/ API so it does not compete for the account's limited always-on
slots. The scheduled task is created at the next clear minute, polled for its receipt, then deleted. No writes, no
Telegram; the bot's own always-on task (266084) is never touched.
"""
import datetime
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import shlex
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile

BASE = 'https://www.pythonanywhere.com/api/v0/user/Carix/'
INBOX = '/home/Carix/autopilot_inbox/cloud/task_068_ferry_vin'
BOT_ID = 266084  # the CRM bot: never touched here
HERE = Path(__file__).resolve().parent


class TransportError(RuntimeError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


class API:
    def __init__(self, token):
        if not token:
            raise TransportError('TOKEN_UNAVAILABLE')
        self.token = token

    def request(self, method, endpoint, data=None, content_type=None, allowed=(200,), idempotent=False):
        # retryable = GET, or an explicitly idempotent call (upload has a read-back; restart just re-restarts). A
        # non-idempotent POST (schedule/) is never retried, so a transient timeout can't create a duplicate task.
        retryable = method == 'GET' or idempotent
        headers = {'Authorization': 'Token '+self.token}
        if content_type:
            headers['Content-Type'] = content_type
        for attempt in range(3):
            request = urllib.request.Request(BASE+endpoint, data=data, headers=headers, method=method)
            try:
                with urllib.request.urlopen(request, timeout=40) as response:
                    status, body = response.status, response.read(12*1024*1024+1)
            except urllib.error.HTTPError as error:
                status, body = error.code, error.read(4096)
            except (urllib.error.URLError, TimeoutError) as error:
                if not retryable or attempt == 2:
                    raise TransportError('NETWORK_'+type(error).__name__) from error
                time.sleep(2**attempt)
                continue
            if len(body) > 12*1024*1024:
                raise TransportError('RESPONSE_SIZE')
            if status in allowed:
                return status, body
            if not retryable or status not in (500, 502, 503, 504) or attempt == 2:
                raise TransportError('HTTP_'+str(status))
            time.sleep(2**attempt)

    def json(self, method, endpoint, fields=None, allowed=(200,)):
        data = urllib.parse.urlencode(fields).encode() if fields is not None else None
        _, body = self.request(method, endpoint, data, 'application/x-www-form-urlencoded', allowed)
        return json.loads(body or b'{}')

    def file(self, path, missing=False):
        if not str(path).startswith(INBOX+'/') or '..' in PurePosixPath(path).parts:
            raise TransportError('INBOX_SCOPE')
        status, content = self.request('GET', 'files/path'+urllib.parse.quote(path, safe='/'), allowed=(200, 404))
        if status == 404:
            if missing:
                return None
            raise TransportError('FILE_MISSING')
        return content

    def upload(self, path, payload):
        if not str(path).startswith(INBOX+'/') or '..' in PurePosixPath(path).parts:
            raise TransportError('INBOX_SCOPE')
        boundary = '----bindtest-'+uuid.uuid4().hex
        content = ('--'+boundary+'\r\nContent-Disposition: form-data; name="content"; filename="'+PurePosixPath(path).name+'"\r\nContent-Type: application/octet-stream\r\n\r\n').encode()+payload+('\r\n--'+boundary+'--\r\n').encode()
        self.request('POST', 'files/path'+urllib.parse.quote(path, safe='/'), content,
                     'multipart/form-data; boundary='+boundary, (200, 201), idempotent=True)
        if self.file(path) != payload:
            raise TransportError('UPLOAD_READBACK')

    def run(self, mode, run_id, bundle_sha, now=None):
        if mode != 'probe' or not re.fullmatch(r'[0-9]+', run_id):
            raise TransportError('RUN_IDENTITY')
        if not re.fullmatch(r'[0-9a-f]{64}', bundle_sha):
            raise TransportError('RUN_HASH')
        receipt = INBOX+'/bindtest-'+bundle_sha+'/runs/'+run_id+'/receipt-'+mode+'.json'
        prior = self.file(receipt, missing=True)
        if prior:
            return json.loads(prior)
        args = ['python3.10', INBOX+'/bindtest_bootstrap.py', '--bundle', bundle_sha, '--run', run_id]
        now = now or datetime.datetime.now(datetime.timezone.utc)
        minute = (now.minute + 2) % 60   # fire at the next clear minute
        task = self.json('POST', 'schedule/', {'command': shlex.join(args), 'enabled': 'true',
                         'interval': 'hourly', 'minute': minute, 'description': 'BINDTEST '+mode+' '+run_id},
                         (200, 201, 202))
        task_id = task.get('id')
        if type(task_id) is not int or task_id == BOT_ID:
            raise TransportError('SCHEDULE_IDENTITY')
        try:
            deadline = time.monotonic()+780
            while time.monotonic() < deadline:
                raw = self.file(receipt, missing=True)
                if raw:
                    value = json.loads(raw)
                    if value.get('run_id') != run_id or value.get('mode') != mode or value.get('safe_to_stop') is not True:
                        raise TransportError('REMOTE_RECEIPT_BINDING')
                    return value
                time.sleep(5)
            raise TransportError('SCHEDULE_PENDING_'+str(task_id))
        finally:
            self.request('DELETE', 'schedule/%d/' % task_id, allowed=(200, 202, 204, 404))


def upload_package(api):
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(HERE.iterdir()):
            if path.is_file() and path.suffix in ('.py', '.sql'):
                entry = zipfile.ZipInfo(path.name, date_time=(2026, 1, 1, 0, 0, 0))
                entry.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(entry, path.read_bytes())
    payload = output.getvalue()
    digest = sha(payload)
    api.upload(INBOX+'/bindtest-'+digest+'.zip', payload)
    api.upload(INBOX+'/bindtest_bootstrap.py', (HERE/'bootstrap.py').read_bytes())
    return digest

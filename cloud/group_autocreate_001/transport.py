"""Bounded PythonAnywhere transport for the auto group creator.

Uploads the single self-contained creator.py to a STABLE host path, and either:
- runs it ONCE in a throwaway scheduled task (read back its receipt, then delete the task) — used for the dry-run
  preview and the first real proof; or
- installs it as a PERMANENT hourly scheduled task (idempotent: an earlier copy with our description is removed first),
  so from then on the host creates every new client's group by itself. Scheduled tasks do not use the account's limited
  always-on slots, and the client bot's always-on task (266084) is never touched.
"""
import datetime
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shlex
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = 'https://www.pythonanywhere.com/api/v0/user/Carix/'
INBOX = '/home/Carix/autopilot_inbox/cloud/task_068_ferry_vin'
HOST_SCRIPT = INBOX + '/uaart_autocreate.py'
BOT_ID = 266084  # the client bot always-on task: never touched here
PERMANENT_DESC = 'UAART autocreate hourly'   # marker to find/replace our permanent task idempotently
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
        retryable = method == 'GET' or idempotent
        headers = {'Authorization': 'Token ' + self.token}
        if content_type:
            headers['Content-Type'] = content_type
        for attempt in range(3):
            request = urllib.request.Request(BASE + endpoint, data=data, headers=headers, method=method)
            try:
                with urllib.request.urlopen(request, timeout=40) as response:
                    status, body = response.status, response.read(12 * 1024 * 1024 + 1)
            except urllib.error.HTTPError as error:
                status, body = error.code, error.read(4096)
            except (urllib.error.URLError, TimeoutError) as error:
                if not retryable or attempt == 2:
                    raise TransportError('NETWORK_' + type(error).__name__) from error
                time.sleep(2 ** attempt)
                continue
            if len(body) > 12 * 1024 * 1024:
                raise TransportError('RESPONSE_SIZE')
            if status in allowed:
                return status, body
            if not retryable or status not in (500, 502, 503, 504) or attempt == 2:
                raise TransportError('HTTP_' + str(status))
            time.sleep(2 ** attempt)

    def json(self, method, endpoint, fields=None, allowed=(200,)):
        data = urllib.parse.urlencode(fields).encode() if fields is not None else None
        _, body = self.request(method, endpoint, data, 'application/x-www-form-urlencoded', allowed)
        return json.loads(body or b'{}')

    def file(self, path, missing=False):
        if not str(path).startswith(INBOX + '/') or '..' in PurePosixPath(path).parts:
            raise TransportError('INBOX_SCOPE')
        status, content = self.request('GET', 'files/path' + urllib.parse.quote(path, safe='/'), allowed=(200, 404))
        if status == 404:
            if missing:
                return None
            raise TransportError('FILE_MISSING')
        return content

    def upload(self, path, payload):
        if not str(path).startswith(INBOX + '/') or '..' in PurePosixPath(path).parts:
            raise TransportError('INBOX_SCOPE')
        boundary = '----autocreate-' + sha(payload)[:16]
        content = ('--' + boundary + '\r\nContent-Disposition: form-data; name="content"; filename="' +
                   PurePosixPath(path).name + '"\r\nContent-Type: application/octet-stream\r\n\r\n').encode() + \
            payload + ('\r\n--' + boundary + '--\r\n').encode()
        self.request('POST', 'files/path' + urllib.parse.quote(path, safe='/'), content,
                     'multipart/form-data; boundary=' + boundary, (200, 201), idempotent=True)
        if self.file(path) != payload:
            raise TransportError('UPLOAD_READBACK')


def upload_creator(api):
    payload = (HERE / 'creator.py').read_bytes()
    api.upload(HOST_SCRIPT, payload)
    return sha(payload)


def _schedule_command(mode, run_id=None):
    args = ['python3.10', HOST_SCRIPT, '--mode', mode]
    if run_id:
        args += ['--run', run_id]
    return shlex.join(args)


def run_oneshot(api, mode, run_id, now=None):
    """Create a throwaway hourly task that runs creator.py once with --run, poll its receipt, then delete the task."""
    if mode not in ('dryrun', 'real', 'diag', 'adopt') or not re.fullmatch(r'[0-9]+', run_id):
        raise TransportError('RUN_IDENTITY')
    receipt = INBOX + '/runs/' + run_id + '/receipt-probe.json'
    prior = api.file(receipt, missing=True)
    if prior:
        return json.loads(prior)
    now = now or datetime.datetime.now(datetime.timezone.utc)
    task = api.json('POST', 'schedule/', {'command': _schedule_command(mode, run_id), 'enabled': 'true',
                    'interval': 'hourly', 'minute': (now.minute + 2) % 60,
                    'description': 'UAART autocreate ' + mode + ' ' + run_id}, (200, 201, 202))
    task_id = task.get('id')
    if type(task_id) is not int or task_id == BOT_ID:
        raise TransportError('SCHEDULE_IDENTITY')
    try:
        deadline = time.monotonic() + 780
        while time.monotonic() < deadline:
            raw = api.file(receipt, missing=True)
            if raw:
                value = json.loads(raw)
                if value.get('run_id') != run_id or value.get('safe_to_stop') is not True:
                    raise TransportError('REMOTE_RECEIPT_BINDING')
                return value
            time.sleep(5)
        raise TransportError('SCHEDULE_PENDING_' + str(task_id))
    finally:
        api.request('DELETE', 'schedule/%d/' % task_id, allowed=(200, 202, 204, 404))


def _our_permanent_tasks(api):
    tasks = api.json('GET', 'schedule/')
    rows = tasks if isinstance(tasks, list) else tasks.get('results', [])
    return [t for t in rows if isinstance(t, dict) and t.get('description') == PERMANENT_DESC
            and t.get('id') != BOT_ID]


def install_permanent(api, now=None):
    """Install (idempotently) the PERMANENT hourly task that runs the real creator. Returns its task id."""
    for old in _our_permanent_tasks(api):            # remove any earlier copy so the command/schedule stays current
        api.request('DELETE', 'schedule/%d/' % old['id'], allowed=(200, 202, 204, 404))
    now = now or datetime.datetime.now(datetime.timezone.utc)
    task = api.json('POST', 'schedule/', {'command': _schedule_command('real'), 'enabled': 'true',
                    'interval': 'hourly', 'minute': (now.minute + 3) % 60, 'description': PERMANENT_DESC},
                    (200, 201, 202))
    task_id = task.get('id')
    if type(task_id) is not int or task_id == BOT_ID:
        raise TransportError('PERMANENT_IDENTITY')
    return task_id


def uninstall_permanent(api):
    removed = []
    for old in _our_permanent_tasks(api):
        api.request('DELETE', 'schedule/%d/' % old['id'], allowed=(200, 202, 204, 404))
        removed.append(old['id'])
    return removed


LOOP_SECONDS = 300    # gentle cadence: scan every 5 min (anti-flood); creation is further rate-limited in creator.run


def _alwayson_ours(api):
    tasks = api.json('GET', 'always_on/')
    rows = tasks if isinstance(tasks, list) else tasks.get('results', [])
    return [t for t in rows if isinstance(t, dict) and HOST_SCRIPT in (t.get('command') or '')]


def install_alwayson(api, seconds=LOOP_SECONDS):
    """Install the creator as an ALWAYS-ON task that loops every `seconds` — so a client gets a group within ~a minute
    of registering. Idempotent (replaces our earlier copy). Returns a result dict; installed=False (e.g. no free slot)
    lets the caller fall back to the hourly scheduled task."""
    command = shlex.join(['python3.10', HOST_SCRIPT, '--loop', str(seconds)])
    for old in _alwayson_ours(api):
        api.request('DELETE', 'always_on/%d/' % old['id'], allowed=(200, 202, 204, 404))
    try:
        task = api.json('POST', 'always_on/', {'command': command, 'enabled': 'true',
                        'description': PERMANENT_DESC}, (200, 201, 202))
    except TransportError as error:
        return {'installed': False, 'error': str(error)}       # usually no free always-on slot
    task_id = task.get('id')
    if type(task_id) is not int:
        return {'installed': False, 'error': 'NO_ID'}
    return {'installed': True, 'alwayson_id': task_id, 'status': task.get('status'), 'loop_seconds': seconds}


def uninstall_alwayson(api):
    removed = []
    for old in _alwayson_ours(api):
        api.request('DELETE', 'always_on/%d/' % old['id'], allowed=(200, 202, 204, 404))
        removed.append(old['id'])
    return removed

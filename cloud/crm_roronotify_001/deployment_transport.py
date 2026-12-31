"""Bounded PythonAnywhere transport for the CRM-MONEY deployment only.

Uploads the package to a private inbox, runs the remote phase (file apply/restore + integrity checks) via a one-shot
worker task, and reads the receipt back. A unique inbox and staging prefix keep it clear of every other package's inbox.

Always-on quota (single slot held by the live bot): the controller — not the worker — pauses and resumes the live bot
(266084, start_safe.py) via set_bot. For the install/rollback apply the controller pauses the bot FIRST (freeing the
slot), then spawns the worker as a one-shot always-on task (fast=True) for an immediate start, then — only after the
worker is despawned — resumes the bot, so neither the worker spawn nor the resume ever exceeds the quota. preview,
backup and verify do not pause the bot, so they spawn the worker as a scheduled task (fast=False), leaving the bot's
slot untouched. The worker itself never touches the bot's always-on task.
"""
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
INBOX = '/home/Carix/autopilot_inbox/cloud/crm_roronotify_001'
BOT_ID = 266084
BOT_COMMAND = 'python3.10 /home/Carix/start_safe.py'
PREFIX = 'rsay'
HERE = Path(__file__).resolve().parent


class TransportError(RuntimeError):
    pass


def canonical(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n').encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


class API:
    def __init__(self, token):
        if not token:
            raise TransportError('TOKEN_UNAVAILABLE')
        self.token = token

    def request(self, method, endpoint, data=None, content_type=None, allowed=(200,)):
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
                if method != 'GET' or attempt == 2:
                    raise TransportError('NETWORK_' + type(error).__name__) from error
                time.sleep(2 ** attempt)
                continue
            if len(body) > 12 * 1024 * 1024:
                raise TransportError('RESPONSE_SIZE')
            if status in allowed:
                return status, body
            if method != 'GET' or status not in (500, 502, 503, 504) or attempt == 2:
                detail = re.sub(r'[^\w .,:;()/\'"-]', '?', body[:120].decode('utf-8', 'replace'))
                raise TransportError('HTTP_' + str(status) + (':' + detail if detail else ''))
            time.sleep(2 ** attempt)

    def json(self, method, endpoint, fields=None, allowed=(200,)):
        data = urllib.parse.urlencode(fields).encode() if fields is not None else None
        _, body = self.request(method, endpoint, data, 'application/x-www-form-urlencoded', allowed)
        return json.loads(body or b'{}')

    @staticmethod
    def _transient(error):
        """A PythonAnywhere-side wobble that is safe to retry: a network timeout (NETWORK_*) or a 5xx gateway error (the
        always-on management API intermittently answers 500 by wrapping a ReadTimeout to its own backend, 10.0.5.4:8000).
        A single one of these on a non-idempotent POST/PATCH is what stranded the live bot across three install runs."""
        text = str(error)
        return text.startswith('NETWORK_') or text[:8] in ('HTTP_500', 'HTTP_502', 'HTTP_503', 'HTTP_504')

    def _created_task(self, endpoint, command):
        """After a transient error on a create POST, the task may already exist (the write landed but the response was
        lost). Return the id of a task on this endpoint whose command is EXACTLY this one — never the live bot — so a
        retry adopts it instead of creating a second task into the account's single always-on slot. None if not yet."""
        for task in self.json('GET', endpoint):
            trigger_id = task.get('id')
            if trigger_id == BOT_ID or type(trigger_id) is not int:
                continue
            if (task.get('command') or '') == command:
                return trigger_id
        return None

    def bot(self):
        value = self.json('GET', 'always_on/%d/' % BOT_ID)
        if value.get('id') != BOT_ID or value.get('command') != BOT_COMMAND:
            raise TransportError('BOT_IDENTITY')
        return value

    def set_bot(self, enabled):
        observed = self.bot()
        if observed.get('enabled') is not enabled:
            for attempt in range(6):
                try:
                    self.json('PATCH', 'always_on/%d/' % BOT_ID, {'enabled': str(enabled).lower()})
                    break
                except TransportError as error:
                    # 409 'Stopping' (a just-paused task still transitioning) and transient 5xx/timeout are both safe to
                    # retry: the PATCH only (re)asserts the target enabled flag. Re-read first (it may already have taken
                    # effect), then back off and retry, bounded — instead of stranding the bot, as a lone 409 did in R1.
                    if attempt == 5 or not (self._transient(error) or str(error).startswith('HTTP_409')):
                        raise
                    if self.bot().get('enabled') is enabled:
                        break
                    time.sleep(min(30, 3 * 2 ** attempt))
        deadline = time.monotonic() + (480 if enabled else 120)
        while time.monotonic() < deadline:
            value = self.bot()
            state = str(value.get('state', '')).lower()
            if value.get('enabled') is enabled and (state == 'running' if enabled else state != 'running'):
                return {'id': BOT_ID, 'enabled': enabled, 'state': state}
            time.sleep(3)
        raise TransportError('BOT_STATE_TIMEOUT')

    def reload_webapp(self):
        """The web app imports ua_logistics_web.py; a reload makes it mount the patched staff gate. The reload POST is
        idempotent, so a transient network error is retried with backoff (a single POST timeout must not strand a
        finished install, which is what bit an earlier logistics release)."""
        last = None
        for attempt in range(4):
            try:
                self.request('POST', 'webapps/www.uaart.com.ua/reload/', b'', allowed=(200,))
                return
            except TransportError as error:
                if not str(error).startswith('NETWORK_'):
                    raise
                last = error
                time.sleep(min(8, 2 ** attempt))
        raise last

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
        boundary = '----' + PREFIX + '-' + uuid.uuid4().hex
        content = ('--' + boundary + '\r\nContent-Disposition: form-data; name="content"; filename="'
                   + PurePosixPath(path).name + '"\r\nContent-Type: application/octet-stream\r\n\r\n').encode() \
            + payload + ('\r\n--' + boundary + '--\r\n').encode()
        self.request('POST', 'files/path' + urllib.parse.quote(path, safe='/'), content,
                     'multipart/form-data; boundary=' + boundary, (200, 201))
        if self.file(path) != payload:
            raise TransportError('UPLOAD_READBACK')

    def spawn(self, command, description, always_on=False):
        """Create the remote task that runs the bootstrap once. Two spawn kinds, chosen by the caller:

        always_on=True (install/rollback only): a one-shot ALWAYS-ON task, which starts immediately. This is safe ONLY
        because the controller has ALREADY paused the live bot (BOT_ID) before calling, freeing the account's single
        always-on slot; the controller resumes the bot only AFTER this worker is despawned, so neither the spawn nor the
        resume ever exceeds the always-on quota. An immediate start is required for the apply: a scheduled task's
        unpredictable PythonAnywhere start latency otherwise times the apply out (REMOTE_PENDING_TRIGGER).

        always_on=False (preview/backup/verify): a one-shot SCHEDULED task, which does not count against the always-on
        quota, so the live bot keeps its slot untouched for those read-only/non-pausing phases.

        Returns (kind, trigger_id); despawn targets the matching endpoint. One-shot: the bootstrap deletes its own task
        on exit and the controller despawns it as a backstop."""
        if always_on:
            endpoint, kind = 'always_on/', 'always_on'
            fields = {'command': command, 'description': description, 'enabled': 'true'}
        else:
            endpoint, kind = 'schedule/', 'schedule'
            run_at = time.gmtime(time.time() + 120)
            fields = {'command': command, 'description': description, 'enabled': 'true',
                      'interval': 'daily', 'hour': run_at.tm_hour, 'minute': run_at.tm_min}
        created = urllib.parse.urlencode(fields).encode()
        # A transient PA 5xx/timeout on the create POST must NOT abort a CRITICAL apply (that stranded the bot in R1-R3).
        # The POST is not retried blindly — a lost response may still have created the task — so each retry first adopts
        # an already-created task with this exact command, else re-POSTs, bounded with backoff.
        last = None
        for attempt in range(5):
            if attempt:
                adopted = self._created_task(endpoint, command)
                if adopted is not None:
                    return kind, adopted
            try:
                _, body = self.request('POST', endpoint, created,
                                       'application/x-www-form-urlencoded', (200, 201, 202))
                trigger_id = (json.loads(body or b'{}')).get('id')
                if type(trigger_id) is not int:
                    raise TransportError('TRIGGER_IDENTITY')
                return kind, trigger_id
            except TransportError as error:
                if not self._transient(error) or attempt == 4:
                    adopted = self._created_task(endpoint, command)
                    if adopted is not None:
                        return kind, adopted
                    raise
                last = error
                time.sleep(min(30, 3 * 2 ** attempt))
        raise last

    def despawn(self, kind, trigger_id):
        endpoint = 'always_on' if kind == 'always_on' else 'schedule'
        self.request('DELETE', '%s/%d/' % (endpoint, trigger_id), allowed=(200, 202, 204, 404))

    def find_orphans(self, run_id):
        """Find any leftover worker task for THIS run of THIS package on either endpoint. A worker orphaned by a killed
        controller (it never got despawned) still holds the account's single always-on slot and would block both the bot
        resume and the next worker's spawn (HTTP_403). Matched STRICTLY: the command must reference this package's
        bootstrap AND carry exactly '--run <run_id> --mode ' (so other packages, other runs and unrelated tasks are left
        untouched). The live bot (BOT_ID) is NEVER matched — an explicit guard skips it even if a command somehow looked
        like a worker. Returns [(kind, trigger_id), ...]."""
        marker = INBOX + '/' + PREFIX + '_bootstrap.py'
        anchor = '--run ' + run_id + ' --mode '
        found = []
        for kind, endpoint in (('always_on', 'always_on/'), ('schedule', 'schedule/')):
            for task in self.json('GET', endpoint):
                trigger_id = task.get('id')
                if trigger_id == BOT_ID or type(trigger_id) is not int:
                    continue  # never touch the live bot, belt-and-suspenders
                command = task.get('command') or ''
                if marker in command and anchor in command:
                    found.append((kind, trigger_id))
        return found

    def run(self, mode, run_id, bundle_sha, plan_sha='', backup_sha='', fast=False):
        if mode not in {'preview', 'backup', 'install', 'verify', 'rollback'} or not re.fullmatch(r'[0-9]+', run_id):
            raise TransportError('RUN_IDENTITY')
        for value in (bundle_sha, plan_sha, backup_sha):
            if value and not re.fullmatch(r'[0-9a-f]{64}', value):
                raise TransportError('RUN_HASH')
        receipt = INBOX + '/' + PREFIX + '-' + bundle_sha + '/runs/' + run_id + '/receipt-' + mode + '.json'
        prior = self.file(receipt, missing=True)
        if prior:
            return json.loads(prior)
        args = ['python3.10', INBOX + '/' + PREFIX + '_bootstrap.py', '--bundle', bundle_sha,
                '--run', run_id, '--mode', mode, '--plan', plan_sha, '--backup', backup_sha]
        # Clear any orphaned worker for this run BEFORE spawning, so the new worker never lands in an occupied always-on
        # slot. find_orphans/despawn raise on a listing or delete failure, so run() fails loud rather than spawn blindly
        # into a possibly-occupied slot (never a silent continue). Idempotent: on a clean run there is nothing to clear.
        for orphan_kind, orphan_id in self.find_orphans(run_id):
            self.despawn(orphan_kind, orphan_id)
        kind, trigger_id = self.spawn(shlex.join(args), 'crm money ' + mode + ' ' + run_id, always_on=fast)
        base = 1600 if mode in ('install', 'rollback') else 780
        # A scheduled task carries an extra start-latency grace; an always-on worker starts immediately.
        deadline = time.monotonic() + (base if kind == 'always_on' else base + 300)
        try:
            while time.monotonic() < deadline:
                raw = self.file(receipt, missing=True)
                if raw:
                    value = json.loads(raw)
                    if value.get('run_id') != run_id or value.get('mode') != mode or value.get('safe_to_stop') is not True:
                        raise TransportError('REMOTE_RECEIPT_BINDING')
                    self.despawn(kind, trigger_id)
                    return value
                time.sleep(4)
        except TransportError:
            # Never leave the worker task behind: an orphaned always-on worker would hold the slot the controller
            # needs free to resume the bot. Despawn, then re-raise the binding error.
            self.despawn(kind, trigger_id)
            raise
        # Timed out with no receipt: always despawn (an orphaned always-on worker would block the bot resume).
        self.despawn(kind, trigger_id)
        raise TransportError('REMOTE_PENDING_TRIGGER_' + kind + '_' + str(trigger_id))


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
    api.upload(INBOX + '/' + PREFIX + '-' + digest + '.zip', payload)
    api.upload(INBOX + '/' + PREFIX + '_bootstrap.py', (HERE / 'deployment_bootstrap.py').read_bytes())
    return digest

"""Bounded PythonAnywhere transport for the CRM-REMOVE-MANAGER-001 deployment only."""
import datetime
import hashlib
import io
import json
import os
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
INBOX = '/home/Carix/autopilot_inbox/cloud/crm_deststage_001'
BOT_ID = 266084
BOT_COMMAND = 'python3.10 /home/Carix/start_safe.py'
HERE = Path(__file__).resolve().parent


class TransportError(RuntimeError):
    pass


def canonical(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))+'\n').encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


class API:
    def __init__(self, token):
        if not token:
            raise TransportError('TOKEN_UNAVAILABLE')
        self.token = token

    def request(self, method, endpoint, data=None, content_type=None, allowed=(200,)):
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
                if method != 'GET' or attempt == 2:
                    raise TransportError('NETWORK_'+type(error).__name__) from error
                time.sleep(2**attempt)
                continue
            if len(body) > 12*1024*1024:
                raise TransportError('RESPONSE_SIZE')
            if status in allowed:
                return status, body
            if method != 'GET' or status not in (500, 502, 503, 504) or attempt == 2:
                detail = re.sub(r'[^\w .,:;()/\'"-]', '?', body[:120].decode('utf-8', 'replace'))
                raise TransportError('HTTP_'+str(status)+(':'+detail if detail else ''))
            time.sleep(2**attempt)

    def json(self, method, endpoint, fields=None, allowed=(200,)):
        data = urllib.parse.urlencode(fields).encode() if fields is not None else None
        _, body = self.request(method, endpoint, data, 'application/x-www-form-urlencoded', allowed)
        return json.loads(body or b'{}')

    @staticmethod
    def _transient(error):
        """A PythonAnywhere-side wobble safe to retry: a network timeout (NETWORK_*) or a 5xx gateway error (the always-on
        API intermittently answers 500 by wrapping a ReadTimeout to its own backend). A single one on a non-idempotent
        create POST is what stranded the live bot across the roronotify R1-R3 install runs."""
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
        # Poll-and-retry: a PATCH issued while the task is mid-'stopping' is refused with HTTP_409 ("Cannot modify a task
        # while it is in 'Stopping' state"). Rather than fail the resume (which would leave the bot paused), wait for the
        # task to leave 'stopping' and re-issue the PATCH until the target state is confirmed.
        deadline = time.monotonic()+480  # both ways: an always-on task can take minutes to stop (USA-PAGE fell on 120 s)
        transient = ('Stopping', 'HTTP_500', 'HTTP_502', 'HTTP_503', 'HTTP_504', 'NETWORK_')
        while time.monotonic() < deadline:
            try:
                value = self.bot()
            except TransportError as error:
                if not any(flag in str(error) for flag in transient):
                    raise  # BOT_IDENTITY and other real faults must surface, never be retried away
                time.sleep(3)  # a transient PA-API read error: re-poll rather than abandon the bot
                continue
            state = str(value.get('state', '')).lower()
            if value.get('enabled') is enabled and (state == 'running' if enabled else state != 'running'):
                return {'id': BOT_ID, 'enabled': enabled, 'state': state}
            if value.get('enabled') is not enabled and state != 'stopping':
                try:
                    self.json('PATCH', 'always_on/%d/' % BOT_ID, {'enabled': str(enabled).lower()})
                except TransportError as error:
                    # 'stopping' (409) and transient PA-API errors (500/502/503/504/network) are retried on the next poll;
                    # anything else is a real fault and is raised.
                    if not any(flag in str(error) for flag in transient):
                        raise
            time.sleep(3)
        raise TransportError('BOT_STATE_TIMEOUT')

    def reload_webapp(self):
        """The web app imports the order package; a reload makes it use the installed files."""
        self.request('POST', 'webapps/www.uaart.com.ua/reload/', b'', allowed=(200,))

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
        boundary = '----stageopen-'+uuid.uuid4().hex
        content = ('--'+boundary+'\r\nContent-Disposition: form-data; name="content"; filename="'+PurePosixPath(path).name+'"\r\nContent-Type: application/octet-stream\r\n\r\n').encode()+payload+('\r\n--'+boundary+'--\r\n').encode()
        self.request('POST', 'files/path'+urllib.parse.quote(path, safe='/'), content,
                     'multipart/form-data; boundary='+boundary, (200, 201))
        if self.file(path) != payload:
            raise TransportError('UPLOAD_READBACK')

    def spawn(self, command, description, always_on=False):
        """Create the one-shot worker task. always_on=True (install/rollback, used only after the controller has paused
        the live bot to free the account's single always-on slot) starts immediately — a scheduled task's PythonAnywhere
        start latency otherwise times the apply out. always_on=False (preview/backup/verify) uses a scheduled task that
        does not touch the bot's slot. Returns (kind, trigger_id); despawn targets the matching endpoint."""
        if always_on:
            endpoint, kind = 'always_on/', 'always_on'
            fields = {'command': command, 'description': description, 'enabled': 'true'}
        else:
            run_at = time.gmtime(time.time()+120)
            endpoint, kind = 'schedule/', 'schedule'
            fields = {'command': command, 'description': description, 'enabled': 'true',
                      'interval': 'daily', 'hour': run_at.tm_hour, 'minute': run_at.tm_min}
        # A transient PA 5xx/timeout on the create POST must NOT abort a CRITICAL apply (it stranded the bot in roronotify
        # R1-R3). The POST is not retried blindly — a lost response may still have created the task — so each retry first
        # adopts an already-created task with this exact command, else re-POSTs, bounded with backoff.
        last = None
        for attempt in range(5):
            if attempt:
                adopted = self._created_task(endpoint, command)
                if adopted is not None:
                    return kind, adopted
            try:
                trigger = self.json('POST', endpoint, fields, (200, 201, 202))
                trigger_id = trigger.get('id')
                if type(trigger_id) is not int or trigger_id == BOT_ID:
                    raise TransportError('TRIGGER_IDENTITY')
                return kind, trigger_id
            except TransportError as error:
                if not self._transient(error) or attempt == 4:
                    adopted = self._created_task(endpoint, command)
                    if adopted is not None:
                        return kind, adopted
                    raise
                last = error
                time.sleep(min(30, 3*2**attempt))
        raise last

    def despawn(self, kind, trigger_id):
        endpoint = 'always_on' if kind == 'always_on' else 'schedule'
        self.request('DELETE', '%s/%d/' % (endpoint, trigger_id), allowed=(200, 202, 204, 404))

    def sweep_deploy_orphans(self):
        """Remove stale always-on DEPLOYMENT WORKERS left by controllers that died before despawning (they occupy the
        account's always-on task limit and block the controller-owned bot pause). Only always-on tasks whose command runs
        a package worker under '/autopilot_inbox/cloud/' are removed; the live bot (BOT_ID) and every non-deployment task
        (e.g. start_safe.py, the connection monitor) are never candidates. Returns the removed trigger ids."""
        removed = []
        for task in self.json('GET', 'always_on/'):
            trigger_id = task.get('id')
            if trigger_id == BOT_ID or type(trigger_id) is not int:
                continue
            command = task.get('command') or ''
            if '/autopilot_inbox/cloud/' in command:
                self.request('DELETE', 'always_on/%d/' % trigger_id, allowed=(200, 202, 204, 404))
                removed.append(trigger_id)
        return removed

    def find_orphans(self, run_id):
        """Any leftover worker of THIS run of THIS package on either endpoint — the command must reference this
        package's bootstrap AND carry exactly '--run <run_id> --mode '. A worker orphaned by a killed controller holds
        the single always-on slot and would block both the bot resume and the next spawn. The live bot (BOT_ID) is never
        a candidate (explicit guard). Returns [(kind, trigger_id), ...]."""
        marker = INBOX+'/rorosay_bootstrap.py'
        anchor = '--run '+run_id+' --mode '
        found = []
        for kind, endpoint in (('always_on', 'always_on/'), ('schedule', 'schedule/')):
            for task in self.json('GET', endpoint):
                trigger_id = task.get('id')
                if trigger_id == BOT_ID or type(trigger_id) is not int:
                    continue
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
        receipt = INBOX+'/rorosay-'+bundle_sha+'/runs/'+run_id+'/receipt-'+mode+'.json'
        prior = self.file(receipt, missing=True)
        if prior:
            return json.loads(prior)
        args = ['python3.10', INBOX+'/rorosay_bootstrap.py', '--bundle', bundle_sha,
                '--run', run_id, '--mode', mode, '--plan', plan_sha, '--backup', backup_sha]
        # Clear any orphaned worker for this run BEFORE spawning (a killed controller could have left one holding the
        # slot). find_orphans/despawn raise on failure, so run() fails loud rather than spawn into an occupied slot.
        for orphan_kind, orphan_id in self.find_orphans(run_id):
            self.despawn(orphan_kind, orphan_id)
        kind, trigger_id = self.spawn(shlex.join(args), 'quick lead '+mode+' '+run_id, always_on=fast)
        if kind == 'always_on':
            # Diagnostic: PA executes a created always-on task only when a slot is free. List the account's always-on
            # tasks so a failed preview shows exactly what occupies the slot (never the token). Read-only, no behaviour
            # change — the bot (BOT_ID) and every legitimate task are left untouched.
            try:
                inventory = self.json('GET', 'always_on/')
                print('ALWAYS_ON_INVENTORY (%d tasks) after spawning worker %s:' % (len(inventory), trigger_id))
                for task in inventory:
                    print('  id=%s enabled=%s state=%s command=%r' % (
                        task.get('id'), task.get('enabled'), task.get('state'), (task.get('command') or '')[:110]))
            except Exception as error:  # diagnostics must never break the run
                print('ALWAYS_ON_INVENTORY_FAILED: %r' % error)
        # install/rollback: Telethon + bot pause budget (HOME-BLOCKS: 1500 s); a scheduled task adds a start-latency grace.
        base = 1500 if mode in ('install', 'rollback') else 780
        if mode == 'preview' and kind == 'always_on':
            # No bot pause: the preview worker takes a free slot (only free once the monitor 270984 is disabled). If the
            # slot is free PA starts it within a couple of minutes; if it is held the worker stays 'Starting'. 600 s is
            # enough for a genuinely-provisioning worker and fails fast (with the always-on inventory) when the slot is full.
            deadline = time.monotonic()+600
        else:
            deadline = time.monotonic()+(base if kind == 'always_on' else base+300)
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
            self.despawn(kind, trigger_id)
            raise
        # Timed out: always despawn (an orphaned always-on worker would block the bot resume).
        self.despawn(kind, trigger_id)
        # Diagnose the timeout: the worker writes a liveness marker the instant PA executes it, so its presence tells
        # "the worker ran but produced no receipt" apart from "PA never executed the spawned task".
        started = self.file(INBOX+'/worker-live-'+run_id+'.flag', missing=True)
        if started:
            error_log = self.file(INBOX+'/worker-error-'+run_id+'.txt', missing=True)
            if error_log:
                print('WORKER_ERROR_LOG:\n'+error_log.decode('utf-8', 'replace'))
            diagnosis = 'WORKER_RAN_NO_RECEIPT'
        else:
            diagnosis = 'PA_NEVER_RAN_WORKER'
        raise TransportError('REMOTE_PENDING_TRIGGER_'+kind+'_'+str(trigger_id)+'_'+diagnosis)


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
    api.upload(INBOX+'/rorosay-'+digest+'.zip', payload)
    api.upload(INBOX+'/rorosay_bootstrap.py', (HERE/'deployment_bootstrap.py').read_bytes())
    return digest

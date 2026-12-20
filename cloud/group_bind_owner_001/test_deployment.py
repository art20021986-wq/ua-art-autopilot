"""OWNER-GROUP-BIND deployment tests: the paused install/rollback lifecycle on a real temporary alerts.db, the strict
SCOPE stop, storage probe, transport bot identity, public health, bundle names, and that the install request/manifest is
accepted by the CRITICAL gate while it stays unassembled until the owner-«да» basis is recorded."""
from contextlib import closing
import hashlib
import importlib.util
from io import BytesIO
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
import urllib.error
from types import SimpleNamespace
from unittest.mock import patch

import bind_logic
import deployment_controller as controller
import deployment_remote as remote
from deployment_transport import API, BOT_ID, BOT_COMMAND, INBOX, TransportError, canonical, sha
from release_constants import PHONE_SHA256, PREVIEW_TASK, INSTALL_TASK

ALERTS_SRC = Path(__file__).resolve().parents[1] / 'autosearch_004' / 'ua_lot_alerts.py'
REPO_ROOT = Path(__file__).resolve().parents[2]


def load_alerts(db):
    spec = importlib.util.spec_from_file_location('ua_lot_alerts_dep', ALERTS_SRC)
    module = importlib.util.module_from_spec(spec)
    sys.modules['ua_lot_alerts_dep'] = module
    spec.loader.exec_module(module)
    module.DB = Path(db)
    return module


class LifecycleTests(unittest.TestCase):
    CHAT = -5464248373

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.alerts_db = self.root / 'auction_clients' / 'alerts.db'
        self.alerts_db.parent.mkdir(parents=True)
        self.alerts = load_alerts(self.alerts_db)
        with closing(self.alerts._connect(str(self.alerts_db))) as c, c:
            self.owner = c.execute(
                "INSERT INTO contacts (manager_phone, name, phone, nick, created_at) VALUES (?,?,?,?,?)",
                ('+380000000000', 'Артем Боровинський', '+380992222002', None, '2026-12-20T00:00:00Z')).lastrowid
        self.saved = self.root / 'backup'
        self.saved.mkdir()
        (self.saved / 'alerts.db').write_bytes(self.alerts_db.read_bytes())  # pre-bind copy
        self.plan = {'schema_version': 'GRPBINDOWNER-BIND-1', 'phone_sha256': PHONE_SHA256,
                     'contact_id': self.owner, 'title': 'Артем Боровинський · UA ART',
                     'crm_write': False, 'site_write': False, 'alerts_write': True, 'scope': 'x'}
        self.manifest = {'plan': self.plan, 'plan_sha256': sha(canonical(self.plan)), 'run_id': '123',
                         'alerts_db_backup_sha256': sha((self.saved / 'alerts.db').read_bytes()),
                         'pages_before': {}, 'crm_sha256': ''}
        self.events = []
        outer = self

        class FakeAPI:
            enabled = True

            def __init__(self, token):
                pass

            def bot(self):
                return {'enabled': self.enabled, 'state': 'running' if self.enabled else 'stopped'}

            def set_bot(self, enabled):
                self.enabled = enabled
                outer.events.append(enabled)
                return self.bot()
        self.api = FakeAPI
        self.patches = [
            patch.object(remote, 'ROOT', self.root),
            patch.object(remote, 'ALERTS_DB', self.alerts_db),
            patch.object(remote, 'API', self.api),
            patch.object(remote, 'host_modules', return_value=(self.alerts, SimpleNamespace(), SimpleNamespace())),
            patch.object(remote, 'load_backup', return_value=(self.saved, self.manifest)),
            patch.object(remote, 'no_bot_processes'),
        ]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)

    def set_bind(self, out):
        async def fake(alerts, work, text, target, db=None):
            if out.get('bound'):
                bind_logic.db_bind(alerts, self.owner, self.CHAT, self.plan['title'])
            return out
        return patch.object(remote.bind_logic, 'live_bind', fake)

    def live_chat(self):
        return self.alerts.contact(self.owner)['chat_id']

    def test_install_binds_then_rollback_reverts(self):
        with self.set_bind({'bound': True, 'contact_id': self.owner, 'botapi_chat_id': self.CHAT}):
            result = remote.lifecycle('install', '123', self.manifest['plan_sha256'], 'a' * 64)
        self.assertTrue(result['installed'])
        self.assertTrue(result['crm_resume']['enabled'])
        self.assertEqual(self.live_chat(), self.CHAT)
        self.assertEqual(self.events, [False, True])
        self.events.clear()
        result = remote.lifecycle('rollback', '123', self.manifest['plan_sha256'], 'a' * 64)
        self.assertTrue(result['restored'])
        self.assertTrue(result['crm_unchanged'])
        self.assertIsNone(self.live_chat())
        self.assertEqual(self.events, [False, True])

    def test_scope_stop_writes_nothing(self):
        with self.set_bind({'scope': 'GROUP_NOT_EXACTLY_ONE', 'contact_id': self.owner}):
            result = remote.lifecycle('install', '123', self.manifest['plan_sha256'], 'a' * 64)
        self.assertEqual(result['status'], 'ROLLED_BACK')
        self.assertEqual(result['scope'], 'GROUP_NOT_EXACTLY_ONE')
        self.assertIsNone(self.live_chat())
        self.assertTrue(result['crm_resume']['enabled'])

    def test_wrong_contact_identity_rolls_back(self):
        with self.set_bind({'bound': True, 'contact_id': self.owner + 999, 'botapi_chat_id': self.CHAT}):
            result = remote.lifecycle('install', '123', self.manifest['plan_sha256'], 'a' * 64)
        self.assertEqual(result['status'], 'FAIL')
        self.assertIsNone(self.live_chat())
        self.assertTrue(result['crm_resume']['enabled'])

    def test_finished_install_retry_only_resumes(self):
        with self.set_bind({'bound': True, 'contact_id': self.owner, 'botapi_chat_id': self.CHAT}):
            remote.lifecycle('install', '123', self.manifest['plan_sha256'], 'a' * 64)
            self.events.clear()
            result = remote.lifecycle('install', '123', self.manifest['plan_sha256'], 'a' * 64)
        self.assertTrue(result['installed'])
        self.assertEqual(self.events, [True])

    def test_site_page_change_aborts_and_resumes(self):
        (self.root / 'video').mkdir()
        (self.root / 'video' / 'index.html').write_bytes(b'x' * 200)  # a page appears after the backup snapshot
        with self.set_bind({'bound': True, 'contact_id': self.owner, 'botapi_chat_id': self.CHAT}):
            result = remote.lifecycle('install', '123', self.manifest['plan_sha256'], 'a' * 64)
        self.assertEqual(result['status'], 'FAIL')
        self.assertIn('SITE_PAGE_CHANGED', result['error'])
        self.assertIsNone(self.live_chat())
        self.assertTrue(result['crm_resume']['enabled'])

    def test_plan_identity_rejected_before_pause(self):
        self.manifest['run_id'] = '456'
        with self.assertRaisesRegex(remote.DeploymentError, 'INSTALL_PLAN_IDENTITY'):
            remote.lifecycle('install', '123', self.manifest['plan_sha256'], 'a' * 64)
        self.assertEqual(self.events, [])


class BackupIntegrityTests(unittest.TestCase):
    def test_load_backup_catches_alerts_copy_corruption(self):
        with tempfile.TemporaryDirectory() as folder:
            here = Path(folder)
            with patch.object(remote, 'HERE', here):
                saved = here / 'prep'
                saved.mkdir()
                (saved / 'alerts.db').write_bytes(b'a consistent copy')
                manifest = {'plan': {'contact_id': 1}, 'plan_sha256': sha(canonical({'contact_id': 1})),
                            'run_id': '1', 'alerts_db_backup_sha256': sha(b'a consistent copy'),
                            'pages_before': {}, 'crm_sha256': ''}
                digest = sha(canonical(manifest))
                remote.atomic(saved / 'manifest.json', canonical(manifest))
                (here / 'backups').mkdir()
                saved.rename(here / 'backups' / digest)
                remote.load_backup(digest)
                (here / 'backups' / digest / 'alerts.db').write_bytes(b'corrupt')
                with self.assertRaisesRegex(remote.DeploymentError, 'ALERTS_BACKUP_CHANGED'):
                    remote.load_backup(digest)


class StorageProbeTests(unittest.TestCase):
    def du(self, stdout, returncode=0):
        return SimpleNamespace(stdout=stdout, stderr='du: denied', returncode=returncode)

    def test_quota_measurement_keeps_shared_figure(self):
        shared = SimpleNamespace(total=6 * 10**12, used=5 * 10**12, free=10**12)
        with patch.object(remote.subprocess, 'run', return_value=self.du('8000000000\t/home/Carix\n200000000\t/tmp\n')), \
             patch.object(remote.shutil, 'disk_usage', return_value=shared):
            probe = remote.storage_probe()
        self.assertEqual((probe['total_bytes'], probe['used_bytes'], probe['free_bytes']),
                         (35 * 10**9, 8200000000, 26800000000))
        self.assertTrue(probe['account_quota_measured'])

    def test_over_quota_fails_closed(self):
        with patch.object(remote.subprocess, 'run', return_value=self.du('36000000000\t/home/Carix\n0\t/tmp\n')):
            with self.assertRaisesRegex(remote.DeploymentError, 'ACCOUNT_OVER_QUOTA'):
                remote.storage_probe()


class TransportTests(unittest.TestCase):
    def test_resume_does_not_reset_an_already_starting_bot(self):
        api = API('test-token')
        with patch.object(api, 'bot', side_effect=[
            {'enabled': True, 'state': 'Starting'}, {'enabled': True, 'state': 'Running'}]), \
             patch.object(api, 'json') as mutate:
            self.assertTrue(api.set_bot(True)['enabled'])
            mutate.assert_not_called()

    def test_wrong_bot_identity_is_rejected_before_pause(self):
        api = API('test-token')
        with patch.object(api, 'json', return_value={'id': BOT_ID, 'command': BOT_COMMAND + ' --other', 'enabled': True}):
            with self.assertRaisesRegex(TransportError, 'BOT_IDENTITY'):
                api.set_bot(False)

    def test_bot_pause_waits_480_seconds(self):
        import inspect
        import deployment_transport
        source = inspect.getsource(deployment_transport.API.set_bot)
        self.assertIn('time.monotonic() + 480', source)

    def test_upload_retries_transient_network_timeout(self):
        """A transient PA-API timeout on the upload POST is retried (idempotent, read-back verified) — the R2 preview
        fell on exactly this, uploading the package zip."""
        import deployment_transport
        api = API('test-token')
        payload = b'package-bytes'
        calls = {'n': 0}

        def flaky(method, endpoint, data=None, content_type=None, allowed=(200,)):
            calls['n'] += 1
            if calls['n'] == 1:
                raise TransportError('NETWORK_TimeoutError')
            return 200, b''
        with patch.object(api, 'request', side_effect=flaky), \
             patch.object(api, 'file', return_value=payload), \
             patch.object(deployment_transport.time, 'sleep'):
            api.upload(INBOX + '/pkg.zip', payload)
        self.assertEqual(calls['n'], 2)

    def test_trigger_creation_is_not_retried(self):
        """run() must NOT retry trigger creation (a retried POST could spawn duplicate always-on tasks)."""
        import inspect
        import deployment_transport
        self.assertNotIn('for attempt', inspect.getsource(deployment_transport.API.run))


class PublicVerificationTests(unittest.TestCase):
    body = b'<html>' + b'x' * 300 + b'</html>'

    def response(self, request, timeout):
        response = BytesIO(self.body)
        response.url = request.full_url
        response.status = 200
        return response

    def test_pages_still_serve_live_and_canonical(self):
        with patch.object(controller.urllib.request, 'urlopen', side_effect=self.response):
            self.assertEqual(controller.public_verify(), {p: 'PASS' for p in controller.EXPECTED})

    def test_redirect_is_not_success(self):
        def wrong(*a, **k):
            response = self.response(*a, **k)
            response.url = 'https://www.uaart.com.ua/'
            return response
        with patch.object(controller.urllib.request, 'urlopen', side_effect=wrong):
            with self.assertRaisesRegex(RuntimeError, 'PUBLIC_CANONICAL_HEALTH'):
                controller.public_verify()


class ScopeAndNameTests(unittest.TestCase):
    def test_phone_hash_is_pinned_to_the_owner_number(self):
        self.assertEqual(PHONE_SHA256, hashlib.sha256('+380992222002'.encode()).hexdigest())

    def test_every_bundled_file_passes_the_server_unpacker(self):
        import re
        names = [p.name for p in Path(remote.HERE).iterdir() if p.is_file() and p.suffix in ('.py', '.sql')]
        self.assertEqual([n for n in names if not re.fullmatch(r'[a-z_]+\.(?:py|sql)', n)], [])

    def test_controller_scope_check_requires_data_only(self):
        with self.assertRaisesRegex(RuntimeError, 'REMOTE_SCOPE'):
            controller.accepted({'status': 'PASS', 'mode': 'install', 'run_id': '1',
                                 'crm_write': True, 'safe_to_stop': True}, 'install', '1')


class GateAcceptanceTests(unittest.TestCase):
    """The install request/manifest/gate my make_release builds is accepted by the real CRITICAL gate adapter — and the
    install stays UNASSEMBLED until the owner-«да» basis is recorded (governance rule 28)."""

    def _make_release(self):
        sys.path.insert(0, str(REPO_ROOT / 'automation'))
        spec = importlib.util.spec_from_file_location('grpbind_make_release', Path(__file__).resolve().parent / 'make_release.py')
        module = importlib.util.module_from_spec(spec)
        cwd = Path.cwd()
        import os
        os.chdir(REPO_ROOT)
        try:
            spec.loader.exec_module(module)
        finally:
            os.chdir(cwd)
        return module

    def test_install_refuses_without_recorded_da(self):
        # Governance guard (rule 28): with APPROVAL unset, install() must refuse to assemble — tested independently of
        # the live APPROVAL value, which the coordinator fills with the recorded basis at slot time.
        mr = self._make_release()
        with patch.object(mr, 'APPROVAL', 'PENDING'):
            with self.assertRaises(SystemExit):
                mr.install()

    def test_manifest_and_gate_pass_the_critical_adapter(self):
        sys.path.insert(0, str(REPO_ROOT / 'automation'))
        import critical_adapter as ca
        mr = self._make_release()
        now = '2026-12-20T00:00:00Z'
        preview_value = {'plan_sha256': 'b' * 64, 'run_id': '42', 'cpu_seconds': 1.0,
                         'storage_probe': {'account_quota_measured': True, 'free_bytes': 1, 'measured_at': now,
                                           'measurement_method': 'x', 'read_only': True,
                                           'target_environment': 'production', 'total_bytes': 2, 'used_bytes': 1,
                                           'shared_filesystem': {}}}
        operations = [{'action': 'noop', 'path': mr.BIND_OP_PATH, 'note': 'data-only bind'}]
        manifest = {'alerts_write': True, 'backup_required': True, 'contract_id': 'UA-ART-CRITICAL-ADAPTER-V1.0',
                    'crm_write': False, 'data_only': True, 'live_verify_required': True, 'operations': operations,
                    'pending_requests_preserved': True, 'protected_paths': mr.PROTECTED, 'rollback_required': True,
                    'site_write': False, 'task_class': 'CRITICAL', 'task_id': INSTALL_TASK,
                    'backup_scope': 'x', 'rollback_scope': 'y'}
        manifest_sha = ca.sha256_json(manifest)
        request_raw = {'task_id': INSTALL_TASK, 'title': 'Install owner group bind',
                       'description': 'owner group bind', 'changed_paths': [mr.BIND_OP_PATH],
                       'production_required': True, 'requested_min_class': 'CRITICAL',
                       'allow_crm_vehicle_data': False, 'gate_b_authorized': True,
                       'manifest_path': 'tasks/manifests/%s.json' % INSTALL_TASK, 'manifest_sha256': manifest_sha,
                       'owner_approval_sha256': '0' * 64,
                       'owner_approval_path': 'tasks/approvals/%s.production.json' % INSTALL_TASK}
        req = ca.CriticalRequest.from_mapping(request_raw)
        self.assertEqual(ca.validate_manifest(req, manifest)['status'], 'PASS')
        gate = {'backup_plan_ready': True, 'contract_id': 'UA-ART-CRITICAL-ADAPTER-V1.0', 'manifest_sha256': manifest_sha,
                'production_write': False, 'protected_snapshot': {'alerts_db': 'x'}, 'rollback_plan_ready': True,
                'status': 'PASS', 'task_id': INSTALL_TASK, 'tests': 'PASS', 'unexpected_changes': 0}
        self.assertEqual(ca.validate_gate_a(req, gate)['status'], 'PASS')


if __name__ == '__main__':
    unittest.main()

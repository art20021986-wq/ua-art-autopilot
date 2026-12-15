"""Recovery rehearsal against temporary files and a temporary CRM database."""
import json
from contextlib import nullcontext
from io import BytesIO
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse
from unittest.mock import patch
from types import SimpleNamespace

import deployment_controller as controller
import deployment_remote as remote
from deployment_transport import canonical, sha
from deployment_transport import API, BOT_ID, BOT_COMMAND, TransportError


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.saved = self.root/'backup'
        self.saved.mkdir()
        self.root_patch = patch.object(remote, 'ROOT', self.root)
        self.root_patch.start()
        self.addCleanup(self.root_patch.stop)
        with sqlite3.connect(self.root/'crm.db') as connection:
            connection.execute('CREATE TABLE cars(id INTEGER PRIMARY KEY, status TEXT, vin TEXT, price INTEGER)')
            connection.execute("INSERT INTO cars VALUES(1,'archive','VIN-PRESERVED',12345)")
        (self.root/'protected.html').write_bytes(b'original photos and VIN')
        self.plan = {'files': {}, 'protected': {'protected.html': sha(b'original photos and VIN')},
                     'crm_sha256': remote.row_digest(remote.crm_rows()), 'counts': {'all': 0}}
        for name, before, after in [('new_module.py', None, b'policy'),
                                    ('db.py', b'original', b'candidate')]:
            self.plan['files'][name] = {'before': sha(before) if before else None,
                                       'after': sha(after), 'mode': 0o644}
            if before:
                remote.atomic(self.root/name, before)
                remote.atomic(self.saved/'before'/name, before)
            remote.atomic(self.saved/'after'/name, after)
        self.plan_sha = sha(canonical(self.plan))
        self.manifest = {'plan': self.plan, 'plan_sha256': self.plan_sha, 'run_id':'123'}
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

    def lifecycle(self, mode):
        with patch.object(remote, 'API', self.api), \
             patch.object(remote, 'load_backup', return_value=(self.saved, self.manifest)), \
             patch.object(remote, 'writer_exclusion', side_effect=nullcontext), \
             patch.object(remote, 'no_bot_processes'):
            return remote.lifecycle(mode, '123', self.plan_sha, 'a'*64)

    def test_install_and_real_file_rollback(self):
        result = self.lifecycle('install')
        self.assertTrue(result['installed'])
        remote.verify_files(self.plan, True)
        result = self.lifecycle('rollback')
        self.assertTrue(result['restored'])
        self.assertTrue(result['crm_unchanged'])
        remote.verify_files(self.plan, False)
        self.assertEqual(self.events, [False, True, False, True])

    def test_interrupted_install_restores_and_resumes(self):
        remote.atomic(self.root/'new_module.py', b'policy')
        remote.atomic(self.saved/'journal-install.json', canonical({
            'stage': 'APPLYING', 'mode': 'install', 'backup_sha256': 'a'*64}))
        result = self.lifecycle('install')
        self.assertEqual(result['status'], 'FAIL')
        self.assertTrue(result['restored'])
        self.assertTrue(result['crm_resume']['enabled'])
        remote.verify_files(self.plan, False)

    def test_finished_install_retry_only_resumes(self):
        self.lifecycle('install')
        self.events.clear()
        result = self.lifecycle('install')
        self.assertTrue(result['installed'])
        self.assertEqual(self.events, [True])
        remote.verify_files(self.plan, True)

    def test_drift_before_install_resumes_without_changes(self):
        (self.root/'db.py').write_bytes(b'other editor')
        result = self.lifecycle('install')
        self.assertEqual(result['status'], 'FAIL')
        self.assertEqual((self.root/'db.py').read_bytes(), b'other editor')
        self.assertFalse((self.root/'new_module.py').exists())
        self.assertTrue(result['crm_resume']['enabled'])

    def test_rollback_refuses_concurrent_file_edit(self):
        self.lifecycle('install')
        (self.root/'db.py').write_bytes(b'other editor')
        with self.assertRaisesRegex(remote.DeploymentError, 'ROLLBACK_CONCURRENT_CHANGE'):
            remote.restore(self.saved, self.plan)
        self.assertEqual((self.root/'new_module.py').read_bytes(), b'policy')

    def test_rollback_preserves_concurrent_crm_edit(self):
        self.lifecycle('install')
        with sqlite3.connect(self.root/'crm.db') as connection:
            connection.execute('UPDATE cars SET price=99999 WHERE id=1')
        result=self.lifecycle('rollback')
        self.assertTrue(result['restored'])
        self.assertTrue(result['crm_unchanged'])
        self.assertEqual(remote.crm_rows()[0]['price'], 99999)
        self.assertEqual((self.root/'db.py').read_bytes(), b'original')

    def test_rollback_preserves_protected_files(self):
        self.lifecycle('install')
        (self.root/'protected.html').write_bytes(b'legitimate new photo')
        with self.assertRaisesRegex(remote.DeploymentError, 'PROTECTED_CHANGED'):
            remote.restore(self.saved, self.plan)
        self.assertEqual((self.root/'protected.html').read_bytes(), b'legitimate new photo')

    def test_planned_page_is_not_protected_data(self):
        (self.root/'video').mkdir()
        (self.root/'video/index.html').write_bytes(b'home')
        (self.root/'video/katalog.html').write_bytes(b'catalog')
        pages = remote.protected_data({'files': {'video/index.html': {}}})['pages_and_pending_ledger']
        self.assertEqual(list(pages), ['video/katalog.html'])  # pages outside the plan are guarded

    def test_atomic_write_rejects_symlink_on_read(self):
        (self.root/'alias.py').symlink_to(self.root/'db.py')
        with self.assertRaises(remote.DeploymentError):
            remote.read(self.root/'alias.py')

    def test_mid_install_write_failure_restores_every_file_and_resumes(self):
        original=remote.atomic
        failed=[]
        def interrupted(path,value,mode=0o600):
            if path==self.root/'db.py' and value==b'candidate' and not failed:
                failed.append(True)
                raise OSError('injected disk error')
            return original(path,value,mode)
        with patch.object(remote,'atomic',side_effect=interrupted):
            result=self.lifecycle('install')
        self.assertEqual(result['status'],'FAIL')
        self.assertTrue(result['crm_resume']['enabled'])
        remote.verify_files(self.plan,False)
        self.assertEqual(remote.crm_rows()[0]['price'],12345)

    def test_pending_publication_requests_survive_install_and_rollback(self):
        ledger=self.root/'.crm_publish_requests/requests.sqlite3'
        ledger.parent.mkdir()
        ledger.write_bytes(b'pending publication must survive')
        self.lifecycle('install');self.lifecycle('rollback')
        self.assertEqual(ledger.read_bytes(),b'pending publication must survive')

    def test_wrong_backup_run_is_rejected_before_pause(self):
        self.manifest['run_id']='456'
        with self.assertRaisesRegex(remote.DeploymentError,'INSTALL_PLAN_IDENTITY'):
            self.lifecycle('install')
        self.assertEqual(self.events,[])

    def test_backup_integrity_catches_corruption(self):
        old_here=remote.HERE
        try:
            remote.HERE=self.root
            remote.atomic(self.saved/'crm.db',(self.root/'crm.db').read_bytes())
            self.manifest['database_backup_sha256']=sha((self.saved/'crm.db').read_bytes())
            digest=sha(canonical(self.manifest))
            remote.atomic(self.saved/'manifest.json',canonical(self.manifest))
            (self.root/'backups').mkdir()
            target=self.root/'backups'/digest
            self.saved.rename(target)
            remote.load_backup(digest)
            (target/'crm.db').write_bytes(b'corrupt')
            with self.assertRaisesRegex(remote.DeploymentError,'DATABASE_BACKUP_CHANGED'):
                remote.load_backup(digest)
        finally:
            remote.HERE=old_here


class StorageProbeTests(unittest.TestCase):
    def du(self, stdout, returncode=0):
        return SimpleNamespace(stdout=stdout, stderr='du: denied', returncode=returncode)

    def test_quota_measurement_keeps_shared_figure(self):
        shared = SimpleNamespace(total=6*10**12, used=5*10**12, free=10**12)
        with patch.object(remote.subprocess, 'run', return_value=self.du('8000000000\t/home/Carix\n200000000\t/tmp\n')), \
             patch.object(remote.shutil, 'disk_usage', return_value=shared):
            probe = remote.storage_probe()
        self.assertEqual((probe['total_bytes'], probe['used_bytes'], probe['free_bytes']),
                         (35*10**9, 8200000000, 26800000000))
        self.assertTrue(probe['account_quota_measured'])
        self.assertEqual(probe['shared_filesystem']['used_bytes'], 5*10**12)

    def test_incomplete_measurement_fails_closed(self):
        for result in (self.du('8000000000\t/home/Carix\n', 0), self.du('1\t/home/Carix\n2\t/tmp\n', 1)):
            with patch.object(remote.subprocess, 'run', return_value=result):
                with self.assertRaisesRegex(remote.DeploymentError, 'ACCOUNT_USAGE'):
                    remote.storage_probe()

    def test_over_quota_fails_closed(self):
        with patch.object(remote.subprocess, 'run', return_value=self.du('36000000000\t/home/Carix\n0\t/tmp\n')):
            with self.assertRaisesRegex(remote.DeploymentError, 'ACCOUNT_OVER_QUOTA'):
                remote.storage_probe()


class TransportTests(unittest.TestCase):
    def test_resume_does_not_reset_an_already_starting_bot(self):
        api = API('test-token')
        with patch.object(api, 'bot', side_effect=[
            {'enabled': True, 'state': 'Starting'},
            {'enabled': True, 'state': 'Running'},
        ]), patch.object(api, 'json') as mutate:
            self.assertTrue(api.set_bot(True)['enabled'])
            mutate.assert_not_called()

    def test_wrong_bot_identity_is_rejected_before_pause(self):
        api = API('test-token')
        with patch.object(api, 'json', return_value={
            'id': BOT_ID, 'command': BOT_COMMAND+' --other', 'enabled': True,
        }) as call:
            with self.assertRaisesRegex(TransportError, 'BOT_IDENTITY'):
                api.set_bot(False)
            self.assertEqual(call.call_count, 1)
            self.assertEqual(call.call_args.args[0], 'GET')


class PublicVerificationTests(unittest.TestCase):
    def reply(self, url, body, status=200):
        response = BytesIO(body.encode())
        response.url = url
        response.status = status
        return response

    def response(self, request, timeout):
        url = request.full_url
        if url.endswith('/api/auction/__healthcheck__'):
            raise urllib.error.HTTPError(url, 404, 'Not Found', {}, BytesIO(b'{"error": "not_found"}'))
        if url.endswith('/api/logistics/my'):
            raise urllib.error.HTTPError(url, 401, 'Unauthorized', {}, BytesIO(b'{"error": "login"}'))
        if url.endswith('/kabinet.html'):
            body = '<html><script id="ua-logist-entry-v2-js">fetch("/api/logistics/my")</script>'+'x'*200+'</html>'
        else:
            body = '<html><body>'+'x'*300+'</body></html>'
        return self.reply(url, body)

    def verify(self, side_effect):
        with patch.object(controller.urllib.request, 'urlopen', side_effect=side_effect):
            return controller.public_verify(None, 'a'*64, 'b'*64, {})

    def test_full_public_verify_passes(self):
        result = self.verify(self.response)
        for path in controller.EXPECTED:
            self.assertEqual(result[path], 'PASS')
        self.assertEqual(result['/api/auction/*'], 'PASS')
        self.assertEqual(result['/api/logistics/*'], 'PASS')

    def test_missing_page_is_not_success(self):
        def old(request, timeout):
            if request.full_url.endswith('/kabinet.html'):
                raise urllib.error.HTTPError(request.full_url, 404, 'Not Found', {}, BytesIO(b'missing'))
            return self.response(request, timeout)
        with self.assertRaises(urllib.error.HTTPError):
            self.verify(old)

    def test_page_without_the_cabinet_is_not_success(self):
        def other(request, timeout):
            if request.full_url.endswith('/kabinet.html'):  # still the old v1 layer
                return self.reply(request.full_url, '<html><script id="ua-logist-entry-v1-js"></script>'+'x'*300+'</html>')
            return self.response(request, timeout)
        with self.assertRaisesRegex(RuntimeError, 'PUBLIC_CHANGE_MISSING:/video/kabinet.html'):
            self.verify(other)

    def test_unmounted_logistics_is_not_success(self):
        def unmounted(request, timeout):
            if request.full_url.endswith('/api/logistics/my'):
                raise urllib.error.HTTPError(request.full_url, 404, 'Not Found', {}, BytesIO(b'<html>404</html>'))
            return self.response(request, timeout)
        with self.assertRaisesRegex(RuntimeError, 'LOGISTICS_ROUTING'):
            self.verify(unmounted)

    def test_broken_api_routing_is_not_success(self):
        def ok_api(request, timeout):
            if request.full_url.endswith('/api/auction/__healthcheck__'):
                return self.reply(request.full_url, '<html>a real page, middleware gone</html>'+' '*100)
            return self.response(request, timeout)
        with self.assertRaisesRegex(RuntimeError, 'API_ROUTING_HEALTH'):
            self.verify(ok_api)

    def test_redirect_is_not_success(self):
        def wrong(*args, **kwargs):
            response = self.response(*args, **kwargs)
            response.url = 'https://www.uaart.com.ua/'
            return response
        with self.assertRaisesRegex(RuntimeError, 'PUBLIC_CANONICAL_HEALTH'):
            self.verify(wrong)

    def test_network_failure_propagates(self):
        with self.assertRaises(urllib.error.URLError):
            self.verify(urllib.error.URLError('offline'))


class AccountUsageTests(unittest.TestCase):
    def run_du(self, code, out, err):
        with patch.object(remote.subprocess, 'run', return_value=SimpleNamespace(returncode=code, stdout=out, stderr=err)):
            return remote.account_used_bytes()

    def test_vanished_file_is_tolerated(self):
        err = "du: cannot access '/home/Carix/x.db-journal': No such file or directory\n"
        self.assertEqual(self.run_du(1, '100\t/home/Carix\n20\t/tmp\n', err), 120)

    def test_other_errors_refuse(self):
        with self.assertRaisesRegex(remote.DeploymentError, 'ACCOUNT_USAGE'):
            self.run_du(1, '100\t/home/Carix\n20\t/tmp\n', "du: cannot read directory '/x': Permission denied\n")
        with self.assertRaisesRegex(remote.DeploymentError, 'ACCOUNT_USAGE'):
            self.run_du(1, '100\t/home/Carix\n', "du: cannot access 'y': No such file or directory\n")



STUBS = {
    'ua_auction_clients.py': "class ClientError(Exception):\n    pass\ndef get(phone):\n    return None\n"
                             "def all_clients():\n    return []\n",
    'ua_lot_alerts.py': "def contacts():\n    return []\n",
    'ua_site_managers.py': "def all_managers(*a, **k):\n    return []\n",
    'ua_site_roles.py': "from pathlib import Path\nFOLDER = Path('/nonexistent')\nKYIV = None\n"
                        "def is_admin(phone):\n    return False\ndef label(phone):\n    return ''\n",
}


class SmokeTests(unittest.TestCase):
    """The server smoke on copies of the live modules (ua_cab_people, ua_lot_alerts_web, ua_auction_web)."""

    def _populate(self, root, alerts_web='ua_lot_alerts_web.txt', auction_web='ua_auction_web.txt'):
        fixtures = Path(__file__).resolve().parent/'fixtures'
        for name, fixture in (('ua_cab_people.py', 'ua_cab_people.txt'), ('ua_lot_alerts_web.py', alerts_web),
                              ('ua_auction_web.py', auction_web)):
            (root/name).write_bytes((fixtures/fixture).read_bytes())
        for name in ('start_safe.py', 'run_all.py', 'team_bot.py', 'lead_bot.py', 'db.py', 'publication_fence.py',
                     'ua_public_freshness.py', 'ua_site_counters.py', 'catalog_design_guard.py', 'cars_schema.py',
                     'stranica.py', 'master_card.py', 'publish_transaction_guard.py'):
            (root/name).write_bytes(b'# protected ' + name.encode())
        for name, text in STUBS.items():
            (root/name).write_text(text)

    def test_smoke_passes_and_rollback_gives_the_files_back(self):
        for alerts_web, auction_web in (('ua_lot_alerts_web.txt', 'ua_auction_web.txt'),
                                        ('ua_lot_alerts_web_hideblocked.txt', 'ua_auction_web_sharepreview.txt')):
            with self.subTest(alerts_web=alerts_web), tempfile.TemporaryDirectory() as folder, \
                    patch.object(remote, 'ROOT', Path(folder)), patch.object(remote, 'PYTHON', sys.executable):
                root = Path(folder)
                self._populate(root, alerts_web, auction_web)
                names = ('ua_auction_web.py', 'ua_cab_people.py', 'ua_lot_alerts_web.py')
                before = {n: (root/n).read_bytes() for n in names}
                plan = remote.prepare(root/'work')
                self.assertEqual(sorted(plan['files']), list(names))
                self.assertNotIn('ua_auction_web.py', plan['protected'])
                value = remote.smoke(root/'work')
                for key in ('own_listed', 'staff_hidden', 'self_opens_client', 'other_client_unchanged',
                            'own_client_blocked_none', 'loaded_from_after', 'reversible', 'marker'):
                    self.assertTrue(value[key], key)
                for relative in plan['files']:
                    remote.atomic(root/relative, remote.read(root/'work'/'after'/relative))
                remote.verify_files(plan, True)
                remote.restore(root/'work', plan)
                for name, original in before.items():
                    self.assertEqual((root/name).read_bytes(), original)

    def test_smoke_fails_when_the_behaviour_is_wrong(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(remote, 'ROOT', Path(folder)), \
                patch.object(remote, 'PYTHON', sys.executable):
            root = Path(folder)
            self._populate(root)
            remote.prepare(root/'work')
            after = root/'work'/'after'/'ua_cab_people.py'
            after.write_text(after.read_text().replace("or c['phone'] == own]", "]"))
            with self.assertRaisesRegex(remote.DeploymentError, 'SMOKE_RESULT'):
                remote.smoke(root/'work')


if __name__ == '__main__':
    unittest.main()

"""USA-CLEAN rehearsal on a server-like temporary tree (the collector as USA-MAX-INSTALL-20261219-R4 left it), a
temporary CRM database and an in-memory USA hourly task: preview, smoke, install (views.py only), verify, rollback;
recovery cases; plus the standard storage, transport and public checks."""
from contextlib import closing, nullcontext
import datetime
from io import BytesIO
import io
import fcntl
from pathlib import Path
import sqlite3
import tempfile
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch
from types import SimpleNamespace
import zipfile

import candidate_builder as cb
import deployment_controller as controller
import deployment_remote as remote
import deployment_transport
from deployment_transport import canonical, sha
from deployment_transport import API, BOT_ID, BOT_COMMAND, USA_JOB_COMMAND, TransportError

HERE = Path(__file__).resolve().parent
RESTORED = HERE.parent/'usa_max_001'  # the collector as USA-MAX-INSTALL-20261219-R4 installed it
LAUNCHER = (b'"""Hourly PythonAnywhere task: the USA lots of IAAI\'s open pages (usa_auction.job)."""\n'
            b'import sys\n\nfrom usa_auction import job\n\nsys.exit(job.main())\n')
# every collector file USA-CLEAN does not replace: protected, as USA-MAX-INSTALL-20261219-R4 left it
PROTECTED_COLLECTOR = ('usa_auction/__init__.py', 'usa_auction/fetch.py', 'usa_auction/job.py', 'usa_auction/pages.py',
                       'usa_auction/selection.py', 'usa_ticker_job.py')
USA_TASK = {'id': 1639972, 'command': USA_JOB_COMMAND, 'interval': 'hourly', 'minute': 16, 'enabled': True}


def installed():
    """{server path: bytes} of the collector on the server today."""
    files = {name: (RESTORED/name).read_bytes() for name in cb.INSTALLED_SHA256 if name.startswith('usa_auction/')}
    files['usa_ticker_job.py'] = LAUNCHER
    return files


def unpacked_bundle(folder):
    """The package as the server unpacks it (flat, uauc_<module>.py)."""
    class Uploads:
        files = {}

        def upload(self, path, payload):
            self.files[path] = payload
    api = Uploads()
    digest = deployment_transport.upload_package(api)
    archive = zipfile.ZipFile(io.BytesIO(api.files[deployment_transport.INBOX + '/usamax-' + digest + '.zip']))
    for name in archive.namelist():
        (folder / name).write_bytes(archive.read(name))
    return folder


class ServerTests(unittest.TestCase):
    """The whole release on a server-like tree as USA-MAX-INSTALL-20261219-R4 left it."""
    OUTPUTS = {'video/usa/lots.json': b'{"lots":[]}', 'video/usa/feed.json': b'{"items":[]}',
               'video/usa/gallery/46089254.json': b'{}', 'video/usa/lots/46089254-a.jpg': b'jpg',
               'usa_auction_data/state.json': b'{"models":{}}', 'video/usa.html': b'<html><h1>US</h1></html>',
               'video/korea.html': b'<html>korea</html>', 'video/korea/lots.json': b'{"korea":1}'}

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)/'home'
        self.package = Path(folder.name)/'package'
        self.root.mkdir()
        self.package.mkdir()
        unpacked_bundle(self.package)
        for name, value in (('ROOT', self.root), ('HERE', self.package)):
            patcher = patch.object(remote, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        for name, value in list(installed().items()) + list(self.OUTPUTS.items()):
            remote.atomic(self.root/name, value, 0o644)
        for name in ('start_safe.py', 'run_all.py', 'team_bot.py', 'lead_bot.py', 'db.py', 'publication_fence.py',
                     'ua_public_freshness.py', 'ua_site_counters.py', 'catalog_design_guard.py', 'cars_schema.py',
                     'stranica.py', 'master_card.py', 'publish_transaction_guard.py'):
            (self.root/name).write_bytes(b'# protected ' + name.encode())
        with closing(sqlite3.connect(self.root/'crm.db')) as connection, connection:
            connection.execute('CREATE TABLE cars(id INTEGER PRIMARY KEY, vin TEXT)')
            connection.execute("INSERT INTO cars VALUES(1,'VIN-PRESERVED')")
        self.events, self.tasks = [], [dict(USA_TASK)]
        outer = self

        class FakeAPI:
            enabled = True

            def __init__(self, token):
                pass

            def bot(self):
                return {'enabled': FakeAPI.enabled, 'state': 'running' if FakeAPI.enabled else 'stopped'}

            def set_bot(self, enabled):
                FakeAPI.enabled = enabled
                outer.events.append(enabled)
                return self.bot()

            def usa_job(self):
                found = [t for t in outer.tasks if t['command'] == USA_JOB_COMMAND]
                if len(found) != 1 or found[0]['enabled'] is not True:
                    raise TransportError('USA_JOB_STATE')
                return {k: found[0][k] for k in ('id', 'interval', 'minute', 'enabled')}

            def run_soon(self, delay=2):
                job = self.usa_job()
                for task in outer.tasks:
                    if task['id'] == job['id']:
                        task['minute'] = 40
                return {'id': job['id'], 'minute': 40, 'previous_minute': job['minute']}
        self.api = FakeAPI
        self.tree = self.snapshot()
        self.work = self.package/'backups'/('a'*64)
        self.plan = remote.prepare(self.work)
        self.manifest = {'plan': self.plan, 'plan_sha256': sha(canonical(self.plan)), 'run_id': '123'}

    def snapshot(self):
        return {str(p.relative_to(self.root)): p.read_bytes() for p in sorted(self.root.rglob('*'))
                if p.is_file() and not p.name.endswith('.lock')}

    def lifecycle(self, mode):
        with patch.object(remote, 'API', self.api), \
             patch.object(remote, 'load_backup', return_value=(self.work, self.manifest)), \
             patch.object(remote, 'writer_exclusion', side_effect=nullcontext), \
             patch.object(remote, 'no_bot_processes'):
            return remote.lifecycle(mode, '123', self.manifest['plan_sha256'], 'a'*64)

    def test_preview_plans_only_views_and_changes_nothing(self):
        self.assertEqual(sorted(self.plan['files']), ['usa_auction/views.py'])
        for name, item in self.plan['files'].items():
            self.assertEqual(item['before'], cb.INSTALLED_SHA256[name])
            self.assertEqual(item['after'], sha((HERE/name).read_bytes()))
            self.assertEqual((item['mode'], item['page']), (0o644, False))
        for name in PROTECTED_COLLECTOR:   # every other collector file is protected, exactly as R4 left it
            self.assertEqual(self.plan['protected'][name], cb.INSTALLED_SHA256[name])
        for name in ('db.py', 'stranica.py'):
            self.assertIn(name, self.plan['protected'])
        self.assertFalse(set(self.plan['files']) & set(self.plan['protected']))
        self.assertFalse(any(n.startswith(('korea_auction', 'japan_auction')) for n in self.plan['protected']))
        self.assertEqual(self.plan['usa_job'], {'command': USA_JOB_COMMAND, 'interval': 'hourly'})
        value = remote.smoke(self.work)
        self.assertEqual(sorted(value), ['usa_choose', 'usa_clean_values', 'usa_condition', 'usa_fixture_run', 'usa_gentle',
                                         'usa_imperva_refusal', 'usa_imports', 'usa_listing_not_answering_waits',
                                         'usa_listing_titles', 'usa_offline_run', 'usa_paths', 'usa_popular',
                                         'usa_refusal_keeps_lots', 'usa_rule', 'usa_sitemap_spaces', 'usa_spread',
                                         'usa_unreadable_stops'])
        self.assertEqual(urllib.request.urlopen.__module__, 'urllib.request')  # the smoke put urlopen back
        self.assertTrue(all(v is True for v in value.values()), value)
        self.assertEqual(self.snapshot(), self.tree)
        self.assertEqual(list(self.root.rglob('__pycache__')), [])
        self.assertEqual(list((self.work/'after').rglob('__pycache__')), [])

    def test_smoke_sees_the_change_and_the_installed_modules(self):
        for name in cb.USA_MODULES:   # the R4 views.py (no views.airbags, no cleaning) fails the USA-CLEAN smoke
            remote.atomic(self.work/'after'/'usa_auction'/(name+'.py'), installed()['usa_auction/%s.py' % name])
        with self.assertRaisesRegex(remote.DeploymentError, 'SMOKE_RESULT'):
            remote.smoke(self.work)
        (self.root/'usa_auction/__init__.py').write_bytes(b'# edited')
        with self.assertRaisesRegex(remote.DeploymentError, 'SMOKE_SOURCE_CHANGED'):
            remote.smoke(self.work)

    def test_preview_refuses_any_other_collector_state(self):
        for name in sorted(cb.INSTALLED_SHA256):
            original = (self.root/name).read_bytes()
            (self.root/name).write_bytes(original + b'# edited')
            with self.assertRaisesRegex(ValueError, 'USA_INSTALLED_COLLECTOR_UNEXPECTED'):
                remote.prepare(self.package/('w-' + Path(name).stem))
            (self.root/name).write_bytes(original)
        (self.root/'usa_auction/views.py').unlink()
        with self.assertRaises(FileNotFoundError):
            remote.prepare(self.package/'w-missing')

    def test_install_replaces_views_only_moves_the_task_and_rollback_restores_it_only(self):
        result = self.lifecycle('install')
        self.assertTrue(result['installed'], result)
        for name in cb.USA_MODULES:
            self.assertEqual((self.root/'usa_auction'/(name+'.py')).read_bytes(),
                             (HERE/'usa_auction'/(name+'.py')).read_bytes())
        self.assertEqual(result['job'], {'usa': {'id': 1639972, 'interval': 'hourly', 'minute': 16, 'enabled': True,
                                                 'run_soon': {'id': 1639972, 'minute': 40, 'previous_minute': 16}}})
        self.assertEqual(self.tasks, [dict(USA_TASK, minute=40)])    # the same task, only its minute moved
        changed = {n for n, v in self.snapshot().items() if self.tree.get(n) != v}
        self.assertEqual(changed, {'usa_auction/views.py'})
        for name in PROTECTED_COLLECTOR:
            self.assertEqual(sha((self.root/name).read_bytes()), cb.INSTALLED_SHA256[name], name)
        self.assertEqual(remote.crm_rows(), [{'id': 1, 'vin': 'VIN-PRESERVED'}])
        self.assertEqual(self.events, [False, True])
        # the new collector's first runs rewrite lots.json; a rollback keeps it
        remote.atomic(self.root/'video/usa/lots.json', b'{"lots":[1,2,3]}', 0o644)
        remote.atomic(self.root/'usa_auction/__pycache__/job.cpython-310.pyc', b'pyc', 0o644)
        self.manifest['run_id'] = '123'
        result = self.lifecycle('rollback')
        self.assertTrue(result['restored'], result)
        expected = dict(self.tree, **{'video/usa/lots.json': b'{"lots":[1,2,3]}'})
        self.assertEqual(self.snapshot(), expected)
        self.assertFalse((self.root/'usa_auction/__pycache__').exists())
        self.assertEqual(self.tasks, [dict(USA_TASK, minute=40)])
        self.assertEqual(self.events, [False, True, False, True])

    def test_verify_reports_the_new_files(self):
        self.lifecycle('install')
        with patch.object(remote, 'load_backup', return_value=(self.work, self.manifest)):
            manifest, result = remote.installed('123', self.manifest['plan_sha256'], 'a'*64)
        self.assertEqual({n: i['after'] for n, i in manifest['plan']['files'].items()},
                         {n: sha((HERE/n).read_bytes()) for n in self.plan['files']})
        self.assertTrue(result['installed'])

    def test_install_refuses_without_the_usa_task(self):
        self.tasks.clear()
        result = self.lifecycle('install')
        self.assertEqual(result['status'], 'FAIL')
        self.assertIn('USA_JOB_STATE', result['error'])
        self.assertEqual(self.snapshot(), self.tree)
        self.assertTrue(result['crm_resume']['enabled'])

    def test_failed_run_soon_restores_the_previous_files(self):
        def refused(api, delay=2):
            raise TransportError('HTTP_500')
        self.api.run_soon = refused
        result = self.lifecycle('install')
        self.assertEqual(result['status'], 'FAIL')
        self.assertEqual(self.snapshot(), self.tree)
        self.assertTrue(result['crm_resume']['enabled'])

    def test_a_running_auction_job_is_waited_for_before_the_bot_pause(self):
        with open(self.root/'.usa_auction_job.lock', 'a') as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            with patch.object(remote.time, 'monotonic', side_effect=[0, 0, 1000]), patch.object(remote.time, 'sleep'):
                result = self.lifecycle('install')
        self.assertEqual(result['status'], 'FAIL')
        self.assertIn('AUCTION_JOB_BUSY:.usa_auction_job.lock', result['error'])
        self.assertEqual(self.events, [True])  # never paused; resumed (it was running)
        self.assertEqual(self.snapshot(), self.tree)

    def test_rollback_waits_for_a_running_usa_job(self):
        self.lifecycle('install')
        after = self.snapshot()
        with open(self.root/'.usa_auction_job.lock', 'a') as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            with patch.object(remote.time, 'monotonic', side_effect=[0, 0, 1000]), patch.object(remote.time, 'sleep'):
                result = self.lifecycle('rollback')
        self.assertEqual(result['status'], 'FAIL')
        self.assertIn('AUCTION_JOB_BUSY', result['error'])
        self.assertEqual(self.snapshot(), after)

    def test_interrupted_install_restores_and_resumes(self):
        for name in self.plan['files']:
            remote.atomic(self.root/name, (self.work/'after'/name).read_bytes(), 0o644)
        remote.atomic(self.work/'journal-install.json', canonical({
            'stage': 'APPLYING', 'mode': 'install', 'backup_sha256': 'a'*64}))
        result = self.lifecycle('install')
        self.assertEqual(result['status'], 'FAIL')
        self.assertTrue(result['restored'])
        self.assertTrue(result['crm_resume']['enabled'])
        self.assertEqual(self.snapshot(), self.tree)

    def test_finished_install_retry_only_resumes(self):
        self.lifecycle('install')
        self.events.clear()
        result = self.lifecycle('install')
        self.assertTrue(result['installed'])
        self.assertEqual(self.events, [True])

    def test_drift_before_install_resumes_without_changes(self):
        (self.root/'db.py').write_bytes(b'other editor')
        result = self.lifecycle('install')
        self.assertEqual(result['status'], 'FAIL')
        self.assertIn('PROTECTED_CHANGED:db.py', result['error'])
        self.assertEqual((self.root/'usa_auction/views.py').read_bytes(), installed()['usa_auction/views.py'])
        self.assertTrue(result['crm_resume']['enabled'])

    def test_mid_install_write_failure_restores_every_file_and_resumes(self):
        """The views.py write fails before it lands, or right after it lands: FAIL, R4's views.py back, bot resumed."""
        original = remote.atomic
        for written in (False, True):
            failed = []

            def interrupted(path, value, mode=0o600):
                if path == self.root/'usa_auction/views.py' and not failed:
                    failed.append(True)
                    if written:
                        original(path, value, mode)
                    raise OSError('injected disk error')
                return original(path, value, mode)
            self.events.clear()
            with patch.object(remote, 'atomic', side_effect=interrupted):
                result = self.lifecycle('install')
            self.assertEqual(failed, [True])
            self.assertEqual(result['status'], 'FAIL')
            self.assertIn('injected disk error', result['error'])
            self.assertTrue(result['crm_resume']['enabled'])
            self.assertEqual(self.events, [False, True])
            self.assertEqual(self.snapshot(), self.tree)
            for name in ('install', 'rollback'):   # a fresh attempt for the second case
                (self.work/('journal-%s.json' % name)).unlink(missing_ok=True)

    def test_rollback_refuses_a_concurrent_edit(self):
        self.lifecycle('install')
        (self.root/'usa_auction/views.py').write_bytes(b'# edited by hand')
        with self.assertRaisesRegex(remote.DeploymentError, 'ROLLBACK_CONCURRENT_CHANGE'):
            remote.restore(self.work, self.plan)
        self.assertEqual((self.root/'usa_auction/views.py').read_bytes(), b'# edited by hand')

    def test_rollback_refuses_a_changed_protected_file(self):
        self.lifecycle('install')
        (self.root/'usa_auction/__init__.py').write_bytes(b'legitimate edit')
        with self.assertRaisesRegex(remote.DeploymentError, 'PROTECTED_CHANGED'):
            remote.restore(self.work, self.plan)
        self.assertEqual((self.root/'usa_auction/views.py').read_bytes(), (HERE/'usa_auction/views.py').read_bytes())

    def test_rollback_preserves_a_concurrent_crm_edit_and_pending_requests(self):
        ledger = self.root/'.crm_publish_requests/requests.sqlite3'
        ledger.parent.mkdir()
        ledger.write_bytes(b'pending publication must survive')
        self.lifecycle('install')
        with closing(sqlite3.connect(self.root/'crm.db')) as connection, connection:
            connection.execute("UPDATE cars SET vin='NEW' WHERE id=1")
        self.assertTrue(self.lifecycle('rollback')['restored'])
        self.assertEqual(remote.crm_rows(), [{'id': 1, 'vin': 'NEW'}])
        self.assertEqual(ledger.read_bytes(), b'pending publication must survive')

    def test_wrong_backup_run_is_rejected_before_pause(self):
        self.manifest['run_id'] = '456'
        with self.assertRaisesRegex(remote.DeploymentError, 'INSTALL_PLAN_IDENTITY'):
            self.lifecycle('install')
        self.assertEqual(self.events, [])

    def test_backup_integrity_catches_corruption(self):
        remote.atomic(self.work/'crm.db', (self.root/'crm.db').read_bytes())
        self.manifest['database_backup_sha256'] = sha((self.work/'crm.db').read_bytes())
        digest = sha(canonical(self.manifest))
        remote.atomic(self.work/'manifest.json', canonical(self.manifest))
        target = self.package/'backups'/digest
        self.work.rename(target)
        remote.load_backup(digest)
        (target/'crm.db').write_bytes(b'corrupt')
        with self.assertRaisesRegex(remote.DeploymentError, 'DATABASE_BACKUP_CHANGED'):
            remote.load_backup(digest)

    def test_pages_are_protected_data(self):
        pages = remote.protected_data(self.plan)['pages_and_pending_ledger']
        self.assertEqual(sorted(pages), ['video/korea.html', 'video/usa.html'])

    def test_atomic_write_rejects_symlink_on_read(self):
        (self.root/'alias.py').symlink_to(self.root/'db.py')
        with self.assertRaises(remote.DeploymentError):
            remote.read(self.root/'alias.py')


class RunSoonTests(unittest.TestCase):
    def test_moves_only_the_usa_task_two_minutes_ahead(self):
        api = API.__new__(API)
        calls = []
        tasks = [dict(USA_TASK), {'id': 1576351, 'command': 'python3.10 /home/Carix/korea_ticker_job.py',
                                  'interval': 'hourly', 'enabled': True, 'minute': 5}]

        def json_call(method, endpoint, fields=None, allowed=(200,)):
            calls.append((method, endpoint, fields))
            return tasks if method == 'GET' else {}
        api.json = json_call
        now = datetime.datetime(2026, 12, 19, 10, 59, tzinfo=datetime.timezone.utc)
        self.assertEqual(api.run_soon(now), {'id': 1639972, 'minute': 1, 'previous_minute': 16})
        self.assertEqual(calls[-1], ('PATCH', 'schedule/1639972/', {'minute': 1}))
        self.assertEqual([c[0] for c in calls], ['GET', 'PATCH'])

    def test_usa_job_refuses_anything_but_one_enabled_hourly_task(self):
        api = API.__new__(API)
        for tasks in ([], [dict(USA_TASK), dict(USA_TASK, id=2)], [dict(USA_TASK, enabled=False)],
                      [dict(USA_TASK, interval='daily')]):
            api.json = lambda method, endpoint, fields=None, allowed=(200,), tasks=tasks: tasks
            with self.assertRaisesRegex(TransportError, 'USA_JOB_STATE'):
                api.usa_job()


class PublicVerificationTests(unittest.TestCase):
    def response(self, request, timeout):
        body = '<html><body><h1>page</h1>' + 'x'*300 + '</body></html>'
        response = BytesIO(body.encode())
        response.url = request.full_url
        response.status = 200
        return response

    def test_exact_canonical_pages(self):
        with patch.object(controller.urllib.request, 'urlopen', side_effect=self.response) as fetch:
            result = controller.public_verify(None, 'a'*64, 'b'*64, {})
        self.assertEqual(result, {path: 'PASS' for path in controller.EXPECTED})
        self.assertEqual(sorted(controller.EXPECTED), ['/video/index.html', '/video/korea.html', '/video/usa.html'])
        self.assertEqual(fetch.call_count, 3)

    def test_redirect_is_not_success(self):
        def wrong(*args, **kwargs):
            response = self.response(*args, **kwargs)
            response.url = 'https://www.uaart.com.ua/'
            return response
        with patch.object(controller.urllib.request, 'urlopen', side_effect=wrong):
            with self.assertRaisesRegex(RuntimeError, 'PUBLIC_CANONICAL_HEALTH'):
                controller.public_verify(None, 'a'*64, 'b'*64, {})

    def test_network_failure_propagates(self):
        with patch.object(controller.urllib.request, 'urlopen', side_effect=urllib.error.URLError('offline')):
            with self.assertRaises(urllib.error.URLError):
                controller.public_verify(None, 'a'*64, 'b'*64, {})

    def test_preview_refuses_while_the_autopilot_is_halted(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root/'state').mkdir()
            (root/'state/AUTOPILOT_HALT.json').write_text('{}')
            request = root/'request.json'
            request.write_text('{"task_id": "%s", "production_required": false}' % controller.PREVIEW_TASK)
            env = {'UAART_TASK_ID': controller.PREVIEW_TASK, 'UAART_RUN_ID': '1', 'UAART_REQUEST_PATH': 'request.json',
                   'UAART_REQUEST_SHA256': sha(request.read_bytes()), 'UAART_TASK_CLASS': 'STANDARD',
                   'PYTHONANYWHERE_API_TOKEN': 'test-token'}
            with patch.object(controller, 'ROOT', root), patch.dict(controller.os.environ, env), \
                 patch.object(controller, 'upload_package') as upload:
                with self.assertRaisesRegex(RuntimeError, 'AUTOPILOT_HALTED'):
                    controller.run()
                upload.assert_not_called()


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

    def test_vanished_file_is_tolerated_other_errors_refuse(self):
        def run_du(code, out, err):
            with patch.object(remote.subprocess, 'run',
                              return_value=SimpleNamespace(returncode=code, stdout=out, stderr=err)):
                return remote.account_used_bytes()
        err = "du: cannot access '/home/Carix/x.db-journal': No such file or directory\n"
        self.assertEqual(run_du(1, '100\t/home/Carix\n20\t/tmp\n', err), 120)
        with self.assertRaisesRegex(remote.DeploymentError, 'ACCOUNT_USAGE'):
            run_du(1, '100\t/home/Carix\n20\t/tmp\n', "du: cannot read directory '/x': Permission denied\n")


class TransportTests(unittest.TestCase):
    def test_resume_does_not_reset_an_already_starting_bot(self):
        api = API('test-token')
        with patch.object(api, 'bot', side_effect=[
            {'enabled': True, 'state': 'Starting'},
            {'enabled': True, 'state': 'Running'},
        ]), patch.object(api, 'json') as mutate:
            self.assertTrue(api.set_bot(True)['enabled'])
            mutate.assert_not_called()

    def test_pause_waits_for_stopped_not_stopping(self):
        api = API('test-token')
        with patch.object(api, 'bot', side_effect=[
            {'enabled': True, 'state': 'Running'},
            {'enabled': False, 'state': 'Stopping'},
            {'enabled': False, 'state': 'Stopped'},
        ]), patch.object(api, 'json'), patch('deployment_transport.time.sleep') as wait:
            self.assertEqual(api.set_bot(False)['state'], 'stopped')
            self.assertEqual(wait.call_count, 1)

    def test_jobs_stopped_holds_every_auction_job_lock(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(remote, 'ROOT', Path(folder)):
            with remote.jobs_stopped():
                for name in remote.JOB_LOCKS:
                    self.assertTrue((Path(folder)/name).exists())
        self.assertEqual(remote.JOB_LOCKS, ('.korea_auction_job.lock', '.japan_auction_job.lock',
                                            '.usa_auction_job.lock'))

    def test_wrong_bot_identity_is_rejected_before_pause(self):
        api = API('test-token')
        with patch.object(api, 'json', return_value={
            'id': BOT_ID, 'command': BOT_COMMAND+' --other', 'enabled': True,
        }) as call:
            with self.assertRaisesRegex(TransportError, 'BOT_IDENTITY'):
                api.set_bot(False)
            self.assertEqual(call.call_count, 1)
            self.assertEqual(call.call_args.args[0], 'GET')


if __name__ == '__main__':
    unittest.main()

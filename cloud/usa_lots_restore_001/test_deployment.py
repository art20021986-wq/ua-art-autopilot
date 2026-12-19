"""USA-RESTORE rehearsal on a server-like temporary tree, a temporary CRM database and an in-memory schedule: preview,
install, the job's outputs, rollback; plus the standard storage, transport and public checks."""
from contextlib import nullcontext
import datetime
from io import BytesIO
import io
from pathlib import Path
import sqlite3
import tempfile
import unittest
import urllib.error
import urllib.parse
from unittest.mock import patch
from types import SimpleNamespace
import zipfile

import candidate_builder as cb
import deployment_controller as controller
import deployment_remote as remote
import deployment_transport
from deployment_transport import canonical, sha
from deployment_transport import API, BOT_ID, BOT_COMMAND, TransportError

HERE = Path(__file__).resolve().parent
KOREA_JOB = {'id': 1576351, 'command': 'python3.10 /home/Carix/korea_ticker_job.py', 'interval': 'hourly', 'hour': None,
             'minute': 5, 'enabled': True, 'description': 'UA ART home ticker (Korea auctions)'}


class FakeSchedule:
    """PythonAnywhere scheduled tasks in memory (shared by every API instance of a test)."""
    tasks = []
    fail_post = False

    def json(self, method, endpoint, fields=None, allowed=(200,)):
        if method == 'GET' and endpoint == 'schedule/':
            return [dict(t) for t in FakeSchedule.tasks]
        if method == 'POST' and endpoint == 'schedule/':
            if FakeSchedule.fail_post:
                raise TransportError('NETWORK_TimeoutError')
            task = dict(fields, id=max([t['id'] for t in FakeSchedule.tasks] + [0]) + 1,
                        enabled=fields['enabled'] == 'true', hour=fields.get('hour'))
            FakeSchedule.tasks.append(task)
            return task
        raise AssertionError((method, endpoint))

    def request(self, method, endpoint, data=None, content_type=None, allowed=(200,)):
        assert method == 'DELETE' and endpoint.startswith('schedule/')
        number = int(endpoint.split('/')[1])
        FakeSchedule.tasks = [t for t in FakeSchedule.tasks if t['id'] != number]
        return 204, b''


def unpacked_bundle(folder):
    """The package as the server unpacks it (flat, uauc_<module>.py)."""
    class Uploads:
        files = {}

        def upload(self, path, payload):
            self.files[path] = payload
    api = Uploads()
    digest = deployment_transport.upload_package(api)
    archive = zipfile.ZipFile(io.BytesIO(api.files[deployment_transport.INBOX + '/usarestore-' + digest + '.zip']))
    for name in archive.namelist():
        (folder / name).write_bytes(archive.read(name))
    return folder


class RestoreTests(unittest.TestCase):
    """The whole release on a server-like tree as USA-REMOVE and AMC-CARDS left it."""
    TREE = {'video/usa.html': b'<html><body><h1>US cards (AMC-CARDS)</h1></body></html>',
            'video/canada.html': b'<html>canada</html>', 'video/korea.html': b'<html>korea</html>',
            'video/korea/lots.json': b'{"korea":1}', '.usa_auction_job.lock': b'',
            '__pycache__/ua_other.cpython-310.pyc': b'other pyc'}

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
        for name, value in self.TREE.items():
            (self.root/name).parent.mkdir(parents=True, exist_ok=True)
            (self.root/name).write_bytes(value)
        for name in ('start_safe.py', 'run_all.py', 'team_bot.py', 'lead_bot.py', 'db.py', 'publication_fence.py',
                     'ua_public_freshness.py', 'ua_site_counters.py', 'catalog_design_guard.py', 'cars_schema.py',
                     'stranica.py', 'master_card.py', 'publish_transaction_guard.py'):
            (self.root/name).write_bytes(b'# protected ' + name.encode())
        with sqlite3.connect(self.root/'crm.db') as connection:
            connection.execute('CREATE TABLE cars(id INTEGER PRIMARY KEY, vin TEXT)')
            connection.execute("INSERT INTO cars VALUES(1,'VIN-PRESERVED')")
        FakeSchedule.tasks = [dict(KOREA_JOB)]
        FakeSchedule.fail_post = False
        self.addCleanup(setattr, FakeSchedule, 'fail_post', False)
        self.tree = self.snapshot()
        events = self.events = []

        class FakeAPI(FakeSchedule):
            enabled = True

            def __init__(self, token):
                pass

            def bot(self):
                return {'enabled': FakeAPI.enabled, 'state': 'running' if FakeAPI.enabled else 'stopped'}

            def set_bot(self, enabled):
                FakeAPI.enabled = enabled
                events.append(enabled)
                return self.bot()
        self.api = FakeAPI
        self.work = self.package/'backups'/('a'*64)
        self.plan = remote.prepare(self.work, FakeAPI(None))
        self.manifest = {'plan': self.plan, 'plan_sha256': sha(canonical(self.plan)), 'run_id': '123'}

    def snapshot(self):
        return {str(p.relative_to(self.root)): (p.read_bytes(), p.stat().st_mode)
                for p in sorted(self.root.rglob('*')) if p.is_file()}

    def dirs(self):
        return sorted(str(p.relative_to(self.root)) for p in self.root.rglob('*') if p.is_dir())

    def lifecycle(self, mode):
        with patch.object(remote, 'API', self.api), \
             patch.object(remote, 'load_backup', return_value=(self.work, self.manifest)), \
             patch.object(remote, 'writer_exclusion', side_effect=nullcontext), \
             patch.object(remote, 'no_bot_processes'), \
             patch.object(remote, 'jobs_stopped', side_effect=nullcontext):
            return remote.lifecycle(mode, '123', self.manifest['plan_sha256'], 'a'*64)

    def first_run(self):
        """What the job writes on the server (byte-code of its import, its data and the published lots)."""
        for name, value in (('usa_auction/__pycache__/job.cpython-310.pyc', b'pyc'),
                            ('usa_auction_data/state.json', b'{"models":{}}'),
                            ('usa_auction_data/last_run.json', b'{}'),
                            ('video/usa/lots.json', b'{"lots":[]}'), ('video/usa/feed.json', b'{"items":[]}'),
                            ('video/usa/gallery/46089254.json', b'{}'), ('video/usa/lots/46089254-a.jpg', b'jpg')):
            (self.root/name).parent.mkdir(parents=True, exist_ok=True)
            (self.root/name).write_bytes(value)

    def test_preview_plans_exactly_the_collector_and_changes_nothing(self):
        self.assertEqual(sorted(self.plan['files']), sorted(cb.RESTORED_SHA256))
        self.assertTrue(all(item['before'] is None and item['mode'] == 0o644 for item in self.plan['files'].values()))
        self.assertEqual(self.plan['job'], {'command': 'python3.10 /home/Carix/usa_ticker_job.py',
                                            'description': 'UA ART USA auctions (IAAI open pages)',
                                            'interval': 'hourly', 'enabled': True})
        self.assertFalse(self.plan['web_folder_existed'])
        value = remote.smoke(self.work)
        for check in ('files', 'launcher', 'gentle', 'paths', 'rule', 'contract', 'list', 'offline_run'):
            self.assertIs(value[check], True, check)
        self.assertEqual(self.snapshot(), self.tree)
        self.assertEqual(FakeSchedule.tasks, [KOREA_JOB])
        self.assertEqual(list((self.work/'after').rglob('__pycache__')), [])

    def test_preview_refuses_anything_already_there(self):
        for name in ('usa_auction/__init__.py', 'usa_ticker_job.py', 'usa_auction_data/state.json',
                     'video/usa/lots.json', 'video/usa/feed.json', 'video/usa/gallery/1.json', 'video/usa/lots/1.jpg'):
            path = self.root/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'x')
            with self.assertRaisesRegex(remote.DeploymentError, 'ALREADY_PRESENT:' + name.split('/')[0]
                                        if not name.startswith('video') else 'ALREADY_PRESENT:video/usa/'):
                remote.prepare(self.package/('w-' + path.name), self.api(None))
            path.unlink()
            while path.parent != self.root and not any(path.parent.iterdir()):
                path.parent.rmdir()
                path = path.parent

    def test_preview_refuses_an_existing_task(self):
        FakeSchedule.tasks.append({'id': 9, 'command': cb.JOB_COMMAND, 'interval': 'hourly', 'minute': 39,
                                   'enabled': False, 'hour': None, 'description': ''})
        with self.assertRaisesRegex(remote.DeploymentError, 'USA_JOB_PRESENT'):
            remote.prepare(self.package/'w', self.api(None))

    def test_install_restores_the_collector_and_one_task_and_rollback_removes_only_that(self):
        start = datetime.datetime.now(datetime.timezone.utc)
        result = self.lifecycle('install')
        end = datetime.datetime.now(datetime.timezone.utc)
        self.assertTrue(result['installed'], result)
        for name in cb.USA_MODULES:
            self.assertEqual((self.root/'usa_auction'/(name+'.py')).read_bytes(),
                             (HERE/'usa_auction'/(name+'.py')).read_bytes())
        self.assertEqual((self.root/'usa_ticker_job.py').read_bytes(), cb.LAUNCHER_SOURCE)
        usa = [t for t in FakeSchedule.tasks if t['command'] == cb.JOB_COMMAND]
        self.assertEqual(len(usa), 1)
        self.assertEqual((usa[0]['interval'], usa[0]['enabled'], usa[0]['description']),
                         ('hourly', True, 'UA ART USA auctions (IAAI open pages)'))
        self.assertIn(usa[0]['minute'], {(start.minute + 2) % 60, (end.minute + 2) % 60})
        self.assertEqual(result['job']['minute'], usa[0]['minute'])
        self.assertIn(KOREA_JOB, FakeSchedule.tasks)
        for name, value in self.TREE.items():
            self.assertEqual((self.root/name).read_bytes(), value, name)
        self.assertFalse((self.root/'video/usa').exists())
        self.assertEqual(remote.crm_rows(), [{'id': 1, 'vin': 'VIN-PRESERVED'}])
        self.assertEqual(self.events, [False, True])
        self.first_run()
        result = self.lifecycle('rollback')
        self.assertTrue(result['restored'], result)
        self.assertEqual(self.snapshot(), self.tree)          # every other byte as before
        self.assertNotIn('video/usa', self.dirs())
        self.assertNotIn('usa_auction', self.dirs())
        self.assertEqual(FakeSchedule.tasks, [KOREA_JOB])
        self.assertEqual(self.events, [False, True, False, True])

    def test_rollback_keeps_a_video_usa_folder_that_was_there_with_its_other_files(self):
        (self.root/'video/usa').mkdir()
        (self.root/'video/usa/other.json').write_bytes(b'not ours')
        self.tree = self.snapshot()
        self.work = self.package/'backups'/('b'*64)
        self.plan = remote.prepare(self.work, self.api(None))
        self.manifest = {'plan': self.plan, 'plan_sha256': sha(canonical(self.plan)), 'run_id': '123'}
        self.assertTrue(self.plan['web_folder_existed'])
        self.lifecycle('install')
        self.first_run()
        self.assertTrue(self.lifecycle('rollback')['restored'])
        self.assertEqual(self.snapshot(), self.tree)
        self.assertIn('video/usa', self.dirs())

    def test_finished_install_retry_only_resumes_and_never_duplicates_the_task(self):
        self.lifecycle('install')
        self.events.clear()
        result = self.lifecycle('install')
        self.assertTrue(result['installed'])
        self.assertEqual(self.events, [True])
        self.assertEqual(len([t for t in FakeSchedule.tasks if t['command'] == cb.JOB_COMMAND]), 1)

    def test_task_creation_failure_restores_everything_and_resumes(self):
        FakeSchedule.fail_post = True
        result = self.lifecycle('install')
        self.assertEqual(result['status'], 'FAIL')
        self.assertIn('NETWORK_TimeoutError', result['error'])
        self.assertTrue(result['crm_resume']['enabled'])
        self.assertEqual(self.snapshot(), self.tree)          # restored before the error was reported
        self.assertEqual(FakeSchedule.tasks, [KOREA_JOB])

    def test_task_appearing_before_the_write_stops_the_install_untouched(self):
        other = {'id': 77, 'command': cb.JOB_COMMAND, 'interval': 'hourly', 'minute': 1, 'enabled': True,
                 'hour': None, 'description': 'made by hand'}
        FakeSchedule.tasks.append(other)
        result = self.lifecycle('install')
        self.assertEqual(result['status'], 'FAIL')
        self.assertIn('USA_JOB_PRESENT', result['error'])
        self.assertEqual(self.snapshot(), self.tree)
        self.assertIn(other, FakeSchedule.tasks)

    def test_interrupted_install_restores_and_resumes(self):
        for name, item in self.plan['files'].items():
            remote.atomic(self.root/name, (self.work/'after'/name).read_bytes(), 0o644)
        remote.atomic(self.work/'journal-install.json', canonical({
            'stage': 'APPLYING', 'mode': 'install', 'backup_sha256': 'a'*64}))
        result = self.lifecycle('install')
        self.assertEqual(result['status'], 'FAIL')
        self.assertTrue(result['restored'])
        self.assertTrue(result['crm_resume']['enabled'])
        self.assertEqual(self.snapshot(), self.tree)

    def test_rollback_refuses_a_concurrent_edit_of_a_restored_file(self):
        self.lifecycle('install')
        (self.root/'usa_auction/job.py').write_bytes(b'# edited by hand')
        with self.assertRaisesRegex(remote.DeploymentError, 'ROLLBACK_CONCURRENT_CHANGE'):
            remote.restore(self.work, self.plan, self.api(None))
        self.assertEqual((self.root/'usa_auction/job.py').read_bytes(), b'# edited by hand')
        self.assertEqual(len([t for t in FakeSchedule.tasks if t['command'] == cb.JOB_COMMAND]), 1)

    def test_rollback_refuses_an_unknown_file_in_the_collector_folder(self):
        self.lifecycle('install')
        (self.root/'usa_auction/notes.txt').write_bytes(b'?')
        with self.assertRaisesRegex(remote.DeploymentError, 'ROLLBACK_UNKNOWN_FILE'):
            remote.restore(self.work, self.plan, self.api(None))
        self.assertEqual((self.root/'usa_auction/notes.txt').read_bytes(), b'?')

    def test_rollback_preserves_a_concurrent_crm_edit_and_pending_requests(self):
        ledger = self.root/'.crm_publish_requests/requests.sqlite3'
        ledger.parent.mkdir()
        ledger.write_bytes(b'pending publication must survive')
        self.lifecycle('install')
        with sqlite3.connect(self.root/'crm.db') as connection:
            connection.execute("UPDATE cars SET vin='NEW' WHERE id=1")
        self.assertTrue(self.lifecycle('rollback')['restored'])
        self.assertEqual(remote.crm_rows(), [{'id': 1, 'vin': 'NEW'}])
        self.assertEqual(ledger.read_bytes(), b'pending publication must survive')

    def test_rollback_refuses_a_changed_protected_file(self):
        self.lifecycle('install')
        (self.root/'db.py').write_bytes(b'legitimate edit')
        with self.assertRaisesRegex(remote.DeploymentError, 'PROTECTED_CHANGED'):
            remote.restore(self.work, self.plan, self.api(None))
        self.assertTrue((self.root/'usa_ticker_job.py').exists())

    def test_verify_reports_the_installed_files_and_the_task(self):
        self.lifecycle('install')
        remote.atomic(self.work/'manifest.json', canonical(self.manifest))
        with patch.object(remote, 'API', self.api), \
             patch.object(remote, 'load_backup', return_value=(self.work, self.manifest)):
            manifest, result, job = remote.installed('123', self.manifest['plan_sha256'], 'a'*64)
        self.assertEqual(job['command'], cb.JOB_COMMAND)
        self.assertTrue(result['installed'])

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

    def test_planned_files_are_not_page_data(self):
        pages = remote.protected_data(self.plan)['pages_and_pending_ledger']
        self.assertEqual(sorted(pages), ['video/canada.html', 'video/korea.html', 'video/usa.html'])


class ContractTests(unittest.TestCase):
    """lots.json as the home search summary (ua_auction_summary.py reads only `lots`, each lot's maker and title)."""
    def test_lot_keys_and_summary_reading(self):
        with tempfile.TemporaryDirectory() as folder:
            package = unpacked_bundle(Path(folder))
            files = cb.build(package, sha=sha)
            after = Path(folder)/'after'
            for name, value in files.items():
                (after/name).parent.mkdir(parents=True, exist_ok=True)
                (after/name).write_bytes(value)
            with remote.collector(after) as m:
                lot = {'id': '1', 'make': 'MERCEDES-BENZ', 'model': 'GLE 350', 'year': 2020, 'odometer_mi': 1000,
                       'damage': 'Hail', 'runs': True, 'auction_start': '2026-12-22T15:30Z'}
                value = m['views'].build([lot], {'1': ['1-a.jpg']}, 'now')
        self.assertEqual(sorted(value), ['generated_at', 'lots', 'source'])
        view = value['lots'][0]
        self.assertEqual(tuple(view), cb.LOT_KEYS)
        self.assertTrue(view['title'].lower().startswith(view['maker'].lower()))   # the summary's model = the rest
        self.assertEqual((view['maker'], view['title'][len(view['maker']):].strip()), ('Mercedes-Benz', 'GLE 350'))


class PublicVerificationTests(unittest.TestCase):
    def response(self, request, timeout):
        url = request.full_url
        body = '<html><body><h1>page</h1>' + 'x'*300 + '</body></html>'
        response = BytesIO(body.encode())
        response.url = url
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

    def test_pause_waits_up_to_eight_minutes_for_stopped(self):
        api = API('test-token')
        clock = iter([0, 200, 400, 470])
        with patch.object(api, 'bot', side_effect=[
            {'enabled': True, 'state': 'Running'},
            {'enabled': False, 'state': 'Stopping'},
            {'enabled': False, 'state': 'Stopping'},
            {'enabled': False, 'state': 'Stopped'},
        ]), patch.object(api, 'json'), patch('deployment_transport.time.sleep'), \
             patch('deployment_transport.time.monotonic', side_effect=lambda: next(clock)):
            self.assertEqual(api.set_bot(False)['state'], 'stopped')

    def test_jobs_stopped_holds_every_auction_job_lock(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(remote, 'ROOT', Path(folder)):
            with remote.jobs_stopped():
                for name in remote.JOB_LOCKS:
                    self.assertTrue((Path(folder)/name).exists())

    def test_wrong_bot_identity_is_rejected_before_pause(self):
        api = API('test-token')
        with patch.object(api, 'json', return_value={
            'id': BOT_ID, 'command': BOT_COMMAND+' --other', 'enabled': True,
        }) as call:
            with self.assertRaisesRegex(TransportError, 'BOT_IDENTITY'):
                api.set_bot(False)
            self.assertEqual(call.call_count, 1)
            self.assertEqual(call.call_args.args[0], 'GET')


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



if __name__ == '__main__':
    unittest.main()

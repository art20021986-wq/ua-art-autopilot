"""Recovery rehearsal against temporary files and a temporary CRM database."""
from contextlib import nullcontext
from io import BytesIO
from pathlib import Path
import sqlite3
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


class FakeSchedule:
    """PythonAnywhere scheduled tasks in memory (shared by every API instance of a test)."""
    tasks = []

    def json(self, method, endpoint, fields=None, allowed=(200,)):
        if method == 'GET' and endpoint == 'schedule/':
            return [dict(t) for t in FakeSchedule.tasks]
        if method == 'POST' and endpoint == 'schedule/':
            task = dict(fields, id=max([t['id'] for t in FakeSchedule.tasks] + [0]) + 1,
                        enabled=fields['enabled'] == 'true',
                        hour=fields.get('hour'))
            FakeSchedule.tasks.append(task)
            return task
        raise AssertionError((method, endpoint))

    def request(self, method, endpoint, data=None, content_type=None, allowed=(200,)):
        assert method == 'DELETE' and endpoint.startswith('schedule/')
        number = int(endpoint.split('/')[1])
        FakeSchedule.tasks = [t for t in FakeSchedule.tasks if t['id'] != number]
        return 204, b''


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
                     'crm_sha256': remote.row_digest(remote.crm_rows()), 'counts': {'all': 0},
                     'folders': [], 'jobs': []}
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
        class FakeAPI(FakeSchedule):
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
             patch.object(remote, 'no_bot_processes'), \
             patch.object(remote, 'jobs_stopped', side_effect=nullcontext):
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
            remote.restore(self.saved, self.plan, self.api(None))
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
            remote.restore(self.saved, self.plan, self.api(None))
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


class PublicVerificationTests(unittest.TestCase):
    USA = ('<html><body><div class="ey">US</div><h1>US</h1><nav><a href="/video/usa.html#lots">США</a></nav>'
           + 'x'*300 + '</body></html>')

    def response(self,request,timeout):
        url=request.full_url
        if '/video/usa/' in url:
            raise urllib.error.HTTPError(url,404,'Not Found',{},BytesIO(b''))
        body=self.USA if url.endswith('/usa.html') else '<html><body>'+'x'*300+'</body></html>'
        response=BytesIO(body.encode())
        response.url=url;response.status=200
        return response

    def test_exact_canonical_pages_and_gone_files(self):
        with patch.object(controller.urllib.request,'urlopen',side_effect=self.response) as fetch:
            result=controller.public_verify(None,'a'*64,'b'*64,{})
        self.assertEqual(result,{**{path:'PASS' for path in controller.EXPECTED},
                                 **{path:'GONE' for path in controller.GONE_URLS}})
        self.assertEqual(fetch.call_count,len(controller.EXPECTED)+len(controller.GONE_URLS))

    def test_lots_still_on_the_page_is_not_success(self):
        def old(request,timeout):
            response=BytesIO(self.USA.replace('<nav>','<dialog id="kl-card"></dialog><nav>').encode())
            response.url=request.full_url;response.status=200
            return response
        with patch.object(controller.urllib.request,'urlopen',side_effect=old):
            with self.assertRaisesRegex(RuntimeError,'PUBLIC_CHANGE_MISSING:/video/usa.html'):
                controller.public_verify(None,'a'*64,'b'*64,{})

    def test_tariffs_still_served_is_not_success(self):
        def served(request,timeout):
            if '/video/usa/' in request.full_url:
                response=BytesIO(b'{}');response.url=request.full_url;response.status=200
                return response
            return self.response(request,timeout)
        with patch.object(controller.urllib.request,'urlopen',side_effect=served):
            with self.assertRaisesRegex(RuntimeError,'PUBLIC_FILE_STILL_SERVED:/video/usa/tariffs.json'):
                controller.public_verify(None,'a'*64,'b'*64,{})

    def test_redirect_is_not_success(self):
        def wrong(*args,**kwargs):
            response=self.response(*args,**kwargs);response.url='https://www.uaart.com.ua/'
            return response
        with patch.object(controller.urllib.request,'urlopen',side_effect=wrong):
            with self.assertRaisesRegex(RuntimeError,'PUBLIC_CANONICAL_HEALTH'):
                controller.public_verify(None,'a'*64,'b'*64,{})

    def test_network_failure_propagates(self):
        with patch.object(controller.urllib.request,'urlopen',side_effect=urllib.error.URLError('offline')):
            with self.assertRaises(urllib.error.URLError):
                controller.public_verify(None,'a'*64,'b'*64,{})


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



class RemovalTests(unittest.TestCase):
    """The whole release on a copy of the live page and a server-like tree: preview, install, verify, rollback."""
    HERE = Path(__file__).resolve().parent
    DATA = {'usa_costs.py': b'# costs', 'usa_tariffs_sync.py': b'# tariffs copy', 'usa_ticker_job.py': b'# job',
            '__pycache__/usa_costs.cpython-310.pyc': b'pyc', '__pycache__/ua_other.cpython-310.pyc': b'other pyc',
            'video/usa/tariffs.json': b'{"supplier":1}', 'video/usa/usa-calc.js': b'calc', 'video/usa/lots.json': b'{}',
            'video/usa/feed.json': b'{}', 'video/usa/gallery/46089254.json': b'[]', 'video/usa/lots/46089254-a.jpg': b'jpg',
            'usa_auction/__init__.py': b'', 'usa_auction/job.py': b'# collector',
            'usa_auction/__pycache__/job.cpython-310.pyc': b'pyc', 'usa_auction_data/state.json': b'{"listings":{}}',
            'video/korea.html': b'<html>korea</html>', 'video/korea/lots.json': b'{"korea":1}'}
    JOBS = [{'id': 1606891, 'command': 'python3.10 /home/Carix/usa_tariffs_sync.py', 'interval': 'daily', 'hour': 2,
             'minute': 17, 'enabled': True, 'description': 'UA ART USA tariffs (weekly copy)'},
            {'id': 1607343, 'command': 'python3.10 /home/Carix/usa_ticker_job.py', 'interval': 'hourly', 'hour': None,
             'minute': 21, 'enabled': True, 'description': 'UA ART USA lots'},
            {'id': 1576351, 'command': 'python3.10 /home/Carix/korea_ticker_job.py', 'interval': 'hourly', 'hour': None,
             'minute': 5, 'enabled': True, 'description': 'UA ART home ticker (Korea auctions)'}]

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        patcher = patch.object(remote, 'ROOT', self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        (self.root/'video').mkdir()
        (self.root/'video/usa.html').write_bytes((self.HERE/'fixtures'/'usa_live.html').read_bytes())
        for name, value in self.DATA.items():
            (self.root/name).parent.mkdir(parents=True, exist_ok=True)
            (self.root/name).write_bytes(value)
        for name in ('start_safe.py', 'run_all.py', 'team_bot.py', 'lead_bot.py', 'db.py', 'publication_fence.py',
                     'ua_public_freshness.py', 'ua_site_counters.py', 'catalog_design_guard.py', 'cars_schema.py',
                     'stranica.py', 'master_card.py', 'publish_transaction_guard.py'):
            (self.root/name).write_bytes(b'# protected ' + name.encode())
        with sqlite3.connect(self.root/'crm.db') as connection:
            connection.execute('CREATE TABLE cars(id INTEGER PRIMARY KEY, vin TEXT)')
            connection.execute("INSERT INTO cars VALUES(1,'VIN-PRESERVED')")
        FakeSchedule.tasks = [dict(j) for j in self.JOBS]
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
        self.work = self.root/'work'
        self.plan = remote.prepare(self.work, FakeAPI(None))
        self.manifest = {'plan': self.plan, 'plan_sha256': sha(canonical(self.plan)), 'run_id': '123'}

    def snapshot(self):
        return {str(p.relative_to(self.root)): (p.read_bytes(), p.stat().st_mode)
                for p in sorted(self.root.rglob('*')) if p.is_file() and 'work' not in p.parts}

    def lifecycle(self, mode):
        with patch.object(remote, 'API', self.api), \
             patch.object(remote, 'load_backup', return_value=(self.work, self.manifest)), \
             patch.object(remote, 'writer_exclusion', side_effect=nullcontext), \
             patch.object(remote, 'no_bot_processes'), \
             patch.object(remote, 'jobs_stopped', side_effect=nullcontext):
            return remote.lifecycle(mode, '123', self.manifest['plan_sha256'], 'a'*64)

    def test_preview_plans_exactly_the_supplier_and_the_lots(self):
        value = remote.smoke(self.work)
        self.assertEqual((value['lots_gone'], value['kept'], value['deterministic']), (1, 1, 1))
        self.assertEqual(value['removed'], ['__pycache__/usa_costs.cpython-310.pyc', 'usa_costs.py',
                                            'usa_tariffs_sync.py', 'usa_ticker_job.py'])
        self.assertEqual(self.plan['folders'], ['video/usa', 'usa_auction', 'usa_auction_data'])
        self.assertEqual(value['folders']['video/usa']['files'], 6)
        self.assertEqual(value['jobs'], ['python3.10 /home/Carix/usa_tariffs_sync.py',
                                         'python3.10 /home/Carix/usa_ticker_job.py'])
        self.assertEqual(self.snapshot(), self.tree)          # the preview changes nothing

    def test_install_removes_everything_and_rollback_gives_it_back(self):
        result = self.lifecycle('install')
        self.assertTrue(result['installed'], result)
        for gone in ('usa_costs.py', 'usa_tariffs_sync.py', 'usa_ticker_job.py', '__pycache__/usa_costs.cpython-310.pyc',
                     'video/usa', 'usa_auction', 'usa_auction_data'):
            self.assertFalse((self.root/gone).exists(), gone)
        page = (self.root/'video/usa.html').read_text(encoding='utf-8')
        self.assertNotIn('Зараз на торгах у США', page)
        self.assertIn('usa.html#lots', page)
        for kept in ('__pycache__/ua_other.cpython-310.pyc', 'video/korea.html', 'video/korea/lots.json'):
            self.assertEqual((self.root/kept).read_bytes(), self.DATA[kept])
        self.assertEqual([t['id'] for t in FakeSchedule.tasks], [1576351])   # only the two US tasks removed
        self.assertEqual(remote.crm_rows(), [{'id': 1, 'vin': 'VIN-PRESERVED'}])
        self.assertTrue((self.work/'journal-install.json').exists())
        result = self.lifecycle('rollback')
        self.assertTrue(result['restored'], result)
        self.assertEqual(self.snapshot(), self.tree)          # every byte and mode back
        restored = {t['command']: {k: t[k] for k in ('interval', 'hour', 'minute', 'enabled', 'description')}
                    for t in FakeSchedule.tasks}
        for job in self.JOBS:
            self.assertEqual(restored[job['command']],
                             {k: job[k] for k in ('interval', 'hour', 'minute', 'enabled', 'description')})
        self.assertEqual(self.events, [False, True, False, True])

    def test_failure_while_removing_folders_restores_all(self):
        original = remote.remove_folders
        def broken(directory):
            (self.root/'video/usa/feed.json').unlink()
            raise OSError('injected disk error')
        with patch.object(remote, 'remove_folders', side_effect=broken):
            result = self.lifecycle('install')
        self.assertEqual(result['status'], 'FAIL')
        self.assertTrue(result['crm_resume']['enabled'])
        self.assertEqual(self.snapshot(), self.tree)
        self.assertEqual(len(FakeSchedule.tasks), 3)
        self.assertIs(remote.remove_folders, original)

    def test_new_file_in_a_removed_folder_stops_the_install_and_is_kept(self):
        def newer(directory, plan):
            digest = original(directory, plan)
            (self.root/'video/usa/lots/new.jpg').write_bytes(b'arrived after the copy')
            return digest
        original = remote.snapshot
        with patch.object(remote, 'snapshot', side_effect=newer):
            result = self.lifecycle('install')
        self.assertEqual(result['status'], 'FAIL')
        self.assertEqual((self.root/'video/usa/lots/new.jpg').read_bytes(), b'arrived after the copy')
        self.assertTrue((self.root/'video/usa/tariffs.json').exists())
        self.assertEqual(len(FakeSchedule.tasks), 3)

    def test_unknown_file_in_video_usa_stops_the_preview(self):
        (self.root/'video/usa/owner-photo.jpg').write_bytes(b'?')
        with self.assertRaisesRegex(remote.DeploymentError, 'UNKNOWN_USA_ENTRY:owner-photo.jpg'):
            remote.prepare(self.root/'work2', self.api(None))

    def test_link_inside_a_removed_folder_stops_the_preview(self):
        (self.root/'usa_auction_data/link').symlink_to(self.root/'crm.db')
        with self.assertRaisesRegex(remote.DeploymentError, 'LINK_IN_FOLDER'):
            remote.prepare(self.root/'work2', self.api(None))


if __name__ == '__main__':
    unittest.main()

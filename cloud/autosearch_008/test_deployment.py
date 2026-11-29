"""Recovery rehearsal against temporary files and a temporary CRM database."""
from contextlib import nullcontext
from io import BytesIO
import json
import os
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

    def test_removed_file_goes_and_comes_back(self):
        remote.atomic(self.root/'old_desk.py', b'old desk')
        remote.atomic(self.saved/'before'/'old_desk.py', b'old desk')
        self.plan['files']['old_desk.py'] = {'before': sha(b'old desk'), 'after': None, 'mode': 0o644}
        self.plan_sha = sha(canonical(self.plan))
        self.manifest.update(plan=self.plan, plan_sha256=self.plan_sha)
        self.assertTrue(self.lifecycle('install')['installed'])
        self.assertFalse((self.root/'old_desk.py').exists())
        self.assertTrue(self.lifecycle('rollback')['restored'])
        self.assertEqual((self.root/'old_desk.py').read_bytes(), b'old desk')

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

    def test_sync_state_counts_ua115_failures(self):
        (self.root/'.crm_public_sync_state.json').write_text(json.dumps({'last_success': {'code': 'UA-0012'}, 'retry': {
            '10': {'count': 3, 'error': 'BASE_PUBLISH_FAILED:UA-0004 (UA115_UNAPPROVED_EXTERNAL_HOST:UA-0004:www.googletagmanager.com)'},
            '11': {'count': 1, 'error': 'other'}}}))
        self.assertEqual(remote.sync_state(), {'retry_cards': 2, 'ua115_retries': 1, 'last_success': {'code': 'UA-0012'}})

    def test_planned_page_is_not_protected_data(self):
        (self.root/'video').mkdir()
        (self.root/'video/index.html').write_bytes(b'home')
        (self.root/'video/katalog.html').write_bytes(b'catalog')
        pages = remote.protected_data({'files': {'video/index.html': {}}})['pages_and_pending_ledger']
        self.assertEqual(list(pages), ['video/katalog.html'])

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
    body = (b'<html><script>fetch("/api/auction/alerts/seen")</script><script id="ua-manager-v5-js"></script>'
            + b'x'*300 + b'</html>')

    def response(self, request, timeout):
        response = BytesIO(self.body)
        response.url = request.full_url; response.status = 200
        return response

    def test_exact_canonical_pages(self):
        with patch.object(controller.urllib.request, 'urlopen', side_effect=self.response):
            self.assertEqual(controller.public_verify(None, 'a'*64, 'b'*64, {}), {p: 'PASS' for p in controller.EXPECTED})

    def test_slow_answer_is_retried(self):
        answers = [TimeoutError('slow')]
        def slow_once(request, timeout):
            if answers:
                raise answers.pop()
            return self.response(request, timeout)
        with patch.object(controller.urllib.request, 'urlopen', side_effect=slow_once), \
             patch.object(controller.time, 'sleep') as sleep:
            self.assertEqual(controller.public_verify(None, 'a'*64, 'b'*64, {}), {p: 'PASS' for p in controller.EXPECTED})
        sleep.assert_called_once_with(15)

    def test_redirect_is_not_success(self):
        def wrong(*args, **kwargs):
            response = self.response(*args, **kwargs); response.url = 'https://www.uaart.com.ua/'
            return response
        with patch.object(controller.urllib.request, 'urlopen', side_effect=wrong):
            with self.assertRaisesRegex(RuntimeError, 'PUBLIC_CANONICAL_HEALTH'):
                controller.public_verify(None, 'a'*64, 'b'*64, {})


class WebappTests(unittest.TestCase):
    def test_reload_waits_for_the_new_web_code(self):
        answers = iter(['ERROR:down', 'absent', 'login_api'])
        with patch.object(controller, 'intake_field', side_effect=lambda: next(answers)), \
             patch.object(controller.time, 'sleep'):
            value = controller.reload_and_check(SimpleNamespace(reload_webapp=lambda: None), 'install')
        self.assertEqual(value, {'reload': 'PASS', 'intake_check': 'login_api'})

    def test_the_code_endpoint_goes_after_a_rollback(self):
        self.assertEqual(controller.INTAKE_FIELD, {'install': 'login_api', 'rollback': 'login_api'})

    def test_old_cabinet_must_be_gone(self):
        self.assertEqual(controller.ABSENT, {'/video/kabinet.html': 'ua-manager-v4'})
        self.assertEqual(controller.EXPECTED['/video/kabinet.html'], 'id="ua-manager-v5-js"')

    def test_code_endpoint_answers(self):
        def answer(code, body):
            def raise_it(request, timeout):
                self.assertTrue(request.full_url.endswith('/api/auction/alerts/tgcode'))
                raise urllib.error.HTTPError(request.full_url, code, 'x', {}, BytesIO(body))
            return raise_it
        with patch.object(controller.urllib.request, 'urlopen', side_effect=answer(401, b'{"error": "login"}')):
            self.assertEqual(controller.intake_field(), 'login_api')
        with patch.object(controller.urllib.request, 'urlopen', side_effect=answer(404, b'{"error": "not_found"}')):
            self.assertEqual(controller.intake_field(), 'absent')
        with patch.object(controller.urllib.request, 'urlopen', side_effect=answer(500, b'{}')):
            self.assertEqual(controller.intake_field(), 'unexpected_500')


class BundleNameTests(unittest.TestCase):
    def test_every_bundled_file_passes_the_server_unpacker(self):
        """deployment_bootstrap accepts only [a-z_]+.py|.sql (AUTOSEARCH2 preview 2026-11-17 failed on «cabinet_v1.py»)."""
        import re
        names = [p.name for p in Path(controller.HERE).iterdir() if p.is_file() and p.suffix in ('.py', '.sql')]
        self.assertEqual([n for n in names if not re.fullmatch(r'[a-z_]+\.(?:py|sql)', n)], [])


class BotPauseTests(unittest.TestCase):
    def test_bot_stop_and_start_wait_480_seconds(self):
        """USA-PAGE-INSTALL 2026-11-28 fell on a 120 s stop wait: both directions wait 480 s."""
        import inspect
        import deployment_transport
        source = inspect.getsource(deployment_transport.API.set_bot)
        self.assertIn('time.monotonic()+480', source)
        self.assertNotIn('else 120', source)


def installed_page():
    """video/kabinet.html as AUTOSEARCH6-INSTALL-R2 left it: v3 out of the 004 page, v4 in (same as its builder)."""
    import importlib.util
    here = Path(controller.HERE).parent

    def load(path, name):
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    old = load(here/'autosearch_004/cabinet_old.py', 'cabinet_old_004')
    v4 = load(here/'autosearch_006/cabinet_manager.py', 'cabinet_v4_006')
    page = (here/'autosearch_004/fixtures/kabinet_live.html').read_text(encoding='utf-8')
    for part in (old.SECTION, old.STYLE, old.SCRIPT):
        page = page.replace(part, '')
    return v4.cabinet(page).encode('utf-8')


WHERE = {'ua_lot_alerts_web.py': 'autosearch_006', 'ua_site_managers_bot.py': 'autosearch_006',
         'ua_site_managers_join.py': 'autosearch_007', 'ua_menu_extra.py': 'auction_home_001',
         'ua_auction_clients_view.py': 'auction_no_deposit_001', 'ua_lot_alerts_view.py': 'autosearch_003',
         'ua_site_managers_view.py': 'autosearch_004', 'ua_lot_alerts.py': 'autosearch_004',
         'ua_site_managers.py': 'autosearch_004', 'ua_site_login_note.py': 'autosearch_006',
         'ua_work_tg.py': 'autosearch_006', 'ua_full_access.py': 'staff_crm_owner_001'}


def installed_sources():
    """The installed files (the packages that installed them) and the pinned dependencies."""
    here = Path(controller.HERE).parent
    import candidate_builder as builder
    source = {name: (here/WHERE[name]/name).read_bytes() for name in builder.SOURCE_SHA256 if name in WHERE}
    source[builder.CABINET] = installed_page()
    return source, {name: (here/WHERE[name]/name).read_bytes() for name in builder.DEPENDENCY_SHA256}


class CandidateTests(unittest.TestCase):
    def test_build_from_installed_versions(self):
        import candidate_builder as builder
        source, dependencies = installed_sources()
        candidate = builder.build(source, dependencies)
        self.assertEqual(sorted(candidate), ['ua_auction_clients_view.py', 'ua_lot_alerts_view.py', 'ua_lot_alerts_web.py',
                                             'ua_menu_extra.py', 'ua_site_managers_bot.py', 'ua_site_managers_join.py',
                                             'ua_site_managers_view.py', 'ua_site_roles.py', 'video/kabinet.html'])
        for name, value in candidate.items():
            if name.endswith('.py'):
                compile(value, name, 'exec')
        for name in builder.RENAMES:  # what the CRM bot shows; other files only mention it in comments
            self.assertNotIn('Клиенты аукциона', candidate[name].decode('utf-8'), name)
        self.assertIn("HOME = ('🤝 Оптовые клиенты', 'ac:home')", candidate['ua_auction_clients_view.py'].decode('utf-8'))
        page = candidate['video/kabinet.html'].decode('utf-8')
        self.assertEqual(page.count('id="ua-manager-v5-js"'), 1)
        self.assertEqual(page.count('id="mr-boss"'), 1)
        self.assertNotIn('ua-manager-v4', page)
        source['ua_menu_extra.py'] += b' '
        with self.assertRaisesRegex(ValueError, 'INPUT_HASH'):
            builder.build(source, dependencies)

    def test_only_the_cabinet_changes_on_the_page(self):
        import cabinet_manager
        import candidate_builder as builder
        source, dependencies = installed_sources()
        page = builder.build(source, dependencies)['video/kabinet.html'].decode('utf-8')
        for part in (cabinet_manager.SECTION, cabinet_manager.STYLE, cabinet_manager.SCRIPT):
            page = page.replace(part, '')
        self.assertEqual(sha(page.encode('utf-8')), builder.CABINET_BEFORE)

    def test_a_changed_live_label_stops_the_rename(self):
        import candidate_builder as builder
        with self.assertRaisesRegex(ValueError, 'RENAME_UNEXPECTED'):
            builder.rename('ua_menu_extra.py', "AUCTION = ('🔨 Клиенты аукциона', 'ac:home')")


class SmokeVerdictTests(unittest.TestCase):
    GOOD = {'both_logins': True, 'admins': 1, 'admin_sees': ['issued', 'team'], 'team': 3,
            'issued': [['Смоук', 'Второй Тест', 'new'], ['Артём', 'Смоук Тест', 'new'],
                       ['установка', 'Артём Бровинский', 'new']], 'other_sees_admin': False,
            'labels': ['🤝 Оптовые клиенты', '🤝 Оптовые клиенты', '← Оптовые клиенты', '← Оптовые клиенты'],
            'roles_job': 1, 'join_handlers': 3}

    def run_smoke(self, value, page='<script id="ua-manager-v5-js"></script><div id="mr-boss"></div>'):
        result = SimpleNamespace(returncode=0, stdout=json.dumps(value) + '\n', stderr='STAGE start 0.1s\n')
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder)/'after'/'video').mkdir(parents=True)
            (Path(folder)/'after'/'video'/'kabinet.html').write_text(page, encoding='utf-8')
            with patch.object(remote.subprocess, 'run', return_value=result):
                return remote.smoke(Path(folder))

    def test_good_result_passes_and_a_failure_is_named_first(self):
        self.assertEqual(self.run_smoke(dict(self.GOOD))['stages'], ['STAGE start 0.1s'])
        with self.assertRaisesRegex(remote.DeploymentError, r'^SMOKE_RESULT:other_sees_admin,team:'):
            self.run_smoke(dict(self.GOOD, other_sees_admin=True, team=1))

    def test_old_cabinet_on_the_page_fails(self):
        with self.assertRaisesRegex(remote.DeploymentError, r'^SMOKE_RESULT:cabinet:'):
            self.run_smoke(dict(self.GOOD), page='<script id="ua-manager-v4-js"></script>')


class IssueTests(unittest.TestCase):
    def test_passwords_are_issued_once_per_install(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder)/'backups'/('a'*64)).mkdir(parents=True)
            out = SimpleNamespace(returncode=0, stdout='{"owner": true, "alexander": true, "owner_chats": 1, "sent": 1}\n',
                                  stderr='')
            with patch.object(remote, 'HERE', Path(folder)), \
                 patch.object(remote.subprocess, 'run', return_value=out) as run:
                first = remote.issue('a'*64)
                again = remote.issue('a'*64)
            self.assertEqual(run.call_count, 1)
            self.assertEqual(first, again)
            self.assertEqual((first['issued'], first['sent']), (True, 1))
            self.assertEqual(run.call_args.args[0][-1], remote.OWNER_PHONE)

    def test_a_failure_is_recorded_not_retried(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder)/'backups'/('b'*64)).mkdir(parents=True)
            out = SimpleNamespace(returncode=1, stdout='', stderr='SystemExit: NO_OWNER_CHAT\n')
            with patch.object(remote, 'HERE', Path(folder)), patch.object(remote.subprocess, 'run', return_value=out):
                self.assertEqual(remote.issue('b'*64), {'issued': False, 'error': 'SystemExit: NO_OWNER_CHAT'})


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

#!/usr/bin/env python3
"""The USA-CLEAN candidate: only usa_auction/views.py of the collector USA-MAX-INSTALL-20261219-R4 installed changes,
zipped flat and rebuilt on the server; refused unless every installed file is as that install left it."""
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder  # noqa: E402
import deployment_transport  # noqa: E402
import release_constants  # noqa: E402

RESTORED = HERE.parent / 'usa_max_001'  # the package USA-MAX-INSTALL-20261219-R4 installed
FIXED = {'usa_auction/views.py'}
USA_LAUNCHER = (b'"""Hourly PythonAnywhere task: the USA lots of IAAI\'s open pages (usa_auction.job)."""\n'
                b'import sys\n\nfrom usa_auction import job\n\nsys.exit(job.main())\n')


def installed():
    """The files as USA-MAX-INSTALL-20261219-R4 left them (its package here and the launcher USA-RESTORE wrote)."""
    source = {name: (RESTORED / name).read_bytes() for name in candidate_builder.INSTALLED_SHA256
              if name != 'usa_ticker_job.py'}
    source['usa_ticker_job.py'] = USA_LAUNCHER
    return source


class FakeAPI:
    def __init__(self):
        self.files = {}

    def upload(self, path, payload):
        self.files[path] = payload


class CandidateTests(unittest.TestCase):
    def bundle(self):
        api = FakeAPI()
        digest = deployment_transport.upload_package(api)
        self.assertEqual(set(api.files), {deployment_transport.INBOX + '/usamax-' + digest + '.zip',
                                          deployment_transport.INBOX + '/usamax_bootstrap.py'})
        return zipfile.ZipFile(io.BytesIO(api.files[deployment_transport.INBOX + '/usamax-' + digest + '.zip']))

    def test_zip_carries_only_the_replaced_modules_flat(self):
        names = self.bundle().namelist()
        self.assertEqual(sorted(n for n in names if n.startswith('uauc_')),
                         ['uauc_views.py'])
        self.assertFalse(any(n.startswith('kauc_') or 'test_usa_auction' in n for n in names))
        self.assertTrue(all('/' not in name for name in names))

    def test_candidate_is_the_new_views_only(self):
        archive = self.bundle()
        with tempfile.TemporaryDirectory() as folder:
            for name in archive.namelist():
                (Path(folder) / name).write_bytes(archive.read(name))
            files = candidate_builder.build(installed(), {}, here=Path(folder), sha=deployment_transport.sha)
        self.assertEqual(set(files), FIXED)
        for name, value in files.items():
            self.assertEqual(value, (HERE / name).read_bytes())
            compile(value, name, 'exec')
        self.assertFalse(any(candidate_builder.is_page(name) for name in files))

    def test_installed_hashes_are_the_usa_max_r4_install(self):
        """state/receipts/USA-MAX-INSTALL-20261219-R4.json code_sha256 (the five modules it replaced) and
        USA-RESTORE-INSTALL-20261219.json (__init__.py, usa_ticker_job.py, unchanged since): the collector today."""
        receipts = HERE.parents[1] / 'state' / 'receipts'
        r4 = receipts / 'USA-MAX-INSTALL-20261219-R4.json'
        modules = {'usa_auction/%s.py' % n for n in ('fetch', 'job', 'pages', 'selection', 'views')}
        if r4.exists():
            self.assertEqual(json.loads(r4.read_bytes())['code_sha256'],
                             {n: candidate_builder.INSTALLED_SHA256[n] for n in modules})
        restore = receipts / 'USA-RESTORE-INSTALL-20261219.json'
        if restore.exists():
            code = json.loads(restore.read_bytes())['code_sha256']
            for name in set(candidate_builder.INSTALLED_SHA256) - modules:
                self.assertEqual(code[name], candidate_builder.INSTALLED_SHA256[name], name)
        self.assertEqual({name: deployment_transport.sha(value) for name, value in installed().items()},
                         candidate_builder.INSTALLED_SHA256)

    def test_only_views_differs_from_the_install(self):
        live = installed()
        for name in sorted(n for n in live if n.startswith('usa_auction/')):
            self.assertEqual((HERE / name).read_bytes() != live[name], name in FIXED, name)

    def test_other_installed_file_is_refused(self):
        for name in sorted(candidate_builder.INSTALLED_SHA256):
            source = installed()
            source[name] += b'# edited'
            with self.assertRaisesRegex(ValueError, 'USA_INSTALLED_COLLECTOR_UNEXPECTED'):
                candidate_builder.build(source, {}, sha=deployment_transport.sha)

    def test_module_names_and_server_prefix(self):
        for path in HERE.rglob('*.py'):
            self.assertRegex(path.name, r'^[a-z_]+\.py$')
        for name in ('deployment_transport.py', 'deployment_bootstrap.py', 'deployment_remote.py'):
            text = (HERE / name).read_text(encoding='utf-8')
            for old in ('usarestore', 'ulfix6', "'usa restore '", 'kauc_'):
                self.assertNotIn(old, text)
        self.assertIn("/usamax-", (HERE / 'deployment_transport.py').read_text(encoding='utf-8'))
        self.assertIn("prefix='.usamax-'", (HERE / 'deployment_remote.py').read_text(encoding='utf-8'))

    def test_health_checks_are_pages_that_open_before_the_install(self):
        """cloud/coordinator.md (27.11): health_checks only list pages that open before the install; none is new."""
        self.assertEqual(release_constants.HEALTH_CHECKS, tuple('https://www.uaart.com.ua/video/%s.html' % n
                                                                 for n in ('index', 'usa', 'korea')))
        import deployment_controller
        self.assertEqual(set(deployment_controller.EXPECTED), {'/video/%s.html' % p for p in ('index', 'korea', 'usa')})

    def test_no_task_is_created_or_removed_and_outputs_stay(self):
        """Only the USA hourly task's minute moves (run_soon); a rollback removes no USA output; no Korea code."""
        transport = (HERE / 'deployment_transport.py').read_text(encoding='utf-8')
        remote = (HERE / 'deployment_remote.py').read_text(encoding='utf-8')
        for text in (transport, remote):
            self.assertNotIn("'POST', 'schedule/'", text)
            self.assertNotIn("'DELETE', 'schedule/", text)
            self.assertNotIn('korea_ticker_job.py', text)
            self.assertNotIn('korea_auction/', text)
            self.assertNotIn('remove_collector', text)
        self.assertEqual(deployment_transport.USA_JOB_COMMAND, 'python3.10 /home/Carix/usa_ticker_job.py')

    def test_install_request_sizes(self):
        source = (HERE / 'make_release.py').read_text(encoding='utf-8')
        self.assertIn("'storage_required_bytes': 1073741824,", source)   # 1 GiB: ~0.8 MB of photos a lot x 500
        self.assertIn("'action': 'replace'", source)
        self.assertIn('coordinator session (session_012KEXaZx6gDbXtgCqsfJVf5)', source)
        self.assertIn('USA-MAX-INSTALL-20261219-R4', source)

    def test_release_constants(self):
        self.assertEqual((release_constants.PREVIEW_TASK, release_constants.INSTALL_TASK, release_constants.PACKAGE),
                         ('USA-CLEAN-PREFLIGHT-20261221', 'USA-CLEAN-INSTALL-20261221', 'cloud/usa_clean_001'))


if __name__ == '__main__':
    unittest.main()

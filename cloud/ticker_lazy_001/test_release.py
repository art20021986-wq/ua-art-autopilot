"""The TICKER-LAZY-001 candidate: only korea_auction/ticker.py changes (loading="lazy" on every card picture), zipped
flat and rebuilt on the server; refused unless ticker.py, country_tabs.py and fuel.py are as USA-PAGE-INSTALL-20261128-R2
left them."""
import io
import json
from pathlib import Path
import sys
import unittest
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder  # noqa: E402
import deployment_transport  # noqa: E402

PAGE = HERE.parent / 'usa_page_install_001' / 'korea_auction'  # USA-PAGE-INSTALL-20261128-R2: ticker.py
KOREA = HERE.parent / 'usa_lots_fix_005' / 'korea_auction'  # __init__.py, country_tabs.py, fuel.py as installed
FIXED = {'korea_auction/ticker.py'}


def installed():
    """The files as USA-PAGE-INSTALL-20261128-R2 leaves them (their packages here)."""
    return {name: ((PAGE if name == 'korea_auction/ticker.py' else KOREA) / name.split('/')[1]).read_bytes()
            for name in candidate_builder.INSTALLED_SHA256}


class FakeAPI:
    def __init__(self):
        self.files = {}

    def upload(self, path, payload):
        self.files[path] = payload


class CandidateTests(unittest.TestCase):
    def bundle(self):
        api = FakeAPI()
        digest = deployment_transport.upload_package(api)
        return zipfile.ZipFile(io.BytesIO(api.files[deployment_transport.INBOX + '/tklazy1-' + digest + '.zip']))

    def test_zip_carries_only_the_ticker_flat(self):
        names = self.bundle().namelist()
        self.assertEqual(sorted(n for n in names if n.startswith('kauc_')), ['kauc_ticker.py'])
        self.assertFalse(any(n.startswith('uauc_') for n in names))
        self.assertTrue(all('/' not in name for name in names))

    def test_candidate_is_the_ticker_only(self):
        archive = self.bundle()
        unpacked = Path(self._tmp())
        for name in archive.namelist():
            (unpacked / name).write_bytes(archive.read(name))
        files = candidate_builder.build(installed(), {}, here=unpacked, sha=deployment_transport.sha)
        self.assertEqual(set(files), FIXED)
        self.assertEqual(set(files) - set(candidate_builder.SOURCE_FILES), set())  # nothing new on the server
        self.assertEqual(files['korea_auction/ticker.py'], (HERE / 'korea_auction/ticker.py').read_bytes())
        self.assertFalse(any(candidate_builder.is_page(name) for name in files))

    def test_installed_hashes_are_the_usa_page_install(self):
        """USA-PAGE-INSTALL-20261128-R2's receipt (state/receipts): the live ticker.py."""
        receipt = HERE.parents[1] / 'state' / 'receipts' / 'USA-PAGE-INSTALL-20261128-R2.json'
        if receipt.exists():
            live = json.loads(receipt.read_bytes())['code_sha256']['korea_auction/ticker.py']
            self.assertEqual(candidate_builder.INSTALLED_SHA256['korea_auction/ticker.py'], live)
        self.assertEqual({name: deployment_transport.sha(value) for name, value in installed().items()},
                         candidate_builder.INSTALLED_SHA256)

    def test_only_the_picture_attribute_changes(self):
        """Each card picture gets loading="lazy" before decoding="async"; nothing else in the ticker differs."""
        old = installed()['korea_auction/ticker.py'].decode('utf-8')
        new = (HERE / 'korea_auction/ticker.py').read_text(encoding='utf-8')
        tag = 'width="240" height="180" %sdecoding="async">'
        self.assertEqual(old.count(tag % ''), 4)
        self.assertEqual(new.count(tag % 'loading="lazy" '), 4)
        self.assertEqual(new.count('<img '), old.count('<img '))
        self.assertEqual(new.replace(tag % 'loading="lazy" ', tag % ''), old)

    def test_other_installed_file_is_refused(self):
        for name in candidate_builder.INSTALLED_SHA256:
            source = installed()
            source[name] += b'# edited'
            with self.assertRaisesRegex(ValueError, 'KOREA_INSTALLED_TICKER_UNEXPECTED'):
                candidate_builder.build(source, {}, sha=deployment_transport.sha)

    def test_module_names_and_server_prefix(self):
        for path in HERE.rglob('*.py'):
            self.assertRegex(path.name, r'^[a-z_]+\.py$')
        for name in ('deployment_transport.py', 'deployment_bootstrap.py', 'deployment_remote.py'):
            text = (HERE / name).read_text(encoding='utf-8')
            for old in ('ulots1', 'ulfix6', 'uauc_', "'usa lots '"):
                self.assertNotIn(old, text)
        self.assertIn("/tklazy1-", (HERE / 'deployment_transport.py').read_text(encoding='utf-8'))
        self.assertIn("prefix='.tklazy1-'", (HERE / 'deployment_remote.py').read_text(encoding='utf-8'))

    def test_pre_install_health_checks_only_existing_pages(self):
        """cloud/coordinator.md (27.11): health_checks only list pages that open before the install; none is new here."""
        source = (HERE / 'make_release.py').read_text(encoding='utf-8')
        checks = source[source.index("'health_checks':"):source.index("'production_required': True")]
        self.assertEqual(sorted(checks.count('/video/%s.html' % p) for p in ('index', 'korea', 'japan', 'usa', 'podbor')),
                         [1] * 5)
        self.assertEqual(checks.count('https://'), 5)
        import deployment_controller
        self.assertEqual(set(deployment_controller.EXPECTED), {'/video/%s.html' % p for p in (
            'index', 'korea', 'japan', 'usa', 'katalog', 'podbor')})

    def test_no_task_is_created_or_removed_and_outputs_stay(self):
        """Only the USA hourly task's minute moves (run_soon); a rollback removes no USA output."""
        transport = (HERE / 'deployment_transport.py').read_text(encoding='utf-8')
        remote = (HERE / 'deployment_remote.py').read_text(encoding='utf-8')
        for text in (transport, remote):
            self.assertNotIn("'POST', 'schedule/'", text)
            self.assertNotIn("'DELETE', 'schedule/", text)
            self.assertNotIn('korea_ticker_job.py', text)
            self.assertNotIn('rmtree(generated', text)
        self.assertEqual(deployment_transport.USA_JOB_COMMAND, 'python3.10 /home/Carix/usa_ticker_job.py')

    def test_release_constants(self):
        import release_constants
        self.assertEqual((release_constants.PREVIEW_TASK, release_constants.INSTALL_TASK, release_constants.PACKAGE),
                         ('TICKER-LAZY-PREVIEW-20261130-R2', 'TICKER-LAZY-INSTALL-20261130', 'cloud/ticker_lazy_001'))

    def _tmp(self):
        import tempfile
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        return directory.name


if __name__ == '__main__':
    unittest.main()

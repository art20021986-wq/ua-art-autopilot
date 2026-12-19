#!/usr/bin/env python3
"""USA-RESTORE candidate: the collector zipped flat and rebuilt on the server is byte for byte the one last installed
(USA-LOTS-FIX6-INSTALL-20261128), with the launcher USA-LOTS-INSTALL-20261127 wrote; nothing removed for good comes back."""
import hashlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder as cb  # noqa: E402
import deployment_transport  # noqa: E402
import release_constants  # noqa: E402


def sha(data):
    return hashlib.sha256(data).hexdigest()


class FakeAPI:
    def __init__(self):
        self.files = {}

    def upload(self, path, payload):
        self.files[path] = payload


class CandidateTests(unittest.TestCase):
    def bundle(self):
        api = FakeAPI()
        digest = deployment_transport.upload_package(api)
        self.assertEqual(set(api.files), {deployment_transport.INBOX + '/usarestore-' + digest + '.zip',
                                          deployment_transport.INBOX + '/usarestore_bootstrap.py'})
        return zipfile.ZipFile(io.BytesIO(api.files[deployment_transport.INBOX + '/usarestore-' + digest + '.zip']))

    def test_zip_is_flat_and_carries_the_collector(self):
        names = self.bundle().namelist()
        self.assertEqual(sorted(n for n in names if n.startswith('uauc_')),
                         ['uauc___init__.py', 'uauc_fetch.py', 'uauc_job.py', 'uauc_pages.py', 'uauc_selection.py',
                          'uauc_views.py'])
        self.assertTrue(all('/' not in n for n in names))
        self.assertFalse(any('test_usa_auction' in n or n.startswith('kauc_') for n in names))

    def test_server_build_is_exactly_the_last_installed_collector(self):
        archive = self.bundle()
        with tempfile.TemporaryDirectory() as folder:
            for name in archive.namelist():
                (Path(folder) / name).write_bytes(archive.read(name))
            files = cb.build(Path(folder), sha=sha)
        self.assertEqual({name: sha(value) for name, value in files.items()}, cb.RESTORED_SHA256)
        for name in cb.USA_MODULES:
            self.assertEqual(files['usa_auction/%s.py' % name], (HERE / 'usa_auction' / (name + '.py')).read_bytes())
        self.assertEqual(files['usa_ticker_job.py'], cb.LAUNCHER_SOURCE)

    def test_a_changed_module_is_refused(self):
        archive = self.bundle()
        with tempfile.TemporaryDirectory() as folder:
            for name in archive.namelist():
                (Path(folder) / name).write_bytes(archive.read(name))
            (Path(folder) / 'uauc_job.py').write_bytes(b'# other\n')
            with self.assertRaisesRegex(ValueError, 'USA_RESTORE_CANDIDATE_UNEXPECTED'):
                cb.build(Path(folder), sha=sha)

    def test_nothing_removed_for_good_comes_back(self):
        names = set(cb.RESTORED_SHA256) | set(cb.OUTPUTS) | set(cb.ABSENT)
        for gone in ('usa_costs.py', 'usa_tariffs_sync.py', 'video/usa/tariffs.json', 'video/usa/usa-calc.js',
                     'video/usa.html', 'video/usa'):
            self.assertNotIn(gone, names)
        self.assertFalse(any(n.startswith('korea_auction') for n in names))
        self.assertEqual(cb.JOB_COMMAND, 'python3.10 /home/Carix/usa_ticker_job.py')

    def test_release_names(self):
        self.assertEqual(release_constants.PREVIEW_TASK, 'USA-RESTORE-PREFLIGHT-20261219')
        self.assertEqual(release_constants.INSTALL_TASK, 'USA-RESTORE-INSTALL-20261219')
        self.assertEqual(release_constants.PACKAGE, 'cloud/usa_lots_restore_001')
        self.assertEqual(release_constants.HEALTH_CHECKS, tuple('https://www.uaart.com.ua/video/%s.html' % n
                                                                 for n in ('index', 'usa', 'korea')))


if __name__ == '__main__':
    unittest.main()

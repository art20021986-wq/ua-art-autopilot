#!/usr/bin/env python3
"""Release-specific checks: the pinned input, the tail on the live source and the preview comparison (HOME-PK-LINK-001)."""
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch

import candidate_builder
import deployment_remote as remote
import edits
import ua_home_pk_link as link

HERE = Path(__file__).resolve().parent
LIVE = (HERE / 'fixtures/site_ge_inject.txt').read_bytes()
HOME = (HERE / 'fixtures/index.html').read_text(encoding='utf-8')


class BuildTests(unittest.TestCase):
    def test_fixture_is_the_pinned_live_source(self):
        candidate = candidate_builder.build({edits.INJECT: LIVE, 'video/index.html': HOME.encode()}, {})
        self.assertEqual(sorted(candidate), ['site_ge_inject.py', 'ua_home_pk_link.py', 'video/index.html'])
        with self.assertRaisesRegex(ValueError, 'INPUT_HASH'):
            candidate_builder.build({edits.INJECT: LIVE + b'#', 'video/index.html': HOME.encode()}, {})

    def test_tail_on_the_live_source(self):
        result = edits.inject(LIVE)
        compile(result, edits.INJECT, 'exec')
        self.assertEqual(result[:len(LIVE.rstrip(b'\n'))], LIVE.rstrip(b'\n'))
        self.assertTrue(result.endswith(b'return ua_home_pk_link.apply(_ua_home_pk_link_base_inject(source))\n'))
        with self.assertRaisesRegex(ValueError, 'INJECT_SHAPE'):
            edits.inject(result)

    def test_home_must_change(self):
        with self.assertRaisesRegex(ValueError, 'HOME_NOT_CHANGED'):
            candidate_builder.build({edits.INJECT: LIVE, 'video/index.html': link.apply(HOME).encode()}, {})


class CompareTests(unittest.TestCase):
    def test_accepts_one_block(self):
        new = link.apply(HOME)
        value = remote.compare(HOME, new, link, {'video/index.html': new}, {'video/index.html': HOME})
        self.assertTrue(value['writer_one_block'] and value['writer_only_block'])
        self.assertTrue(all(value['pages']['video/index.html'].values()))

    def test_refuses_anything_else(self):
        new = link.apply(HOME)
        for written, page in ((HOME, new), (new.replace('</body>', '<p>x</p></body>'), new),
                              (new, new.replace('</body>', '<p>x</p></body>')), (new + link.BLOCK, new)):
            with self.assertRaisesRegex(remote.DeploymentError, 'SMOKE_RESULT'):
                remote.compare(HOME, written, link, {'video/index.html': page}, {'video/index.html': HOME})

    def test_smoke_child_writes_nothing(self):
        self.assertIn('RLIMIT_FSIZE, (0, 0)', remote.SMOKE)
        self.assertNotIn('crm.db', remote.SMOKE)
        compile(remote.SMOKE, 'smoke', 'exec')
        done = types.SimpleNamespace(stdout='x\n{"html": "<p>"}', stderr='', returncode=0)
        with patch.object(remote.subprocess, 'run', return_value=done) as run:
            self.assertEqual(remote.inject_home('/a'), '<p>')
        self.assertEqual(run.call_args.args[0][:3], ['python3.10', '-B', '-c'])
        failed = types.SimpleNamespace(stdout='', stderr='Traceback: boom', returncode=1)
        with patch.object(remote.subprocess, 'run', return_value=failed), \
                self.assertRaisesRegex(remote.DeploymentError, 'SMOKE:Traceback: boom'):
            remote.inject_home('')


class AfterInstallTests(unittest.TestCase):
    def test_pages_check(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'ua_home_pk_link.py').write_bytes((HERE / 'ua_home_pk_link.py').read_bytes())
            (root / 'video').mkdir()
            (root / 'video/index.html').write_text(link.apply(HOME), encoding='utf-8')
            with patch.object(remote, 'ROOT', root):
                self.assertEqual(remote.pages_check(), {'home_link': 1})
                (root / 'video/index.html').write_text(HOME, encoding='utf-8')
                with self.assertRaisesRegex(remote.DeploymentError, 'PAGES_CHECK'):
                    remote.pages_check()


class StorageTests(unittest.TestCase):
    def test_du_race_is_measured_again(self):
        raced = types.SimpleNamespace(stdout='5\t/home/Carix\n', stderr="du: cannot access '/tmp/x': No such file", returncode=1)
        done = types.SimpleNamespace(stdout='5\t/home/Carix\n7\t/tmp\n', stderr='', returncode=0)
        with patch.object(remote.subprocess, 'run', side_effect=[raced, done]) as run, patch.object(remote.time, 'sleep'):
            self.assertEqual(remote.account_used_bytes(), 12)
        self.assertEqual(run.call_count, 2)
        with patch.object(remote.subprocess, 'run', return_value=raced), patch.object(remote.time, 'sleep'), \
                self.assertRaisesRegex(remote.DeploymentError, 'ACCOUNT_USAGE'):
            remote.account_used_bytes()


if __name__ == '__main__':
    unittest.main()

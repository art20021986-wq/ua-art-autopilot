#!/usr/bin/env python3
"""Release-specific checks: the pinned input, the tail on the live source and the preview comparison (PIDKLUCH-001)."""
import json
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch

import candidate_builder
import deployment_remote as remote
import edits
import test_pidkluch
import ua_pidkluch

HERE = Path(__file__).resolve().parent
LIVE = (HERE / 'fixtures/ua_seo_landings.txt').read_bytes()


class BuildTests(unittest.TestCase):
    def test_builder_pins_the_live_module(self):
        with self.assertRaisesRegex(ValueError, 'INPUT_HASH'):
            candidate_builder.build({edits.LANDINGS: LIVE}, {})  # the fixture is the sanitized probe copy

    def test_tail_on_the_live_source(self):
        result = edits.landings(LIVE)
        compile(result, edits.LANDINGS, 'exec')
        self.assertEqual(result[:len(LIVE.rstrip(b'\n'))], LIVE.rstrip(b'\n'))
        self.assertTrue(result.endswith(b'_ua_pidkluch_base_pages(*args, **kwargs).items()}\n'))
        with self.assertRaisesRegex(ValueError, 'LANDINGS_SHAPE'):
            edits.landings(result)

    def test_build(self):
        with patch.object(candidate_builder, 'LIVE_SHA256', {}):
            candidate = candidate_builder.build({edits.LANDINGS: LIVE}, {})
        self.assertEqual(sorted(candidate), ['ua_pidkluch.py', 'ua_seo_landings.py'])


def live_build():
    sha = {name: 'a' for name in ('index.html', 'seo/ua/x.html')}
    sha.update({name: 'h' + name for name in remote.HUBS})
    return {'sha': sha, 'hubs': {test_pidkluch.HUB_UK: test_pidkluch.UK, test_pidkluch.HUB_RU: test_pidkluch.RU},
            'disk': {test_pidkluch.HUB_UK: test_pidkluch.UK, test_pidkluch.HUB_RU: test_pidkluch.RU}}


def candidate_build(live):
    new = json.loads(json.dumps(live))
    for name in remote.HUBS:
        new['hubs'][name] = ua_pidkluch.apply(name, live['hubs'][name])
        new['sha'][name] = 'new'
    return new


class CompareTests(unittest.TestCase):
    def test_accepts_the_approved_edit(self):
        live = live_build()
        value = remote.compare(live, candidate_build(live), ua_pidkluch)
        self.assertEqual(value['other_changed'], [])
        for hub in value['hubs'].values():
            self.assertTrue(all(hub.values()), hub)

    def test_refuses_any_other_change(self):
        live = live_build()
        new = candidate_build(live)
        new['sha']['seo/ua/x.html'] = 'b'
        with self.assertRaisesRegex(remote.DeploymentError, 'SMOKE_RESULT'):
            remote.compare(live, new, ua_pidkluch)
        new = candidate_build(live)
        new['hubs'][test_pidkluch.HUB_UK] += '<p>extra</p>'
        with self.assertRaisesRegex(remote.DeploymentError, 'SMOKE_RESULT'):
            remote.compare(live, new, ua_pidkluch)
        new = candidate_build(live)
        del new['sha']['index.html']
        with self.assertRaisesRegex(remote.DeploymentError, 'SMOKE_PAGE_SET'):
            remote.compare(live, new, ua_pidkluch)

    def test_unchanged_hub_is_refused(self):
        live = live_build()
        with self.assertRaisesRegex(remote.DeploymentError, 'SMOKE_RESULT'):
            remote.compare(live, json.loads(json.dumps(live)), ua_pidkluch)

    def test_build_pages_runs_without_writes(self):
        self.assertIn('RLIMIT_FSIZE, (0, 0)', remote.SMOKE)
        self.assertNotIn('crm.db', remote.SMOKE)
        self.assertNotIn('write', remote.SMOKE.replace('write_bytecode', ''))
        compile(remote.SMOKE, 'smoke', 'exec')
        done = types.SimpleNamespace(stdout='x\n{"sha": {}}', stderr='', returncode=0)
        with patch.object(remote.subprocess, 'run', return_value=done) as run:
            self.assertEqual(remote.build_pages('/a'), {'sha': {}})
        self.assertEqual(run.call_args.args[0][:3], ['python3.10', '-B', '-c'])
        self.assertEqual(run.call_args.args[0][-2:], list(remote.HUBS))
        failed = types.SimpleNamespace(stdout='', stderr='Traceback: boom', returncode=1)
        with patch.object(remote.subprocess, 'run', return_value=failed), \
                self.assertRaisesRegex(remote.DeploymentError, 'SMOKE:Traceback: boom'):
            remote.build_pages('')


class AfterInstallTests(unittest.TestCase):
    def test_refresh_runs_the_existing_writer_under_the_fence(self):
        for part in ('publication_fence(timeout=60)', 'ua_seo_index.refresh('):
            self.assertIn(part, remote.REFRESH)
        compile(remote.REFRESH, 'refresh', 'exec')
        done = types.SimpleNamespace(stdout='PASS\n', stderr='', returncode=0)
        with patch.object(remote.subprocess, 'run', return_value=done):
            self.assertEqual(remote.refresh()['status'], 'PASS')

    def test_pages_check(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'ua_pidkluch.py').write_bytes((HERE / 'ua_pidkluch.py').read_bytes())
            for name, source in ((test_pidkluch.HUB_UK, test_pidkluch.UK), (test_pidkluch.HUB_RU, test_pidkluch.RU)):
                (root / 'video' / name).parent.mkdir(parents=True, exist_ok=True)
                (root / 'video' / name).write_text(ua_pidkluch.apply(name, source), encoding='utf-8')
            with patch.object(remote, 'ROOT', root):
                self.assertEqual(remote.pages_check(), {'hubs': sorted(ua_pidkluch.PAGES)})
                (root / 'video' / test_pidkluch.HUB_RU).write_text(test_pidkluch.RU, encoding='utf-8')
                with self.assertRaisesRegex(remote.DeploymentError, 'TITLE:ru,SECTION:ru,KA:ru'):
                    remote.pages_check()


if __name__ == '__main__':
    unittest.main()

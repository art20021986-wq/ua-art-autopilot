#!/usr/bin/env python3
"""Release-specific checks: the block on cars_ui.py and the preview smoke (GLOVIS-LOTTE-001 step 1)."""
import json
from pathlib import Path
import types
import unittest
from unittest.mock import patch

import candidate_builder
import deployment_remote as remote
import edit_cars_ui

HERE = Path(__file__).resolve().parent
GOOD = {'owner': ['cards_cars', 'auction_login'], 'manager': ['cards_cars'], 'groups': [-10002, -10002, -10002],
        'block': 1, 'logins_path': '/home/Carix/auction_logins.json'}


class BuildTests(unittest.TestCase):
    def test_block_on_the_live_shape(self):
        source = (HERE / 'fixture_cars_ui.txt').read_bytes()
        result = candidate_builder.build({'cars_ui.py': source}, {})
        compile(result['cars_ui.py'], 'cars_ui.py', 'exec')
        self.assertEqual(result['cars_ui.py'][:len(source.rstrip(b'\n'))], source.rstrip(b'\n'))  # only appended
        self.assertEqual(set(result), {'cars_ui.py', 'ua_auction_login.py'})
        with self.assertRaisesRegex(ValueError, 'ALREADY_INSTALLED'):
            edit_cars_ui.build(result['cars_ui.py'])

    def test_refuses_without_hooks(self):
        with self.assertRaisesRegex(ValueError, 'HOOKS_MISSING'):
            edit_cars_ui.build(b'def register(app):\n    pass\n')


class SmokeTests(unittest.TestCase):
    def run_smoke(self, stdout, returncode=0):
        result = types.SimpleNamespace(stdout=stdout, stderr='Traceback: boom', returncode=returncode)
        with patch.object(remote.subprocess, 'run', return_value=result) as run:
            value = remote.smoke(remote.Path('/tmp/x'))
        self.assertEqual(run.call_args.args[0][:3], ['python3.10', '-B', '-c'])
        return value

    def test_accepts_expected_result(self):
        self.assertEqual(self.run_smoke('noise\n' + json.dumps(GOOD)), GOOD)

    def test_rejects_failure_or_wrong_result(self):
        with self.assertRaisesRegex(remote.DeploymentError, 'SMOKE:Traceback: boom'):
            self.run_smoke('', 1)
        for key, value in (('owner', ['cards_cars']), ('manager', ['cards_cars', 'auction_login']), ('groups', [0]),
                           ('block', 2), ('logins_path', '/tmp/x.json')):
            with self.assertRaisesRegex(remote.DeploymentError, 'SMOKE_RESULT'):
                self.run_smoke(json.dumps({**GOOD, key: value}))

    def test_smoke_reads_no_crm_and_writes_nothing(self):
        self.assertIn('RLIMIT_FSIZE, (0, 0)', remote.SMOKE)
        self.assertNotIn('crm.db', remote.SMOKE)


if __name__ == '__main__':
    unittest.main()

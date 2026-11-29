#!/usr/bin/env python3
"""Release-specific checks: the candidate (pinned ua_new_car_bot.py + five new modules) and the preview smoke."""
import json
from pathlib import Path
import types
import unittest
from unittest.mock import patch

import candidate_builder
import deployment_remote as remote
from release_constants import NEW_MODULES

HERE = Path(__file__).resolve().parent
INSTALLED = HERE.parent / 'crm_new_car_vin_005' / 'ua_new_car_bot.py'  # the live file (VIN-MVS-INSTALL-20261117)
GOOD = {'telegram': '21.6', 'run_once_user_id': True, 'photo': [100, 45], 'mirrored_red_right': True, 'missing': {},
        'cars_ui': [], 'enqueue_args': ['card_id', 'target', 'file_id', 'actor_id', 'tag', 'unique_id', 'message_id'],
        'key_file': True, 'draft': {'vin': 'NE12-212514'}, 'missing_required': [], 'clean_keeps': [], 'groups': [-2, -1]}


class BuildTests(unittest.TestCase):
    def test_candidate_from_the_installed_file(self):
        result = candidate_builder.build({'ua_new_car_bot.py': INSTALLED.read_bytes()}, {})
        self.assertEqual(set(result), {'ua_new_car_bot.py'} | set(NEW_MODULES))
        for name, value in result.items():
            compile(value, name, 'exec')
        self.assertIn(b"'ncv:jp'", result['ua_new_car_bot.py'])

    def test_refuses_another_installed_version(self):
        with self.assertRaisesRegex(ValueError, 'INPUT_HASH:ua_new_car_bot.py'):
            candidate_builder.build({'ua_new_car_bot.py': INSTALLED.read_bytes() + b'\n'}, {})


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
        for key, value in (('run_once_user_id', False), ('photo', [100, 50]), ('mirrored_red_right', False),
                           ('missing', {'photo_card': ['create_card']}), ('cars_ui', ['_v165_spool_drain']),
                           ('enqueue_args', ['card_id']), ('draft', {'vin': ''}), ('missing_required', ['color']),
                           ('groups', [-1])):
            with self.assertRaisesRegex(remote.DeploymentError, 'SMOKE_RESULT'):
                self.run_smoke(json.dumps({**GOOD, key: value}))

    def test_smoke_reads_no_crm_sends_nothing_and_writes_nothing(self):
        self.assertIn('RLIMIT_FSIZE, (0, 0)', remote.SMOKE)
        self.assertNotIn('crm.db', remote.SMOKE)
        self.assertIn('call=lambda body: reply', remote.SMOKE)  # no AI request
        self.assertNotIn('send_message', remote.SMOKE)


if __name__ == '__main__':
    unittest.main()

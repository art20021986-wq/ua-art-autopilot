#!/usr/bin/env python3
"""Release-specific checks: pinned input and the preview smoke (CRM-CLIENTS-OFF)."""
import json
import types
import unittest
from unittest.mock import patch

import candidate_builder
import deployment_remote as remote

GOOD = {'menus': {'ROLE_OWNER': ['cards_cars', 'home_photo', 'ac:home', 'staff_list'], 'ROLE_ADMIN': ['cards_cars', 'ac:home'],
                  'ROLE_MANAGER': ['cards_cars', 'ac:home']}, 'menu_file': True}


class BuildTests(unittest.TestCase):
    def test_builder_pins_the_live_modules(self):
        self.assertEqual(candidate_builder.SOURCE_FILES, ('ua_menu_extra.py',))
        self.assertEqual(set(candidate_builder.DEPENDENCY_SHA256), {'team_bot.py', 'cars_ui.py'})
        with self.assertRaisesRegex(ValueError, 'INPUT_HASH'):
            candidate_builder.build({'ua_menu_extra.py': b'other'}, {})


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
        bad = ({**GOOD, 'menu_file': False},
               {**GOOD, 'menus': {**GOOD['menus'], 'ROLE_OWNER': ['cards_cars', 'cards_clients', 'ac:home']}},
               {**GOOD, 'menus': {**GOOD['menus'], 'ROLE_ADMIN': ['cards_cars']}},
               {**GOOD, 'menus': {**GOOD['menus'], 'ROLE_MANAGER': ['cards_cars', 'ac:home', 'staff_list']}},
               {'menu_file': True, 'menus': {'ROLE_OWNER': ['ac:home']}})
        for value in bad:
            with self.assertRaisesRegex(remote.DeploymentError, 'SMOKE_RESULT'):
                self.run_smoke(json.dumps(value))

    def test_smoke_reads_no_crm_and_writes_nothing(self):
        self.assertIn('RLIMIT_FSIZE, (0, 0)', remote.SMOKE)
        self.assertNotIn('crm.db', remote.SMOKE)
        self.assertNotIn('write', remote.SMOKE)


if __name__ == '__main__':
    unittest.main()

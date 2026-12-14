#!/usr/bin/env python3
"""Release-specific checks: pinned inputs and the preview smoke (BOTCRM-CLIENTS-OFF)."""
import json
import types
import unittest
from unittest.mock import patch

import candidate_builder
import deployment_remote as remote

GOOD = {'home_datas': ['ac:list', 'ac:days', 'ac:mgrs', 'menu'], 'view_file': True, 'has_new_const': False,
        'bot_has_create_branch': False, 'bot_has_cancel_list': True, 'bot_has_bid_answer': True}


class BuildTests(unittest.TestCase):
    def test_builder_pins_the_live_modules(self):
        self.assertEqual(set(candidate_builder.SOURCE_FILES),
                         {'ua_auction_clients_bot.py', 'ua_auction_clients_view.py'})
        self.assertEqual(candidate_builder.DEPENDENCY_SHA256, {})
        with self.assertRaisesRegex(ValueError, 'INPUT_HASH'):
            candidate_builder.build({'ua_auction_clients_bot.py': b'x', 'ua_auction_clients_view.py': b'y'}, {})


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
        bad = ({**GOOD, 'view_file': False},
               {**GOOD, 'home_datas': ['ac:new', 'ac:list', 'ac:days', 'ac:mgrs', 'menu']},
               {**GOOD, 'has_new_const': True},
               {**GOOD, 'bot_has_create_branch': True},
               {**GOOD, 'bot_has_cancel_list': False},
               {**GOOD, 'bot_has_bid_answer': False},
               {**GOOD, 'home_datas': ['ac:list', 'ac:days']})
        for value in bad:
            with self.assertRaisesRegex(remote.DeploymentError, 'SMOKE_RESULT'):
                self.run_smoke(json.dumps(value))

    def test_smoke_reads_no_crm_and_writes_nothing(self):
        self.assertIn('RLIMIT_FSIZE, (0, 0)', remote.SMOKE)
        self.assertNotIn('crm.db', remote.SMOKE)
        self.assertNotIn('clients.db', remote.SMOKE)


if __name__ == '__main__':
    unittest.main()

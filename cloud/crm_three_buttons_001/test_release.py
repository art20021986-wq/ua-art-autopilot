#!/usr/bin/env python3
"""Release-specific checks: pinned input, the tail on the live source and the preview smoke (CRM-REVIEW-LINK-001)."""
import json
from pathlib import Path
import types
import unittest
from unittest.mock import patch

import candidate_builder
import deployment_remote as remote
import edit_crm_orders

HERE = Path(__file__).resolve().parent
GOOD = {'tail': True, 'register_uses_callback': True, 'stage_before_delivered': 'ukraine', 'becomes_delivered': True,
        'other_stage': False, 'text_has_link': True}


class BuildTests(unittest.TestCase):
    def test_builder_pins_the_live_module(self):
        self.assertEqual(candidate_builder.SOURCE_FILES, ('ua_crm_orders.py',))
        with self.assertRaisesRegex(ValueError, 'INPUT_HASH'):
            candidate_builder.build({'ua_crm_orders.py': b'other'}, {})

    def test_tail_on_the_live_source(self):
        source = (HERE / 'fixture_ua_crm_orders.txt').read_bytes()
        result = edit_crm_orders.build(source)
        compile(result, 'ua_crm_orders.py', 'exec')
        self.assertEqual(result[:len(source.rstrip(b'\n'))], source.rstrip(b'\n'))
        self.assertEqual(result.count(b'async def callback('), 2)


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
        for key, value in (('tail', False), ('register_uses_callback', False), ('becomes_delivered', False),
                           ('other_stage', True), ('text_has_link', False)):
            with self.assertRaisesRegex(remote.DeploymentError, 'SMOKE_RESULT'):
                self.run_smoke(json.dumps({**GOOD, key: value}))

    def test_smoke_reads_no_crm_and_writes_nothing(self):
        self.assertIn('RLIMIT_FSIZE, (0, 0)', remote.SMOKE)
        self.assertNotIn('crm.db', remote.SMOKE)
        self.assertNotIn('write', remote.SMOKE)


if __name__ == '__main__':
    unittest.main()

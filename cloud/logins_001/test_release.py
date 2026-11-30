#!/usr/bin/env python3
"""Release-specific checks: pinned input and the preview smoke (LOGINS-001)."""
import json
import types
import unittest
from unittest.mock import patch

import candidate_builder
import deployment_remote as remote

GOOD = {'file': True, 'copy': True, 'no_email': True, 'skips_mapped': True, 'register': True}


class BuildTests(unittest.TestCase):
    def test_builder_pins_the_live_modules(self):
        self.assertEqual(candidate_builder.SOURCE_FILES, ('ua_site_managers_join.py',))
        self.assertEqual(set(candidate_builder.DEPENDENCY_SHA256), {'ua_site_managers.py', 'ua_site_roles.py'})
        with self.assertRaisesRegex(ValueError, 'INPUT_HASH'):
            candidate_builder.build({'ua_site_managers_join.py': b'other'}, {})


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
        bad = tuple({**GOOD, key: False} for key in GOOD)
        for value in bad:
            with self.assertRaisesRegex(remote.DeploymentError, 'SMOKE_RESULT'):
                self.run_smoke(json.dumps(value))

    def test_known_hashes_only_and_no_password_in_the_receipt(self):
        for salt, digest in remote.KNOWN.values():
            self.assertEqual((len(bytes.fromhex(salt)), len(bytes.fromhex(digest))), (16, 32))
        self.assertIn('len(admins) != 1', remote.ISSUE)
        self.assertIn('set_password_hash', remote.ISSUE)
        self.assertNotIn('sendMessage', remote.ISSUE)
        self.assertNotIn('reset_password', remote.ISSUE)
        self.assertTrue(remote.ISSUE.split('print(')[-1].startswith("json.dumps({'owner': True, 'oleg': True"))

    def test_smoke_reads_no_crm_and_writes_nothing(self):
        self.assertIn('RLIMIT_FSIZE, (0, 0)', remote.SMOKE)
        self.assertNotIn('crm.db', remote.SMOKE)
        self.assertNotIn('write', remote.SMOKE)


if __name__ == '__main__':
    unittest.main()

#!/usr/bin/env python3
"""Release-specific checks: the candidate from the snapshots and the preview smoke (JAPAN-TERMS-001)."""
import json
import types
import unittest
from unittest.mock import patch

import candidate_builder
import deployment_remote as remote
from release_constants import NEW_MODULES
from test_terms import FILES, fixture

GOOD = {'cars': 30, 'korea_diff': [], 'japan_days': 111, 'japan_georgia': 21,
        'japan_text': 'После внесения предоплаты 500 $ автомобиль прибудет в Киев в течение 21 календарного дня.',
        'catalog_japan': '21 день до Киева считаются от фактического перехода в этап 3'}


class BuildTests(unittest.TestCase):
    def test_candidate(self):
        result = candidate_builder.build({name: fixture(name) for name in FILES}, {})
        self.assertEqual(set(result), set(FILES) | set(NEW_MODULES))
        for name, value in result.items():
            compile(value, name, 'exec')


class SmokeTests(unittest.TestCase):
    def run_smoke(self, stdout, returncode=0):
        result = types.SimpleNamespace(stdout=stdout, stderr='Traceback: boom', returncode=returncode)
        with patch.object(remote.subprocess, 'run', return_value=result) as run:
            value = remote.smoke(remote.Path('/tmp/x'))
        self.assertEqual(run.call_args.args[0][:3], ['python3.10', '-B', '-c'])
        return value

    def test_accepts_expected_result(self):
        self.assertEqual(self.run_smoke('noise\n' + json.dumps(GOOD, ensure_ascii=False)), GOOD)

    def test_rejects_failure_or_wrong_result(self):
        with self.assertRaisesRegex(remote.DeploymentError, 'SMOKE:Traceback: boom'):
            self.run_smoke('', 1)
        for key, value in (('korea_diff', ['stranica.py']), ('cars', 0), ('japan_days', 75), ('japan_georgia', 15),
                           ('japan_text', 'в течение 15 календарных дней'), ('catalog_japan', '15 дней до Киева')):
            with self.assertRaisesRegex(remote.DeploymentError, 'SMOKE_RESULT'):
                self.run_smoke(json.dumps({**GOOD, key: value}, ensure_ascii=False))

    def test_smoke_writes_nothing(self):
        self.assertIn('RLIMIT_FSIZE, (0, 0)', remote.SMOKE)
        self.assertIn("mode=ro", remote.SMOKE)


if __name__ == '__main__':
    unittest.main()

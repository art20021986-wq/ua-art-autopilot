#!/usr/bin/env python3
"""BOTCRM-REMOVE-CLIENT harness: the controller maps the two task ids to preview/apply, binds the
request by sha, enforces read-only scope and the expected write count, and writes evidence + receipt.
The transport only accepts the two modes."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import controller
import transport


def write_request(root, task, read_only):
    req = {'production_required': False, 'read_only': read_only, 'task_id': task, 'requested_min_class': 'STANDARD'}
    path = root / 'tasks' / 'requests' / ('%s.json' % task)
    path.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps(req, sort_keys=True, separators=(',', ':')).encode()
    path.write_bytes(body)
    return hashlib.sha256(body).hexdigest()


def env_for(root, task, sha, run_id='123'):
    return {'UAART_TASK_ID': task, 'UAART_RECEIPT_PATH': 'state/receipts/%s.json' % task,
            'UAART_REQUEST_PATH': 'tasks/requests/%s.json' % task, 'UAART_REQUEST_SHA256': sha,
            'UAART_RUN_ID': run_id, 'PYTHONANYWHERE_API_TOKEN': 'x'}


class FakeAPI:
    def __init__(self, report):
        self.report = report
        self.calls = []

    def run(self, mode, run_id, bundle_sha):
        self.calls.append((mode, run_id, bundle_sha))
        return self.report


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())

    def tearDown(self):
        import shutil
        shutil.rmtree(self.root, ignore_errors=True)

    def run_ok(self, task, read_only, report):
        sha = write_request(self.root, task, read_only)
        api = FakeAPI(report)
        receipt = controller.execute(env_for(self.root, task, sha), root=self.root, api=api,
                                     upload=lambda a: 'a' * 64)
        return receipt, api

    def test_preview_maps_to_preview_mode_and_writes_evidence(self):
        report = {'status': 'PASS', 'remote_write_count': 0, 'crm_write': False, 'clients_total': 3}
        receipt, api = self.run_ok('RMCLIENT-PREVIEW-20261210', True, report)
        self.assertEqual(api.calls[0][0], 'preview')
        self.assertEqual(receipt['status'], 'FINISHED')
        self.assertEqual(receipt['mode'], 'preview')
        self.assertFalse(receipt['crm_write'])
        self.assertTrue((self.root / 'state/receipts/RMCLIENT-PREVIEW-20261210.json').exists())
        self.assertTrue((self.root / controller.PACKAGE / 'RMCLIENT-PREVIEW-20261210.json').exists())

    def test_apply_maps_to_apply_mode_and_requires_one_write(self):
        report = {'status': 'PASS', 'remote_write_count': 1, 'crm_write': True, 'deleted': True}
        receipt, api = self.run_ok('RMCLIENT-APPLY-20261210', False, report)
        self.assertEqual(api.calls[0][0], 'apply')
        self.assertEqual(receipt['mode'], 'apply')
        self.assertTrue(receipt['crm_write'])
        self.assertEqual(receipt['remote_write_count'], 1)

    def test_read_only_scope_mismatch_is_rejected(self):
        sha = write_request(self.root, 'RMCLIENT-PREVIEW-20261210', False)  # preview must be read_only True
        with self.assertRaisesRegex(controller.ProbeError, 'READ_ONLY_SCOPE'):
            controller.execute(env_for(self.root, 'RMCLIENT-PREVIEW-20261210', sha), root=self.root,
                               api=FakeAPI({'status': 'PASS', 'remote_write_count': 0}), upload=lambda a: 'a' * 64)

    def test_remote_failure_is_raised(self):
        sha = write_request(self.root, 'RMCLIENT-APPLY-20261210', False)
        with self.assertRaisesRegex(controller.ProbeError, 'REMOTE_APPLY'):
            controller.execute(env_for(self.root, 'RMCLIENT-APPLY-20261210', sha), root=self.root,
                               api=FakeAPI({'status': 'FAIL', 'error': 'TARGET_COUNT:0'}), upload=lambda a: 'a' * 64)

    def test_apply_wrong_write_count_is_rejected(self):
        sha = write_request(self.root, 'RMCLIENT-APPLY-20261210', False)
        with self.assertRaisesRegex(controller.ProbeError, 'WRITE_COUNT'):
            controller.execute(env_for(self.root, 'RMCLIENT-APPLY-20261210', sha), root=self.root,
                               api=FakeAPI({'status': 'PASS', 'remote_write_count': 0}), upload=lambda a: 'a' * 64)


class TransportTests(unittest.TestCase):
    def test_only_preview_and_apply_modes(self):
        api = transport.API('token')
        with self.assertRaisesRegex(transport.TransportError, 'RUN_IDENTITY'):
            api.run('probe', '123', 'a' * 64)
        with self.assertRaisesRegex(transport.TransportError, 'RUN_IDENTITY'):
            api.run('apply', 'notnumeric', 'a' * 64)


if __name__ == '__main__':
    unittest.main()

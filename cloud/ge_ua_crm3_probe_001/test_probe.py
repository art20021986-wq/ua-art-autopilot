#!/usr/bin/env python3
"""GE-UA-CRM3-PROBE: GET-only report; writes only its evidence and receipt; never leaks the token."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402

TOKEN = 'secrettoken1234567890'
BUNDLE = 'logist3-' + 'a' * 64


class FakeAPI:
    def __init__(self, bot_enabled=True, files=None):
        self.calls = []
        self.bot_enabled = bot_enabled
        self.files = files or {}

    def json(self, endpoint, missing=False):
        self.calls.append(endpoint)
        if endpoint == 'always_on/%d/' % c.BOT_ID:
            return {'id': c.BOT_ID, 'enabled': self.bot_enabled, 'state': 'running' if self.bot_enabled else 'stopped',
                    'command': c.BOT_COMMAND}
        if endpoint == 'always_on/':
            return [{'id': c.BOT_ID, 'enabled': True, 'state': 'running', 'command': c.BOT_COMMAND},
                    {'id': 7, 'enabled': True, 'state': 'running', 'description': 'logistics entry install 1',
                     'command': 'python3.10 x/logist3_bootstrap.py --bundle a'}]
        if endpoint.startswith('files/path'):
            return {BUNDLE: {'type': 'directory'}, 'other': {}}
        raise AssertionError(endpoint)

    def file(self, path, missing=True):
        self.calls.append(path)
        if path in self.files:
            return self.files[path]
        if path.startswith('/home/Carix/video/'):
            return b'<script id="ua-logist-entry-v1-js"></script>'
        if missing:
            return None
        raise c.ProbeError('HTTP_404:files')


class ProbeTests(unittest.TestCase):
    TASK = 'GE-UA-CRM3-PROBE-20261215'

    def _env(self, root):
        request = root / ('tasks/requests/%s.json' % self.TASK)
        request.parent.mkdir(parents=True, exist_ok=True)
        request.write_text(json.dumps({'production_required': False}))
        return {'UAART_TASK_ID': self.TASK, 'UAART_RECEIPT_PATH': 'state/receipts/%s.json' % self.TASK,
                'UAART_REQUEST_PATH': 'tasks/requests/%s.json' % self.TASK, 'UAART_RUN_ID': '42',
                'UAART_REQUEST_SHA256': c.sha(request.read_bytes()), 'PYTHONANYWHERE_API_TOKEN': TOKEN}

    def test_report_and_receipt(self):
        journal = c.INBOX + '/' + BUNDLE + '/backups/' + c.BACKUP + '/journal-install.json'
        receipt = c.INBOX + '/' + BUNDLE + '/runs/' + c.RUN_ID + '/receipt-install.json'
        api = FakeAPI(files={journal: b'{"stage":"FINISHED","mode":"install","result":{"status":"FAIL"}}',
                             receipt: b'{"status":"FAIL","error":"X","mode":"install","run_id":"49448210675"}'})
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            out = c.execute(self._env(root), root=root, api=api)
            self.assertTrue(out['bot_running'])
            report = json.loads((root / out['evidence_path']).read_text())['probe']
            self.assertEqual(report['always_on']['count'], 2)
            self.assertTrue(report['always_on']['tasks'][1]['deploy_trigger'])
            bundle = report['inbox']['bundles']['a' * 12]
            self.assertEqual(bundle['install_journal']['stage'], 'FINISHED')
            self.assertEqual(bundle['receipts']['install']['status'], 'FAIL')
            self.assertIsNone(bundle['receipts']['rollback'])
            self.assertTrue(report['pages']['video/kabinet.html']['layer_v1'])
            self.assertNotIn(TOKEN, (root / out['evidence_path']).read_text())
            files = sorted(str(p.relative_to(root)) for p in root.rglob('*') if p.is_file())
            self.assertEqual(files, ['cloud/ge_ua_crm3_probe_001/20261215.json',
                                     'state/receipts/%s.json' % self.TASK, 'tasks/requests/%s.json' % self.TASK])

    def test_stopped_bot_is_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.assertFalse(c.execute(self._env(root), root=root, api=FakeAPI(bot_enabled=False))['bot_running'])

    def test_api_has_no_write_method(self):
        self.assertEqual([m for m in dir(c.ReadOnlyAPI) if not m.startswith('_')], ['file', 'get', 'json'])
        self.assertNotIn("method='POST'", Path(c.__file__).read_text())

    def test_identity_is_checked(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            env = dict(self._env(root), UAART_TASK_ID='OTHER-1')
            with self.assertRaisesRegex(c.ProbeError, 'IDENTITY'):
                c.execute(env, root=root, api=FakeAPI())


if __name__ == '__main__':
    unittest.main()

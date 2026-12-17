"""Tests for ADVADMIN2-CREDSEND: deliver zina/olya passwords to the owner's Telegram. No network."""
import hashlib
import json
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller  # noqa: E402

INBOX = controller.INBOX
CRED_PATH = INBOX + '/task/advadmin2-x/backups/y/advisor_credential.json'
CRED = {'zina': 'PW-zina-123', 'olya': 'PW-olya-456'}


class FakeAPI:
    def __init__(self):
        self.gets = []

    def request(self, method, endpoint, allowed=(200,)):
        self.gets.append(endpoint)
        if urllib.parse.quote(CRED_PATH, safe='/') in endpoint:
            return 200, json.dumps(CRED).encode()
        if urllib.parse.quote(controller.TOKEN_PATH, safe='/') in endpoint:
            return 200, b'TELEGRAM-BOT-TOKEN\n'
        return 404, b''


def make_env(root, task, install, request_bytes, run_id='50000000001'):
    (root / 'cloud/advisor_admin_002').mkdir(parents=True, exist_ok=True)
    (root / controller.INSTALL_RECEIPT).write_bytes(json.dumps(install).encode())
    req = 'tasks/requests/%s.json' % task
    (root / req).parent.mkdir(parents=True, exist_ok=True)
    (root / req).write_bytes(request_bytes)
    return {'UAART_TASK_ID': task, 'UAART_RECEIPT_PATH': 'state/receipts/%s.json' % task,
            'UAART_REQUEST_PATH': req, 'UAART_RUN_ID': run_id,
            'UAART_REQUEST_SHA256': hashlib.sha256(request_bytes).hexdigest()}


INSTALL_OK = {'advisor': {'issued': True, 'credential_path': CRED_PATH, 'logins': ['zina', 'olya']}}
REQ = json.dumps({'production_required': False}, sort_keys=True, separators=(',', ':')).encode()


class CredsendTest(unittest.TestCase):
    def setUp(self):
        self._real = controller.send_telegram
        self.sent = []
        controller.send_telegram = lambda token, chat, text: (self.sent.append((token, chat, text)) or (1000 + len(self.sent)))

    def tearDown(self):
        controller.send_telegram = self._real

    def test_sends_one_message_per_login_no_password_in_outputs(self):
        task = 'ADVADMIN2-CREDSEND-20261217'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = make_env(root, task, INSTALL_OK, REQ)
            receipt = controller.execute(env, root=root, api=FakeAPI())
            self.assertEqual(receipt['status'], 'FINISHED')
            self.assertEqual(sorted(receipt['logins']), ['olya', 'zina'])
            self.assertEqual(len(self.sent), 2)                       # one Telegram message per login
            chats = {c for _, c, _ in self.sent}
            self.assertEqual(chats, {controller.OWNER_ID})            # only the owner's DM
            blob = (root / ('state/receipts/%s.json' % task)).read_text() + \
                   (root / ('cloud/advadmin2_credsend_001/20261217.json')).read_text()
            for secret in ('PW-zina-123', 'PW-olya-456', 'TELEGRAM-BOT-TOKEN'):
                self.assertNotIn(secret, blob)                        # no password/token in repo outputs
            texts = ' '.join(t for _, _, t in self.sent)
            self.assertIn('Зина', texts); self.assertIn('Оля', texts)
            self.assertIn('PW-zina-123', texts); self.assertIn('PW-olya-456', texts)

    def test_not_issued_rejected(self):
        task = 'ADVADMIN2-CREDSEND-20261217'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = make_env(root, task, {'advisor': {'issued': False, 'error': 'x'}}, REQ)
            with self.assertRaises(controller.CredsendError):
                controller.execute(env, root=root, api=FakeAPI())

    def test_bad_credential_path_rejected(self):
        task = 'ADVADMIN2-CREDSEND-20261217'
        bad = {'advisor': {'issued': True, 'credential_path': '/etc/passwd', 'logins': ['zina']}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = make_env(root, task, bad, REQ)
            with self.assertRaises(controller.CredsendError):
                controller.execute(env, root=root, api=FakeAPI())

    def test_identity_mismatch_rejected(self):
        task = 'ADVADMIN2-CREDSEND-20261217'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = make_env(root, task, INSTALL_OK, REQ)
            env['UAART_REQUEST_SHA256'] = 'deadbeef'
            with self.assertRaises(controller.CredsendError):
                controller.execute(env, root=root, api=FakeAPI())


if __name__ == '__main__':
    unittest.main()

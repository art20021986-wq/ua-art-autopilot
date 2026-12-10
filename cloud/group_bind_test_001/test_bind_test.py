#!/usr/bin/env python3
"""BINDTEST: code_shape/reply_identity are PII-safe; controller writes evidence+receipt with the right scope."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import controller as c  # noqa: E402
import source_remote as remote  # noqa: E402


class ShapeTests(unittest.TestCase):
    def test_code_shape_no_value(self):
        shape = remote.code_shape('ab_cd-ef_GH12xyz')
        self.assertEqual(shape['len'], 16)
        self.assertIn('_', shape['markdown_chars'])
        self.assertNotIn('ab_cd-ef_GH12xyz', json.dumps(shape))  # value never present, only len/chars/hash

    def test_reply_identity_matches_and_hides_text(self):
        tc = {'bad_code': 'Невірний код'}
        cu = {'START_SCREEN': 'Ласкаво просимо до UA ART COMPANY — каталог нижче.'}
        self.assertEqual(remote.reply_identity('Невірний код', tc, cu).get('text_key_exact'), 'bad_code')
        self.assertTrue(remote.reply_identity('Вітаємо, Віталію!', tc, cu).get('welcome_prefix'))
        self.assertEqual(remote.reply_identity(cu['START_SCREEN'], tc, cu).get('client_ui_exact'), 'START_SCREEN')
        other = remote.reply_identity('щось інше', tc, cu)
        self.assertNotIn('text_key_exact', other)
        self.assertNotIn('щось інше', json.dumps(other, ensure_ascii=False))


class ControllerTests(unittest.TestCase):
    TASK = 'BINDTEST-20261209'

    def test_execute_writes_evidence_and_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            request = root / ('tasks/requests/%s.json' % self.TASK)
            request.parent.mkdir(parents=True)
            request.write_text(json.dumps({'production_required': False}))
            env = {'UAART_TASK_ID': self.TASK, 'UAART_RECEIPT_PATH': 'state/receipts/%s.json' % self.TASK,
                   'UAART_REQUEST_PATH': 'tasks/requests/%s.json' % self.TASK, 'UAART_RUN_ID': '42',
                   'UAART_REQUEST_SHA256': c.sha(request.read_bytes())}

            class Api:
                def run(self, mode, run_id, bundle):
                    return {'status': 'PASS', 'mode': mode, 'remote_write_count': 0}

                def request(self, method, endpoint, data=None, content_type=None, allowed=(200,), idempotent=False):
                    return 200, b'{"status": "running"}'

            receipt = c.execute(env, root=root, api=Api(), upload=lambda api: 'b' * 64)
            self.assertEqual(receipt['evidence_path'], 'cloud/group_bind_test_001/20261209.json')
            self.assertEqual(receipt['tests_scope'], 'GROUP_START_TRACE_NO_RESTART')
            self.assertEqual(receipt['rollback_ready_scope'], 'THROWAWAY_GROUP_DELETED')
            self.assertFalse(receipt['bot_restarted'])


if __name__ == '__main__':
    unittest.main()

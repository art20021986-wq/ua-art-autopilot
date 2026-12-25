#!/usr/bin/env python3
"""CHATMEMBER-PROBE: only read methods, tails only, no phone or token in the report."""
from pathlib import Path
import json
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import source_remote as remote  # noqa: E402


def fake(method, **params):
    assert method in remote.READ_METHODS
    if method == 'getMe':
        return {'ok': True, 'result': {'id': 77, 'username': 'UA_artcompany_LLC_bot'}}
    if params['chat_id'] == -1009998538:
        if method == 'getChat':
            return {'ok': True, 'result': {'type': 'supergroup', 'title': 'Secret Title'}}
        return {'ok': False, 'error_code': 400, 'description': 'Bad Request: member not found'}
    if method == 'getChat':
        return {'ok': True, 'result': {'type': 'group', 'permissions': {'can_send_messages': True}}}
    return {'ok': True, 'result': {'status': 'administrator'}}


class Tests(unittest.TestCase):
    def test_statuses_and_privacy(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'a.db'
            con = sqlite3.connect(path)
            con.executescript("CREATE TABLE contacts (id INTEGER, phone TEXT, chat_id INTEGER, logistics_group INTEGER);"
                              "INSERT INTO contacts VALUES (2, '+380991112233', -5000003874, -1009998538);"
                              "INSERT INTO contacts VALUES (3, '+380990000000', NULL, NULL);")
            con.commit()
            con.close()
            value = remote.report(path, call=fake)
        self.assertEqual(value['bot_username'], 'UA_artcompany_LLC_bot')
        self.assertEqual(len(value['contacts']), 1)
        entry = value['contacts'][0]
        self.assertEqual(entry['chat_id'], {'tail': '3874', 'exists': True, 'type': 'group',
                                            'bot_status': 'administrator', 'can_post': True})
        self.assertEqual(entry['logistics_group']['tail'], '8538')
        self.assertIn('member not found', entry['logistics_group']['member_error'])
        text = json.dumps(value)
        for secret in ('380991112233', 'Secret', '9998538', '5000003874'):
            self.assertNotIn(secret, text)

    def test_write_methods_refused(self):
        with self.assertRaises(ValueError):
            remote.telegram('x', 'sendMessage', chat_id=1, text='hi')


if __name__ == '__main__':
    unittest.main()

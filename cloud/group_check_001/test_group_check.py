#!/usr/bin/env python3
"""GROUPCHECK: flags only, nothing written; no phone, title or link in the report."""
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import source_remote as remote  # noqa: E402


class Alerts:
    def contacts(self):
        return [{'id': 1, 'phone': '+380000000000', 'chat_id': -5, 'chat_title': 'T', 'invite_link': 'https://t.me/+x',
                 'code': None}]

    def requests(self, contact_id=None):
        return [{'id': 9, 'welcomed': 1}]


class Tests(unittest.TestCase):
    def test_flags_only(self):
        with patch.object(remote, 'PHONE_SHA256', hashlib.sha256(b'+380000000000').hexdigest()):
            value = remote.report(Alerts())
        self.assertEqual((value['linked'], value['invite_link'], value['searches'], value['welcomed']), (True, True, 1, 1))
        text = json.dumps(value)
        for word in ('380000000000', 't.me', '"T"'):
            self.assertNotIn(word, text)


if __name__ == '__main__':
    unittest.main()

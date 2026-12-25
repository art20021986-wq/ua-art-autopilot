#!/usr/bin/env python3
"""BOTSTATE-PROBE: read-only counts; no phone or name in the report."""
from pathlib import Path
import json
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import source_remote as remote  # noqa: E402


class Tests(unittest.TestCase):
    def test_counts_only(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'a.db'
            con = sqlite3.connect(path)
            con.executescript("CREATE TABLE contacts (id INTEGER, phone TEXT, nick TEXT, chat_id INTEGER, name TEXT);"
                              "CREATE TABLE requests (id INTEGER, contact_id INTEGER, created_at TEXT, welcomed INTEGER);"
                              "CREATE TABLE posted (request_id INTEGER, lot_id TEXT, posted_at TEXT);"
                              "INSERT INTO contacts VALUES (1, '+380991112233', '', -1009998538, 'Secret Name');"
                              "INSERT INTO requests VALUES (5, 1, '2026-12-25T07:00:00+00:00', 0);")
            con.commit()
            con.close()
            value = remote.report(path)
        self.assertEqual(value['not_welcomed'][0]['request'], 5)
        self.assertEqual(value['not_welcomed'][0]['group_tail'], '8538')
        text = json.dumps(value)
        self.assertNotIn('380991112233', text)
        self.assertNotIn('Secret', text)


if __name__ == '__main__':
    unittest.main()

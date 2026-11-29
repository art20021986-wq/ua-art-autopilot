#!/usr/bin/env python3
"""TEST-IVAN-PROBE: finds the test client by name, reports no phone, writes nothing."""
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import source_remote as remote  # noqa: E402


class RemoteTests(unittest.TestCase):
    def test_found_without_phones_and_nothing_written(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            (home / 'auction_clients').mkdir()
            with sqlite3.connect(str(home / 'auction_clients/clients.db')) as db:
                db.execute('CREATE TABLE clients (id INTEGER PRIMARY KEY, phone, surname, name, created_at)')
                db.execute("INSERT INTO clients VALUES (1, '+380000000055', 'Тестовий', 'Іван', '2026-11-20')")
                db.execute("INSERT INTO clients VALUES (2, '+380000000056', 'Петров', 'Пётр', '2026-11-20')")
            with sqlite3.connect(str(home / 'auction_clients/alerts.db')) as db:
                db.execute('CREATE TABLE contacts (id INTEGER PRIMARY KEY, phone, name, nick, chat_id, created_at)')
                db.execute('CREATE TABLE requests (id INTEGER PRIMARY KEY, contact_id)')
                db.execute("INSERT INTO contacts VALUES (3, NULL, 'Иван', '@ivan_k5', -1, '2026-11-29')")
                db.execute('INSERT INTO requests VALUES (1, 3)')
            before = {p: p.read_bytes() for p in home.rglob('*') if p.is_file()}
            with patch.object(remote, 'HOME', home):
                value = remote.report()
            self.assertEqual([f['name'] for f in value['auction_clients']['found']], ['Тестовий Іван'])
            self.assertEqual(value['cabinet_clients']['found'][0]['requests'], 1)
            self.assertFalse(value['site_managers']['exists'])
            self.assertNotIn('380', json.dumps(value))
            self.assertEqual(before, {p: p.read_bytes() for p in home.rglob('*') if p.is_file()})


if __name__ == '__main__':
    unittest.main()

#!/usr/bin/env python3
"""BOTCRM-REMOVE-CLIENT core: preview is read-only; apply deletes exactly the one target
card under guards and leaves every other client and the separate managers.db untouched."""
from pathlib import Path
import sqlite3
import tempfile
import unittest

import client_delete as cd

SCHEMA = '''CREATE TABLE clients (
    phone TEXT PRIMARY KEY, surname TEXT NOT NULL, name TEXT NOT NULL, email TEXT NOT NULL, city TEXT NOT NULL,
    deposit_usd INTEGER NOT NULL, salt BLOB NOT NULL, password_hash BLOB NOT NULL, blocked INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL, created_by INTEGER NOT NULL, updated_at TEXT NOT NULL)'''

ROWS = [
    ('+380992222002', 'Боровинський', 'Артём', 'a@b', 'Київ', 0, '2026-11-20T10:00:00+00:00'),
    ('+380991112233', 'Петренко', 'Іван', 'i@b', 'Київ', 2000, '2026-11-21T10:00:00+00:00'),
    ('+380993334455', 'Коваль', 'Олег', 'o@b', 'Львів', 0, '2026-11-22T10:00:00+00:00'),
]


def make_db(path, rows):
    con = sqlite3.connect(path)
    con.execute(SCHEMA)
    con.executemany(
        'INSERT INTO clients (phone, surname, name, email, city, deposit_usd, salt, password_hash, blocked, '
        'created_at, created_by, updated_at) VALUES (?,?,?,?,?,?,?,?,0,?,?,?)',
        [(p, s, n, e, c, d, b'salt', b'hash', ca, 0, ca) for (p, s, n, e, c, d, ca) in rows])
    con.commit()
    con.close()


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.clients = self.dir / 'clients.db'
        self.managers = self.dir / 'managers.db'
        self.bids = self.dir / 'bids.db'
        make_db(self.clients, ROWS)
        # The owner is ALSO a manager (same phone) in the separate managers.db.
        make_db(self.managers, [('+380992222002', 'Боровинський', 'Артём', 'a@b', 'Київ', 0, '2026-11-01T10:00:00+00:00')])
        con = sqlite3.connect(self.bids)
        con.execute('CREATE TABLE bids (id INTEGER PRIMARY KEY, phone TEXT NOT NULL, krw INTEGER NOT NULL)')
        con.executemany('INSERT INTO bids (phone, krw) VALUES (?, ?)',
                        [('+380992222002', 100), ('+380992222002', 200), ('+380991112233', 300)])
        con.commit()
        con.close()

    def tearDown(self):
        import shutil
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_preview_is_read_only_and_correct(self):
        before_sha = cd._file_sha256(self.clients)
        bids_before = cd._file_sha256(self.bids)
        rep = cd.preview(self.clients, self.managers, self.bids)
        self.assertEqual(rep['status'], 'PASS')
        self.assertEqual(rep['clients_total'], 3)
        self.assertTrue(rep['target_present'] and rep['target_name_ok'])
        self.assertEqual(rep['others_count'], 2)
        self.assertTrue(rep['manager_record_present_separate_db'])
        self.assertEqual(rep['orphan_bids_target'], 2)
        self.assertEqual(rep['remote_write_count'], 0)
        self.assertEqual(cd._file_sha256(self.clients), before_sha)  # untouched
        self.assertEqual(cd._file_sha256(self.bids), bids_before)    # bids untouched

    def test_apply_deletes_only_the_target(self):
        backup = self.dir / 'backup' / 'clients.db.bak'
        bids_before = cd._file_sha256(self.bids)
        rep = cd.apply_delete(self.clients, self.managers, self.bids, backup)
        self.assertEqual(rep['status'], 'PASS')
        self.assertTrue(rep['deleted'] and rep['others_unchanged'] and rep['managers_db_untouched'])
        self.assertEqual((rep['clients_before'], rep['clients_after']), (3, 2))
        self.assertEqual(rep['others_fingerprint_before'], rep['others_fingerprint_after'])
        self.assertEqual(rep['orphan_bids_target'], 2)       # reported, not deleted
        self.assertTrue(backup.exists())
        # Target gone, the other two remain, managers.db and bids.db identical.
        after = cd._clients(self.clients)
        self.assertEqual({r['phone'] for r in after}, {'+380991112233', '+380993334455'})
        self.assertEqual(rep['managers_db_sha256_before'], rep['managers_db_sha256_after'])
        self.assertEqual(cd._file_sha256(self.bids), bids_before)
        self.assertFalse(cd.preview(self.clients, self.managers, self.bids)['target_present'])

    def test_apply_aborts_on_wrong_name_and_leaves_db_intact(self):
        clients = self.dir / 'c2.db'
        make_db(clients, [('+380992222002', 'Інший', 'Хтось', 'x@b', 'Київ', 0, '2026-11-20T10:00:00+00:00')])
        before_sha = cd._file_sha256(clients)
        with self.assertRaisesRegex(cd.RemoveError, 'TARGET_NAME_MISMATCH'):
            cd.apply_delete(clients, self.managers, self.bids, self.dir / 'b2.bak')
        self.assertEqual(cd._file_sha256(clients), before_sha)

    def test_apply_aborts_when_target_absent(self):
        clients = self.dir / 'c3.db'
        make_db(clients, [('+380991112233', 'Петренко', 'Іван', 'i@b', 'Київ', 0, '2026-11-21T10:00:00+00:00')])
        with self.assertRaisesRegex(cd.RemoveError, 'TARGET_COUNT:0'):
            cd.apply_delete(clients, self.managers, self.bids, self.dir / 'b3.bak')


if __name__ == '__main__':
    unittest.main()

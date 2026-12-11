#!/usr/bin/env python3
"""CABINET-SEARCH-V2: редактирование сохранённого поиска (ua_lot_alerts.update_request) — условия меняются, а id и
история «надіслано» (posted) сохраняются; чужой/несуществующий id и неполные условия отклоняются."""
from contextlib import closing
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import ua_lot_alerts as alerts  # noqa: E402

BASE = {'maker': 'Kia', 'title': '', 'auctions': ['korea']}


class UpdateRequestTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = str(Path(self.tmp.name) / 'a.db')
        with closing(alerts._connect(self.db)) as con, con:
            con.execute("INSERT INTO contacts (manager_phone, name, phone, created_at) VALUES (?, ?, ?, ?)",
                        ('+380990000088', 'Іван', '+380990000055', alerts._now()))
            self.contact = con.execute('SELECT id FROM contacts').fetchone()[0]
        self.rid = alerts.add_request('+380990000088', self.contact, dict(BASE), db=self.db)
        alerts.record_posted(self.rid, ['lot-1', 'lot-2'], db=self.db)

    def test_edit_keeps_id_and_sent_count(self):
        self.assertEqual(alerts.posted_counts(db=self.db).get(self.rid), 2)
        same = alerts.update_request(self.rid, dict(BASE, title='K5', km_max=50000, usd_max=20000,
                                                    auctions=['korea', 'japan']), db=self.db)
        self.assertEqual(same, self.rid)  # id сохранён
        row = alerts.requests(contact_id=self.contact, db=self.db)[0]
        self.assertEqual(row['id'], self.rid)
        self.assertEqual(row['criteria']['title'], 'K5')
        self.assertEqual(row['criteria']['km_max'], 50000)
        self.assertEqual(row['criteria']['usd_max'], 20000)
        self.assertEqual(row['criteria']['auctions'], ['korea', 'japan'])
        self.assertEqual(alerts.posted_counts(db=self.db).get(self.rid), 2)  # «надіслано» сохранено
        self.assertEqual(len(alerts.requests(contact_id=self.contact, db=self.db)), 1)  # не задвоился

    def test_edit_validates_criteria(self):
        with self.assertRaises(alerts.AlertError):  # ни марки, ни модели
            alerts.update_request(self.rid, {'auctions': ['korea']}, db=self.db)
        with self.assertRaises(alerts.AlertError):  # без страны
            alerts.update_request(self.rid, {'maker': 'Kia', 'auctions': []}, db=self.db)
        self.assertEqual(alerts.requests(contact_id=self.contact, db=self.db)[0]['criteria']['title'], '')

    def test_edit_unknown_request_is_rejected(self):
        with self.assertRaises(alerts.AlertError):
            alerts.update_request(self.rid + 999, dict(BASE), db=self.db)


if __name__ == '__main__':
    unittest.main()

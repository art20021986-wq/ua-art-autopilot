#!/usr/bin/env python3
"""SUMMARY-LOTTE-001: Korea = the Korea list + the Lotte list; a country total = every car of its lists."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ua_auction_summary as summary  # noqa: E402


class SummaryTests(unittest.TestCase):
    def root(self, lists):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        for name, lots in lists.items():
            (root/'video'/name).mkdir(parents=True)
            (root/'video'/name/'lots.json').write_text(json.dumps({'lots': lots}))
        return root

    def test_korea_counts_lotte_and_cars_without_a_make(self):
        root = self.root({'korea': [{'maker': 'Kia', 'title': 'Kia K5'}, {'maker': '', 'title': ''}],
                          'lotte': [{'maker': 'Kia', 'title': 'Kia K8'}, {'maker': 'Genesis', 'title': 'Genesis GV80'}],
                          'usa': [{'maker': 'Ford', 'title': 'Ford F-150'}]})
        value = summary.build(root)
        korea = value['countries']['korea']
        self.assertEqual((korea['total'], value['total']), (4, 5))
        self.assertEqual(korea['makers']['kia'], {'name': 'Kia', 'total': 2, 'models': {'K5': 1, 'K8': 1}})
        self.assertNotIn('japan', value['countries'])  # no list: left out, as before

    def test_lotte_alone_still_shows_korea(self):
        self.assertEqual(summary.build(self.root({'lotte': [{'maker': 'Kia', 'title': 'Kia K8'}]}))['countries']['korea']['total'], 1)

    def test_write_is_public_and_atomic(self):
        root = self.root({'korea': [{'maker': 'Kia', 'title': 'Kia K5'}]})
        summary.write(summary.build(root), root)
        self.assertEqual((root/summary.TARGET).stat().st_mode & 0o777, 0o644)
        self.assertEqual(json.loads((root/summary.TARGET).read_text())['countries']['korea']['total'], 1)


if __name__ == '__main__':
    unittest.main()

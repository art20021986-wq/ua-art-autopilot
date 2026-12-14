#!/usr/bin/env python3
"""GROUPDROP: only the older of exactly two groups, made on 2026-12-06, unlinked and empty, is deleted."""
from pathlib import Path
import inspect
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import source_remote as remote  # noqa: E402


class Tests(unittest.TestCase):
    def test_guards(self):
        source = inspect.getsource(remote.report)
        self.assertIn('if len(groups) != 2:', source)
        self.assertIn('old = min(groups, key=lambda e: e.date)', source)
        self.assertIn("if out['old_day'] != DAY or out['old_linked'] or out['old_messages'] > 3 or out['old_people_messages']:",
                      source)
        self.assertEqual(source.count('DeleteChatRequest('), 1)
        self.assertEqual(remote.DAY, '2026-12-06')
        self.assertNotIn('send_message', source)


if __name__ == '__main__':
    unittest.main()

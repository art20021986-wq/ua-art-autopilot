#!/usr/bin/env python3
"""GROUPRELINK: one command into the newest matching group, only when not linked and the code is valid."""
from pathlib import Path
import inspect
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import source_remote as remote  # noqa: E402


class Tests(unittest.TestCase):
    def test_guards_and_one_message(self):
        source = inspect.getsource(remote.report)
        self.assertIn("if value['already_linked'] or not value['code_valid']:", source)
        self.assertEqual(source.count('send_message('), 1)
        self.assertIn('newest = max(groups, key=lambda e: e.date)', source)
        for leak in ("'code': code", "'title': title"):
            self.assertNotIn(leak, source)


if __name__ == '__main__':
    unittest.main()

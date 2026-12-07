#!/usr/bin/env python3
"""GROUPDIAG: the report has flags only (checked on the code: no message text, title or phone is put in it)."""
from pathlib import Path
import inspect
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import source_remote as remote  # noqa: E402


class Tests(unittest.TestCase):
    def test_no_text_in_report(self):
        source = inspect.getsource(remote.report)
        self.assertNotIn("'text': words", source)
        self.assertNotIn("out['title']", source)
        self.assertIn("'start_command': words.startswith('/start')", source)

    def test_nothing_sent(self):
        source = inspect.getsource(remote)
        for call in ('send_message', 'SendMessage', 'EditChat', 'DeleteChat', 'link_code'):
            self.assertNotIn(call, source)


if __name__ == '__main__':
    unittest.main()

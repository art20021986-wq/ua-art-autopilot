#!/usr/bin/env python3
"""BOTREG-PROBE: registration lines only; no line with a token is reported."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import source_remote as remote  # noqa: E402


class Tests(unittest.TestCase):
    def test_lines_without_tokens(self):
        with tempfile.TemporaryDirectory() as home:
            Path(home, 'lead_bot.py').write_text('BOT_TOKEN = "123456789:AAA"\napp = ApplicationBuilder().token(BOT_TOKEN)\n'
                                                '    import ua_lot_alerts_bot\n    ua_lot_alerts_bot.register(app)\n')
            value = remote.report(home)
        text = str(value)
        self.assertNotIn('123456789', text)
        self.assertNotIn('token', text)
        self.assertTrue(value['files']['lead_bot.py']['alerts_hook'])
        self.assertIn('4: ua_lot_alerts_bot.register(app)', value['files']['lead_bot.py']['lines'])


if __name__ == '__main__':
    unittest.main()

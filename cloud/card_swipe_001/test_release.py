#!/usr/bin/env python3
"""CARD-SWIPE: the phone lot card keeps its own gallery (one swiped photo + thumbnails, then the description) and hides
its arrows; the photo strip stays for a gallery on a page; nothing else in either file changes."""
import difflib
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder as cb  # noqa: E402

LIVE = {cb.STRIP: (HERE / 'fixtures' / 'photo-strip_live.js').read_bytes(),
        cb.STYLE: (HERE / 'fixtures' / 'lot-card_live.css').read_bytes()}


def changed(name, out):
    before, after = LIVE[name].decode('utf-8').splitlines(), out[name].decode('utf-8').splitlines()
    return [line for line in difflib.ndiff(before, after) if line[:2] in ('- ', '+ ')]


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.out = cb.build(LIVE, {})

    def test_strip_skips_lot_cards_only(self):
        self.assertEqual(sorted(changed(cb.STRIP, self.out)), sorted([
            "-       var dialog = root.closest('dialog');",
            "-       return !dialog || dialog.open;  // a closed lot card waits until it opens",
            "+       return !root.closest('dialog');  // CARD-SWIPE-001: a lot card keeps its own gallery (photo, swipe, "
            "thumbnails)"]))
        text = self.out[cb.STRIP].decode('utf-8')
        self.assertIn('PHONE.matches ?', text)  # still phones only, still for every gallery outside a dialog

    def test_style_hides_arrows_on_phone_only(self):
        lines = changed(cb.STYLE, self.out)
        self.assertEqual(len(lines), 2)
        self.assertTrue(all(line.startswith('+ ') for line in lines))
        text = self.out[cb.STYLE].decode('utf-8')
        phone = text[text.index('@media (max-width: 760px)'):text.index('@media (orientation: landscape) and (max-height: 500px) {')]
        self.assertIn('#kl-card .um-stage .um-prev, #kl-card .um-stage .um-next { display: none; }', phone)
        self.assertEqual(text.count('{'), text.count('}'))

    def test_refuses_file_already_edited(self):
        for name in cb.FILES:
            with self.assertRaisesRegex(ValueError, 'SWIPE_SHAPE'):
                cb.edit(name, self.out[name].decode('utf-8'))

    def test_refuses_unexpected_file(self):
        for name in cb.FILES:
            with self.assertRaisesRegex(ValueError, 'SWIPE_SHAPE'):
                cb.edit(name, '/* another file */')


if __name__ == '__main__':
    unittest.main()

#!/usr/bin/env python3
"""SELF-CLIENT-001: the anchored edits on copies of the live modules (and the pending HIDEBLOCKED variant)."""
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder as cb  # noqa: E402

FIX = HERE/'fixtures'
LIVE = {'ua_cab_people.py': 'ua_cab_people.txt', 'ua_lot_alerts_web.py': 'ua_lot_alerts_web.txt',
        'ua_auction_web.py': 'ua_auction_web.txt'}


def source(alerts_web='ua_lot_alerts_web.txt', auction_web='ua_auction_web.txt'):
    files = dict(LIVE, **{'ua_lot_alerts_web.py': alerts_web, 'ua_auction_web.py': auction_web})
    return {name: (FIX/fixture).read_bytes() for name, fixture in files.items()}


class CandidateTests(unittest.TestCase):
    def test_edits_are_small_reversible_and_compile(self):
        # live files, and the two pending releases on the same files (HIDEBLOCKED, SHARE-PREVIEW) installed first
        for variant in (('ua_lot_alerts_web.txt', 'ua_auction_web.txt'),
                        ('ua_lot_alerts_web_hideblocked.txt', 'ua_auction_web_sharepreview.txt')):
            src = source(*variant)
            files = cb.build(src, {})
            self.assertEqual(sorted(files), sorted(cb.TARGETS))
            for name, value in files.items():
                text = value.decode('utf-8')
                compile(text, name, 'exec')
                self.assertIn(cb.MARKER, text)
                self.assertEqual(cb.unedit(name, text).encode('utf-8'), src[name], name)
                removed = set(src[name].decode('utf-8').splitlines()) - set(text.splitlines())
                self.assertLessEqual(len(removed), 3, name)  # only the anchored lines change

    def test_refuses_twice_and_an_unknown_shape(self):
        once = cb.build(source(), {})
        for name in cb.TARGETS:
            with self.assertRaisesRegex(ValueError, 'ALREADY_APPLIED'):
                cb.edit(name, once[name].decode('utf-8'))
            with self.assertRaisesRegex(ValueError, 'SHAPE'):
                cb.edit(name, '# something else\n')

    def test_what_each_edit_says(self):
        files = {n: v.decode('utf-8') for n, v in cb.build(source(), {}).items()}
        self.assertIn("def clients(own=None):", files['ua_cab_people.py'])
        self.assertIn("if c['phone'] not in staff_phones or c['phone'] == own]", files['ua_cab_people.py'])
        self.assertIn("def own_client(phone):", files['ua_cab_people.py'])
        self.assertIn("'people': cab.clients(own=(user.get('acting_by') or user)['phone'])", files['ua_lot_alerts_web.py'])
        web = files['ua_auction_web.py']
        self.assertEqual(web.count('people.own_client(user[\'phone\'])'), 2)  # act_as and current_client
        self.assertIn("return user if target is None else dict(target, acting_by=user)", web)
        # everything else in act_as stays: journal entry, limiter and the signed «who → whom» cookie
        self.assertIn("people.record(user, target)", web)
        self.assertIn("sign('as:' + target['phone'], user['phone'], time.time() + AS_SECONDS, key)", web)


if __name__ == '__main__':
    unittest.main()

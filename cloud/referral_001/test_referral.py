#!/usr/bin/env python3
"""REFERRAL-001 этап 1: приглашение друга, защита (себя нельзя, уже клиент, один реферер), только своё в ответе, блок."""
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
for folder in ('client_search_001', 'bid_chat_001', 'cabinet_fix_003', 'cabinet_mirror_001', 'cabinet_fix_001',
               'autosearch_004', 'auction_no_deposit_001'):
    sys.path.append(str(HERE.parent / folder))
for name in ('telegram', 'telegram.error', 'telegram.ext'):
    sys.modules.setdefault(name, types.ModuleType(name))

import ua_auction_clients as clients  # noqa: E402
import ua_client_invite as invites  # noqa: E402
import ua_referrals as referrals  # noqa: E402

ME, FRIEND = '+380000000055', '+380991112233'
DATA = {'surname': 'Ткач', 'name': 'Марко', 'phone': FRIEND, 'nick': '@marko_tkach'}


class ReferralTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        for module, name in ((referrals, 'r.db'), (invites, 'i.db'), (clients, 'c.db')):
            patcher = patch.object(module, 'DB', root / name)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_invite_and_only_own(self):
        code = referrals.invite(ME, DATA)
        invite = invites.get(code)
        self.assertEqual((invite['phone'], invite['kind'], invite['search_limit'], invite['created_by']),
                         (FRIEND, 'retail', 1, 'ref:' + ME))
        mine = referrals.of_client(ME)
        self.assertEqual((mine['invited'], mine['earned_usd'], mine['friends'][0]['status']), (1, 0, 'invited'))
        self.assertEqual(referrals.of_client('+380000000044')['invited'], 0)

    def test_guards(self):
        with self.assertRaisesRegex(referrals.ReferralError, '^self$'):
            referrals.invite(FRIEND, DATA)
        referrals.invite(ME, DATA)
        with self.assertRaisesRegex(referrals.ReferralError, '^referred$'):
            referrals.invite('+380000000044', DATA)
        clients.create('Іван', 'Петренко', '+380000000033', 'x@example.com', '—', 0)
        with self.assertRaisesRegex(referrals.ReferralError, '^client_exists$'):
            referrals.invite(ME, dict(DATA, phone='+380000000033'))
        with self.assertRaisesRegex(referrals.ReferralError, '^phone$'):
            referrals.invite(ME, dict(DATA, phone='12'))

    def test_joined_when_friend_is_a_client(self):
        referrals.invite(ME, DATA)
        clients.create('Марко', 'Ткач', FRIEND, 'm@example.com', '—', 0)
        self.assertEqual(referrals.of_client(ME)['friends'][0]['status'], 'joined')

    def test_web(self):
        import ua_lot_alerts_web as web
        status, body = web.handle('alerts/ref_invite', DATA, {'phone': ME})
        self.assertEqual(status, '200 OK')
        self.assertTrue(body['invite']['url'].startswith('https://www.uaart.com.ua/video/kabinet.html?i='))
        self.assertEqual(web.handle('alerts/ref', {}, {'phone': ME})[1]['invited'], 1)
        self.assertEqual(web.handle('alerts/ref', {}, {'phone': ME, 'role': 'manager'})[0], '403 Forbidden')
        self.assertEqual(web.handle('alerts/ref_invite', DATA, {'phone': '+380000000044'})[1], {'error': 'ref_referred'})
        self.assertIn('alerts/ref', web.GET)


class PageTests(unittest.TestCase):
    def test_layer(self):
        import cabinet_referral as layer
        page = layer.apply((HERE / 'fixtures' / 'kabinet.html').read_text(encoding='utf-8'))
        self.assertEqual(page.count('id="ua-cab-ref-v1-js"'), 1)
        self.assertIn(layer.OFFER, page)
        with self.assertRaisesRegex(ValueError, 'REF_ALREADY'):
            layer.apply(page)


if __name__ == '__main__':
    unittest.main()

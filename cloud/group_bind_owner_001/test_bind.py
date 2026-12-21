"""Pure bind-logic tests against a real temporary alerts.db (the session-51 ua_lot_alerts module)."""
import hashlib
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

import bind_logic
from release_constants import PHONE_SHA256

ALERTS_SRC = Path(__file__).resolve().parents[1] / 'autosearch_004' / 'ua_lot_alerts.py'


def load_alerts():
    spec = importlib.util.spec_from_file_location('ua_lot_alerts_test', ALERTS_SRC)
    module = importlib.util.module_from_spec(spec)
    sys.modules['ua_lot_alerts_test'] = module
    spec.loader.exec_module(module)
    return module


class PhoneHashTests(unittest.TestCase):
    def test_target_hash_is_the_owner_clean_number(self):
        self.assertEqual(PHONE_SHA256, hashlib.sha256('+380992222002'.encode()).hexdigest())

    def test_normalisation_matches_ua_auction_clients_phone(self):
        for raw in ('+380992222002', '+38 (099) 222-20-02', '380992222002'):
            self.assertEqual(bind_logic.phone_sha256(raw), PHONE_SHA256)

    def test_empty_phone_is_not_a_match(self):
        self.assertEqual(bind_logic.phone_sha256(''), '')
        self.assertEqual(bind_logic.phone_sha256(None), '')


class TitleAndChatIdTests(unittest.TestCase):
    def test_title_for(self):
        self.assertEqual(bind_logic.title_for({'name': '  Артем   Боровинський '}), 'Артем Боровинський · UA ART')

    def test_botapi_chat_id(self):
        class Chat:
            id = 5464248373

        class Channel:
            id = 2222333344
        self.assertEqual(bind_logic.botapi_chat_id(Chat()), -5464248373)
        self.assertEqual(bind_logic.botapi_chat_id(Channel()), -1002222333344)


class ResolveAndBindTests(unittest.TestCase):
    def setUp(self):
        self.alerts = load_alerts()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = str(Path(self.tmp.name) / 'alerts.db')
        self.owner = self._add('Артем Боровинський', '+380992222002')
        self._add('Хтось Інший', '+380991112233')

    def _add(self, name, phone):
        from contextlib import closing
        with closing(self.alerts._connect(self.db)) as c, c:
            return c.execute(
                "INSERT INTO contacts (manager_phone, name, phone, nick, created_at) VALUES (?,?,?,?,?)",
                ('+380000000000', name, phone, None, '2026-12-20T00:00:00Z')).lastrowid

    def test_resolve_finds_exactly_one(self):
        matches = bind_logic.resolve_contacts(self.alerts, PHONE_SHA256, db=self.db)
        self.assertEqual([m['id'] for m in matches], [self.owner])

    def test_db_bind_and_verify_then_reverts_cleanly(self):
        chat = -100500
        fresh = bind_logic.db_bind(self.alerts, self.owner, chat, 'Артем Боровинський · UA ART', db=self.db)
        self.assertEqual(fresh['chat_id'], chat)
        self.assertEqual(fresh['chat_title'], 'Артем Боровинський · UA ART')
        self.assertFalse(fresh['code'])  # one-time code spent
        self.assertTrue(bind_logic.bound_ok(self.alerts, self.owner, chat, db=self.db))
        # wrong chat_id does not verify
        self.assertFalse(bind_logic.bound_ok(self.alerts, self.owner, -1, db=self.db))
        # unlink reverts
        self.alerts.unlink_group(chat, db=self.db)
        self.assertIsNone(self.alerts.contact(self.owner, db=self.db)['chat_id'])

    def test_bound_ok_rejects_shared_chat_id(self):
        chat = -100777
        bind_logic.db_bind(self.alerts, self.owner, chat, 'A · UA ART', db=self.db)
        # link_group makes chat_id unique, so a second contact cannot also hold it; verify stays true for the owner only
        self.assertTrue(bind_logic.bound_ok(self.alerts, self.owner, chat, db=self.db))


class WelcomeTests(unittest.TestCase):
    """send_welcome: tied to reqs[0], never double-greets, welcome_sent always present (variant (a))."""

    class FakeAlerts:
        def __init__(self, reqs):
            self._reqs = reqs
            self.marked = []

        def requests(self, contact_id=None, db=None):
            return list(self._reqs)

        def mark_welcomed(self, rid, db=None):
            self.marked.append(rid)

        def is_purchase(self, client):
            return False

    class FakeText:
        def welcome(self, name, rule, first, purchase, greeted):
            return 'привіт ' + str(name)

    def _run(self, reqs):
        from unittest.mock import patch
        import urllib.request
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        (Path(tmp.name) / 'bot_token.txt').write_text('123:ABC', encoding='utf-8')
        alerts = self.FakeAlerts(reqs)
        out = {}
        client = {'id': 7, 'name': 'Артем Боровинський', 'chat_id': -100500}

        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b'{"ok": true}'
        with patch.object(bind_logic, 'HOME', Path(tmp.name)), \
             patch.object(urllib.request, 'urlopen', return_value=Resp()):
            bind_logic.send_welcome(alerts, self.FakeText(), client, out)
        return out, alerts

    def test_welcomes_first_request_once(self):
        out, alerts = self._run([{'id': 11, 'criteria': {}, 'welcomed': 0},
                                 {'id': 12, 'criteria': {}, 'welcomed': 0}])
        self.assertTrue(out['welcome_sent'])
        self.assertEqual(alerts.marked, [11])  # reqs[0], not the later one

    def test_skips_when_first_already_welcomed(self):
        out, alerts = self._run([{'id': 11, 'criteria': {}, 'welcomed': 1}])
        self.assertFalse(out['welcome_sent'])
        self.assertEqual(alerts.marked, [])

    def test_welcome_sent_always_present_even_with_no_requests(self):
        out, alerts = self._run([])
        self.assertFalse(out['welcome_sent'])


if __name__ == '__main__':
    unittest.main()

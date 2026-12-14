#!/usr/bin/env python3
"""BOTCRM-CLIENTS-OFF edits on the exact live files (fixtures = the pinned install hashes):
«➕ Создать клиента» (ac:new) and its manual-create flow are gone from the auction-clients
view and bot; the client list, bids-by-date, by-manager, password reset, block and deposit
handlers stay; every edit matches exactly once (idempotent-safe)."""
import ast
import hashlib
import importlib.util
from pathlib import Path
import shutil
import tempfile
import unittest

import candidate_builder
import edit_bot
import edit_view

HERE = Path(__file__).resolve().parent
VIEW = (HERE / 'fixture_view.txt').read_bytes()
BOT = (HERE / 'fixture_bot.txt').read_bytes()


def load_view(source_bytes):
    """Import the candidate view module from a temp file (no builtin exec/eval)."""
    folder = tempfile.mkdtemp()
    try:
        path = Path(folder) / 'candidate_view.py'
        path.write_bytes(source_bytes)
        spec = importlib.util.spec_from_file_location('candidate_view_%d' % len(source_bytes), path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        shutil.rmtree(folder)
    return vars(module)


class FixtureTests(unittest.TestCase):
    def test_fixtures_are_the_pinned_live_files(self):
        self.assertEqual(hashlib.sha256(VIEW).hexdigest(), candidate_builder.LIVE_SHA256['ua_auction_clients_view.py'])
        self.assertEqual(hashlib.sha256(BOT).hexdigest(), candidate_builder.LIVE_SHA256['ua_auction_clients_bot.py'])

    def test_builder_pins_both_and_no_dependencies(self):
        self.assertEqual(set(candidate_builder.SOURCE_FILES),
                         {'ua_auction_clients_bot.py', 'ua_auction_clients_view.py'})
        self.assertEqual(candidate_builder.DEPENDENCY_SHA256, {})
        candidate = candidate_builder.build({'ua_auction_clients_bot.py': BOT, 'ua_auction_clients_view.py': VIEW}, {})
        self.assertEqual(set(candidate), {'ua_auction_clients_bot.py', 'ua_auction_clients_view.py'})
        with self.assertRaisesRegex(ValueError, 'INPUT_HASH'):
            candidate_builder.build({'ua_auction_clients_bot.py': b'x', 'ua_auction_clients_view.py': VIEW}, {})


class ViewTests(unittest.TestCase):
    def setUp(self):
        self.after = edit_view.build(VIEW)
        self.ns = load_view(self.after)

    def test_create_button_gone_rest_stays(self):
        nums = {k: 0 for k in ('clients', 'active', 'blocked', 'deposit_usd', 'bids_today', 'bids_week',
                               'bids_all', 'bids_self', 'bids_manager', 'placed', 'failed', 'placed_usd_week')}
        datas = [b[1] for row in self.ns['home'](nums)['buttons'] for b in row]
        self.assertNotIn('ac:new', datas)
        self.assertEqual(datas, ['ac:list', 'ac:days', 'ac:mgrs', 'menu'])

    def test_create_only_symbols_removed(self):
        for gone in ('NEW', 'ask', 'confirm', 'created', 'STEPS', 'CITY'):
            self.assertNotIn(gone, self.ns, 'view still defines %s' % gone)

    def test_shared_helpers_stay_and_work(self):
        for keep in ('home', 'card', 'access_text', 'list_view', 'password_changed', 'FIELD_ERRORS', 'days_view'):
            self.assertIn(keep, self.ns, 'view lost %s' % keep)
        # password_changed still builds (reuses card + access_text).
        client = {'phone': '+380991112233', 'surname': 'X', 'name': 'Y', 'email': 'a@b', 'city': 'Киев',
                  'deposit_usd': 0, 'blocked': 0, 'created_at': '2026-01-01', 'created_by': 0, 'limit_usd': 0}
        view, text = self.ns['password_changed'](client, 'pw12')
        self.assertIn('text', view)
        self.assertIn('pw12', text)


class BotTests(unittest.TestCase):
    def setUp(self):
        self.after = edit_bot.build(BOT).decode('utf-8')

    def test_parses(self):
        ast.parse(self.after)

    def test_create_flow_gone(self):
        for gone in ("action == 'new'", "action == 'city'", "action == 'ok'",
                     'view.ask', 'view.confirm', 'view.created', 'view.STEPS', 'store.create'):
            self.assertNotIn(gone, self.after, 'bot still has %s' % gone)

    def test_other_handlers_stay(self):
        for keep in ("action in ('cancel', 'list')", "action == 'day'", "action == 'mgrs'", "action == 'bid'",
                     "action == 'pw'", "action == 'dep'", 'def _bid_answer(', 'def _created(',
                     'view.password_changed', 'view.FIELD_ERRORS'):
            self.assertIn(keep, self.after, 'bot lost %s' % keep)


class ExactOnceTests(unittest.TestCase):
    def test_each_edit_matches_once_and_is_idempotent_safe(self):
        for module, source in ((edit_view, VIEW), (edit_bot, BOT)):
            built = module.build(source)
            with self.assertRaisesRegex(ValueError, 'EDIT_TARGET'):
                module.build(built)  # re-applying finds no anchor -> refused
            with self.assertRaisesRegex(ValueError, 'EDIT_TARGET'):
                module.build(b'x = 1\n')


if __name__ == '__main__':
    unittest.main()

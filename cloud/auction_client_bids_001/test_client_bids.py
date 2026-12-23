"""AUCTION-CLIENT-BIDS-001 (owner 2026-12-19, picture 59, variant 1): per-client «может / не может ставить ставки»,
a per-client daily bid limit, backend refusal, and the anchored web guard — all tested offline, no live DB touched.

Run from this directory:  python3 test_client_bids.py
"""
from pathlib import Path
import sqlite3
import tempfile
import types
import unittest

import candidate_builder as builder
import ua_auction_bids as bids
import ua_auction_clients as store

HERE = Path(__file__).resolve().parent
FIXTURE_WEB = HERE / 'fixtures' / 'ua_auction_web_live.txt'
FIXTURE_VIEW = HERE / 'fixtures' / 'ua_auction_clients_view_live.txt'
FIXTURE_BOT = HERE / 'fixtures' / 'ua_auction_clients_bot_live.txt'


def _load_patched_view():
    """Import the client-view module exactly as it ships: the live fixture with patch_view() applied, from a temp
    file (importlib, not exec — the contract forbids exec/eval). Tests then call the real shipped functions."""
    import importlib.util
    tmp = tempfile.TemporaryDirectory()
    path = Path(tmp.name) / 'patched_view.py'
    path.write_text(builder.patch_view(FIXTURE_VIEW.read_text(encoding='utf-8')), encoding='utf-8')
    spec = importlib.util.spec_from_file_location('patched_view', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.__dict__['_tmp_keep'] = tmp  # keep the temp dir alive for the module's lifetime
    return module


def _make_client(db, phone='+380991112233', **extra):
    client, password = store.create('Петров', 'Иван', phone, 'ivan@example.com', 'Киев', 7, db=db)
    for key, value in extra.items():
        if key == 'bids_blocked':
            store.set_bids_blocked(phone, value, db=db)
        elif key == 'bid_limit':
            store.set_bid_limit(phone, value, db=db)
    return store.get(phone, db=db), password


class ClientsStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / 'clients.db'

    def test_public_has_new_fields_bids_closed_by_default(self):
        """Owner rule (2026-12-23): a new client has bids CLOSED by default (bids_blocked=1); no own limit."""
        client, _ = _make_client(self.db)
        self.assertIn('bids_blocked', client)
        self.assertIn('bid_limit', client)
        self.assertEqual(client['bids_blocked'], 1)
        self.assertEqual(client['bid_limit'], 0)

    def test_set_bids_blocked_toggles(self):
        _make_client(self.db)
        self.assertEqual(store.set_bids_blocked('+380991112233', True, db=self.db)['bids_blocked'], 1)
        self.assertEqual(store.set_bids_blocked('+380991112233', False, db=self.db)['bids_blocked'], 0)

    def test_bids_blocked_does_not_end_login_or_session(self):
        """Full block ends login; «ставки запрещены» must NOT — the client still enters and sees the cabinet."""
        _, password = _make_client(self.db, bids_blocked=True)
        self.assertIsNotNone(store.verify('+380991112233', password, db=self.db))
        self.assertIsNotNone(store.session_key('+380991112233', db=self.db))
        # whereas a full block does end both:
        store.set_blocked('+380991112233', True, db=self.db)
        self.assertIsNone(store.verify('+380991112233', password, db=self.db))
        self.assertIsNone(store.session_key('+380991112233', db=self.db))

    def test_set_bid_limit_validates(self):
        _make_client(self.db)
        self.assertEqual(store.set_bid_limit('+380991112233', 10, db=self.db)['bid_limit'], 10)
        self.assertEqual(store.set_bid_limit('+380991112233', 0, db=self.db)['bid_limit'], 0)
        self.assertEqual(store.set_bid_limit('+380991112233', store.BID_LIMIT_MAX, db=self.db)['bid_limit'],
                         store.BID_LIMIT_MAX)
        for bad in (store.BID_LIMIT_MAX + 1, -1, 'abc'):
            with self.assertRaises(store.ClientError):
                store.set_bid_limit('+380991112233', bad, db=self.db)

    def test_migration_adds_columns_to_old_db(self):
        """A clients.db from before this package (no bids_blocked/bid_limit) is migrated additively on connect."""
        old = Path(self.tmp.name) / 'old.db'
        with sqlite3.connect(old) as connection:
            connection.execute(
                'CREATE TABLE clients (phone TEXT PRIMARY KEY, surname TEXT NOT NULL, name TEXT NOT NULL, '
                'email TEXT NOT NULL, city TEXT NOT NULL, deposit_usd INTEGER NOT NULL, salt BLOB NOT NULL, '
                'password_hash BLOB NOT NULL, blocked INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, '
                'created_by INTEGER NOT NULL, updated_at TEXT NOT NULL)')
            connection.execute(
                "INSERT INTO clients VALUES ('+380991112233','P','I','i@e.com','Киев',1000,x'00',x'00',0,"
                "'2026-01-01T00:00:00+00:00',7,'2026-01-01T00:00:00+00:00')")
        client = store.get('+380991112233', db=old)  # _connect migrates here
        self.assertEqual(client['bids_blocked'], 1)  # Variant A: existing clients migrate to bids-closed
        self.assertEqual(client['bid_limit'], 0)
        with sqlite3.connect(old) as probe:
            columns = {row[1] for row in probe.execute('PRAGMA table_info(clients)')}
        probe.close()
        self.assertIn('bids_blocked', columns)
        self.assertIn('bid_limit', columns)


class BidsCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / 'bids.db'
        self.lots = Path(self.tmp.name) / 'lots.json'
        self.lots.write_text(
            '{"nbu": {"krw_uah": 0.03, "usd_uah": 41.0}, '
            '"lots": [{"id": "123456", "title": "Kia", "year": 2020, "start_krw": 1000000, "vin": "VINX"}]}',
            encoding='utf-8')
        self.phone = '+380991112233'

    def _check(self, client, krw=1100000):
        return bids.check(client, '123456', krw, lots_path=self.lots, db=self.db)

    def _seed_requests(self, count):
        """`count` requested bids today for this client (they use the day limit)."""
        client = {'phone': self.phone}
        bid = {'lot': {'id': '123456', 'title': 'Kia', 'year': 2020, 'vin': 'VINX'}, 'krw': 1100000, 'usd': 800}
        for _ in range(count):
            bids.request(client, bid, db=self.db)

    def test_blocked_client_refused_first(self):
        with self.assertRaises(bids.BidError) as caught:
            self._check({'phone': self.phone, 'bids_blocked': 1})
        self.assertEqual(str(caught.exception), 'bids_blocked')

    def test_blocked_refused_before_lot_lookup(self):
        """The guard is first: even a nonsense lot never gets looked up for a blocked client."""
        with self.assertRaises(bids.BidError) as caught:
            bids.check({'phone': self.phone, 'bids_blocked': 1}, 'NOT-A-LOT', 10, lots_path=self.lots, db=self.db)
        self.assertEqual(str(caught.exception), 'bids_blocked')

    def test_allowed_client_passes(self):
        result = self._check({'phone': self.phone, 'bids_blocked': 0, 'bid_limit': 0})
        self.assertEqual(result['krw'], 1100000)

    def test_per_client_limit_refused_when_reached(self):
        self._seed_requests(2)
        with self.assertRaises(bids.BidError) as caught:
            self._check({'phone': self.phone, 'bid_limit': 2})
        self.assertEqual(str(caught.exception), 'client_limit')

    def test_per_client_limit_counts_only_this_client(self):
        """Another client's bids do not spend this client's personal limit."""
        other = {'phone': '+380990000000'}
        bid = {'lot': {'id': '123456', 'title': 'Kia', 'year': 2020, 'vin': 'VINX'}, 'krw': 1100000, 'usd': 800}
        for _ in range(5):
            bids.request(other, bid, db=self.db)
        self.assertEqual(bids.today_count(db=self.db, phone=self.phone), 0)
        result = self._check({'phone': self.phone, 'bid_limit': 2})  # own count 0 < 2 -> passes
        self.assertEqual(result['krw'], 1100000)

    def test_zero_limit_means_no_own_cap(self):
        self._seed_requests(5)
        result = self._check({'phone': self.phone, 'bid_limit': 0})  # 0 -> only the account's 30 applies
        self.assertEqual(result['krw'], 1100000)


class ViewTests(unittest.TestCase):
    """The shipped client-view = the live module with patch_view() applied; the bids UI must be present and working,
    and the live content (e.g. the «Оптовые клиенты» drift) must be left intact — never reverted."""
    BASE = {'surname': 'Петров', 'name': 'Иван', 'phone': '+380991112233', 'email': 'i@e.com', 'city': 'Киев',
            'deposit_usd': 0, 'blocked': 0, 'created_by': 7}

    @classmethod
    def setUpClass(cls):
        cls.view = _load_patched_view()

    def _client(self, **extra):
        data = dict(self.BASE, bids_blocked=0, bid_limit=0)
        data.update(extra)
        return data

    def _buttons(self, screen):
        return [data for row in screen['buttons'] for _, data in row]

    def test_card_shows_bids_allowed(self):
        screen = self.view.card(self._client())
        self.assertIn('Ставки: ✅ разрешены', screen['text'])
        self.assertIn('Лимит ставок в день: 30 (по умолчанию)', screen['text'])
        self.assertIn('ac:bidsoff:+380991112233', self._buttons(screen))
        self.assertIn('ac:blim:+380991112233', self._buttons(screen))

    def test_card_shows_bids_blocked(self):
        screen = self.view.card(self._client(bids_blocked=1, bid_limit=5))
        self.assertIn('Ставки: 🚫 запрещены', screen['text'])
        self.assertIn('Лимит ставок в день: 5', screen['text'])
        self.assertIn('ac:bidson:+380991112233', self._buttons(screen))

    def test_card_keeps_existing_client_buttons(self):
        """The patch adds the bids controls without dropping the live card's own buttons."""
        data = self._buttons(self.view.card(self._client()))
        self.assertIn('ac:pw:+380991112233', data)
        self.assertIn('ac:dep:+380991112233', data)
        self.assertIn('ac:bid:+380991112233', data)

    def test_bid_limit_prompt(self):
        prompt = self.view.bid_limit_prompt(self._client(bid_limit=5))
        self.assertIn('Личный лимит ставок', prompt['text'])
        self.assertIn('0 до 1000', prompt['text'])

    def test_error_messages_present(self):
        self.assertIn('bids_blocked', self.view.BID_ERRORS)
        self.assertIn('client_limit', self.view.BID_ERRORS)
        self.assertIn('bid_limit', self.view.FIELD_ERRORS)


class ViewPatchTests(unittest.TestCase):
    """patch_view() edits the live module in place: idempotent, fail-loud on a missing anchor, and non-destructive."""

    def setUp(self):
        self.source = FIXTURE_VIEW.read_text(encoding='utf-8')

    def test_patch_is_idempotent(self):
        once = builder.patch_view(self.source)
        self.assertEqual(builder.patch_view(once), once)
        self.assertEqual(once.count('def bid_limit_prompt('), 1)

    def test_patch_compiles(self):
        compile(builder.patch_view(self.source), 'ua_auction_clients_view.py', 'exec')

    def test_patch_keeps_live_drift(self):
        """The live module renamed the section to «Оптовые клиенты» and dropped the create wizard; the patch keeps both."""
        patched = builder.patch_view(self.source)
        self.assertIn('Оптовые клиенты', patched)
        self.assertNotIn('def ask(step)', patched)

    def test_patch_requires_every_anchor(self):
        for _, anchor, _ in builder.VIEW_EDITS:
            with self.assertRaises(ValueError):
                builder.patch_view(self.source.replace(anchor, '', 1))


class BotPatchTests(unittest.TestCase):
    """patch_bot() edits the live CRM bot in place: idempotent, fail-loud on a missing anchor, non-destructive."""

    def setUp(self):
        self.source = FIXTURE_BOT.read_text(encoding='utf-8')

    def test_patch_is_idempotent(self):
        once = builder.patch_bot(self.source)
        self.assertEqual(builder.patch_bot(once), once)
        self.assertEqual(once.count("action == 'blim'"), 1)

    def test_patch_adds_the_bids_callbacks(self):
        patched = builder.patch_bot(self.source)
        for token in ("action in ('bidsoff', 'bidson')", "action == 'blim'",
                      "store.set_bids_blocked", "store.set_bid_limit", "BidError('bids_blocked')"):
            self.assertIn(token, patched)

    def test_patch_compiles(self):
        compile(builder.patch_bot(self.source), 'ua_auction_clients_bot.py', 'exec')

    def test_patch_requires_every_anchor(self):
        for _, anchor, _ in builder.BOT_EDITS:
            with self.assertRaises(ValueError):
                builder.patch_bot(self.source.replace(anchor, '', 1))


class WebGuardTests(unittest.TestCase):
    """The anchored, idempotent insert into AuctionApp.bid(): built offline from the fixture web module."""

    def setUp(self):
        self.source = FIXTURE_WEB.read_text(encoding='utf-8')

    def test_patch_is_idempotent(self):
        once = builder.patch_web(self.source)
        self.assertEqual(builder.patch_web(once), once)
        self.assertEqual(once.count("'error': 'bids_blocked'"), 1)

    def test_patch_inserts_after_anchor_before_recording(self):
        patched = builder.patch_web(self.source)
        guard = patched.index("'error': 'bids_blocked'")
        self.assertLess(patched.index("def bid"), guard)
        self.assertLess(guard, patched.index('_bid_request(environ)'))

    def test_patch_requires_anchor(self):
        with self.assertRaises(ValueError):
            builder.patch_web("def bid(self):\n    return '200 OK', {}, []\n")

    def test_patch_compiles(self):
        compile(builder.patch_web(self.source), 'ua_auction_web.py', 'exec')

    def _bid_app(self, record):
        """Import the patched web module from a temp file (importlib, not exec — the contract forbids exec/eval)
        and return AuctionApp.bid, a fake self, and the module (with current_client/store stubbed)."""
        import importlib.util
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / 'patched_web.py'
        path.write_text(builder.patch_web(self.source), encoding='utf-8')
        spec = importlib.util.spec_from_file_location('patched_web_%d' % id(record or path), path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.current_client = lambda environ, key: {'phone': '+380991112233', 'role': 'client'}
        module.store = types.SimpleNamespace(get=lambda phone: record)
        fake_self = types.SimpleNamespace(limits={'bid': types.SimpleNamespace(allow=lambda key: True)})
        return module.AuctionApp.bid, fake_self, module

    def test_blocked_client_gets_403(self):
        bid, fake_self, _ = self._bid_app({'phone': '+380991112233', 'bids_blocked': 1})
        status, body, _ = bid(fake_self, {}, b'key')
        self.assertTrue(status.startswith('403'))
        self.assertEqual(body['error'], 'bids_blocked')

    def test_unknown_record_gets_403(self):
        bid, fake_self, _ = self._bid_app(None)
        status, body, _ = bid(fake_self, {}, b'key')
        self.assertTrue(status.startswith('403'))
        self.assertEqual(body['error'], 'bids_blocked')

    def test_allowed_client_passes_guard(self):
        """An allowed client is NOT stopped by the guard: it reaches the next step (request parsing)."""
        bid, fake_self, module = self._bid_app({'phone': '+380991112233', 'bids_blocked': 0})
        def _raise(environ):
            raise ValueError('stop here')
        module._bid_request = _raise
        status, body, _ = bid(fake_self, {}, b'key')
        self.assertFalse(status.startswith('403'))
        self.assertNotEqual(body.get('error'), 'bids_blocked')


class CandidateBuildTests(unittest.TestCase):
    """build(): the 3 pinned modules shipped whole, ua_auction_web and the live client-view patched by anchors."""

    def _baselines(self):
        root = HERE.parent.parent
        paths = {
            'ua_auction_clients.py': root / 'cloud/invite_phone_001/ua_auction_clients.py',
            'ua_auction_bids.py': root / 'cloud/auction_manager_bids_001/ua_auction_bids.py',
        }
        source = {name: path.read_bytes() for name, path in paths.items()}
        source['ua_auction_web.py'] = FIXTURE_WEB.read_bytes()
        source['ua_auction_clients_view.py'] = FIXTURE_VIEW.read_bytes()  # the live (drifted) view, patched in place
        source['ua_auction_clients_bot.py'] = FIXTURE_BOT.read_bytes()    # the live (drifted) bot, patched in place
        return source

    def test_build_produces_pinned_and_patched_modules(self):
        candidate = builder.build(self._baselines(), {})
        self.assertEqual(set(candidate), set(builder.SOURCE_FILES))
        for name in builder.PINNED:  # shipped whole from the package, verbatim
            self.assertEqual(candidate[name], (HERE / name).read_bytes())
        self.assertIn(b"'error': 'bids_blocked'", candidate['ua_auction_web.py'])
        compile(candidate['ua_auction_web.py'], 'ua_auction_web.py', 'exec')
        view = candidate['ua_auction_clients_view.py']  # live client-view with the bids UI added, drift kept
        self.assertIn(b'def bid_limit_prompt(', view)
        self.assertIn('ac:blim:'.encode(), view)
        self.assertIn('Оптовые клиенты'.encode(), view)
        compile(view, 'ua_auction_clients_view.py', 'exec')
        bot = candidate['ua_auction_clients_bot.py']  # live CRM bot with the bids callbacks added, drift kept
        self.assertIn("store.set_bid_limit".encode(), bot)
        self.assertIn("action == 'blim'".encode(), bot)
        compile(bot, 'ua_auction_clients_bot.py', 'exec')

    def test_build_refuses_drifted_pinned_source(self):
        source = self._baselines()
        source['ua_auction_bids.py'] += b'\n# drift\n'
        with self.assertRaises(ValueError) as caught:
            builder.build(source, {})
        self.assertTrue(str(caught.exception).startswith('INPUT_HASH'))


if __name__ == '__main__':
    unittest.main()

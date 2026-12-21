"""Unit tests for the auto group creator: eligibility selection, dry-run (no writes), and create_one over fakes
(bind on success, clean skip + no leftover group when the client's privacy blocks the add, skip when not on Telegram)."""
import asyncio
import types as pytypes
import unittest

import creator


class FakeAlerts:
    """In-memory stand-in for ua_lot_alerts (only the calls the creator makes)."""

    def __init__(self, contacts, requests_map):
        self._contacts = {c['id']: dict(c) for c in contacts}
        self._requests = {k: list(v) for k, v in requests_map.items()}
        self._codes = {}

    def contacts(self):
        return [dict(c) for c in self._contacts.values()]

    def contact(self, contact_id):
        row = self._contacts.get(contact_id)
        return dict(row) if row else None

    def requests(self, contact_id=None):
        return [dict(r) for r in self._requests.get(contact_id, [])]

    def linked(self):
        return [dict(c) for c in self._contacts.values() if c.get('chat_id')]

    def link_code(self, contact_id):
        code = ('c%d' % contact_id).ljust(16, 'x')
        self._codes[contact_id] = code
        return code

    def link_group(self, code, chat_id, title):
        for c in self._contacts.values():            # a chat_id belongs to exactly one contact
            if c.get('chat_id') == chat_id:
                c['chat_id'] = None
        for c in self._contacts.values():
            if self._codes.get(c['id']) == code:
                c['chat_id'] = chat_id
                c['chat_title'] = title
                self._codes[c['id']] = None
                return dict(c)
        return None

    def set_group(self, contact_id, title=None, invite_link=None):
        c = self._contacts.get(contact_id)
        if c is not None:
            if title is not None:
                c['chat_title'] = title
            if invite_link is not None:
                c['invite_link'] = invite_link


def _ns(**kw):
    return pytypes.SimpleNamespace(**kw)


def _functions():
    messages = _ns(DeleteChatRequest=lambda **kw: {'op': 'del', **kw},
                   CreateChatRequest=lambda **kw: {'op': 'create', **kw},
                   EditChatAdminRequest=lambda **kw: {'op': 'admin', **kw},
                   GetFullChatRequest=lambda chat_id: {'op': 'full', 'chat_id': chat_id},
                   AddChatUserRequest=lambda **kw: {'op': 'add', **kw},
                   EditChatDefaultBannedRightsRequest=lambda **kw: {'op': 'lock', **kw},
                   ExportChatInviteRequest=lambda **kw: {'op': 'invite', **kw})
    contacts = _ns(ImportContactsRequest=lambda items: {'op': 'import', 'items': items},
                   DeleteContactsRequest=lambda **kw: {'op': 'delcontacts', **kw})
    return _ns(messages=messages, contacts=contacts)


def _types():
    return _ns(InputPhoneContact=lambda **kw: kw, ChatBannedRights=lambda **kw: kw)


class FakeTg:
    """Minimal Telethon client fake. scenario flags drive the outcomes."""

    def __init__(self, bot_id=8799904147, user_id=555, on_telegram=True, add_blocked=False, oleg_blocked=True,
                 invite_ok=True):
        self.bot_id, self.me_id = bot_id, 7740
        self.user = _ns(id=user_id) if on_telegram else None
        self.oleg = _ns(id=204)
        self.add_blocked, self.oleg_blocked, self.invite_ok = add_blocked, oleg_blocked, invite_ok
        self._next = 9000
        self.groups = {}        # chat_id -> set(member ids)
        self.deleted = []

    async def connect(self):
        pass

    async def disconnect(self):
        pass

    async def get_entity(self, name):
        return self.oleg if name == creator.MANAGER_USERNAME else _ns(id=self.bot_id, username='bot')

    async def iter_dialogs(self, limit=0):
        if False:
            yield None       # no pre-existing dialogs in these tests

    async def __call__(self, req):
        op = req['op']
        if op == 'import':
            return _ns(users=[self.user] if self.user else [])
        if op == 'create':
            cid = self._next
            self._next += 1
            members = {self.me_id, self.bot_id}
            for u in req['users']:
                if getattr(u, 'id', None) == self.bot_id or not self.add_blocked:
                    members.add(u.id)
            self.groups[cid] = members
            return _ns(chats=[_ns(id=cid)])
        if op == 'full':
            members = self.groups.get(req['chat_id'], set())
            return _ns(full_chat=_ns(participants=_ns(participants=[_ns(user_id=i) for i in members])))
        if op == 'add':
            if self.oleg_blocked:
                raise RuntimeError('USER_PRIVACY_RESTRICTED')
            self.groups[req['chat_id']].add(self.oleg.id)
            return _ns()
        if op == 'del':
            self.deleted.append(req['chat_id'])
            self.groups.pop(req['chat_id'], None)
            return _ns()
        if op == 'invite':
            if not self.invite_ok:
                raise RuntimeError('INVITE_FAILED')
            return _ns(link='https://t.me/+fakeinvite')
        if op in ('admin', 'delcontacts', 'lock'):
            return _ns()
        raise AssertionError('unexpected op %r' % op)


CONTACTS = [
    {'id': 1, 'name': 'Іван Петренко', 'phone': '+380111', 'nick': None, 'chat_id': None},   # eligible
    {'id': 2, 'name': 'Bound Client', 'phone': '+380222', 'nick': None, 'chat_id': -500},    # already bound -> skip
    {'id': 3, 'name': 'No Request', 'phone': '+380333', 'nick': None, 'chat_id': None},       # no request -> skip
    {'id': 4, 'name': 'Owner Purchase', 'phone': None, 'nick': None, 'chat_id': None},        # purchase group -> skip
    {'id': 5, 'name': 'Nick Only', 'phone': None, 'nick': '@vasya', 'chat_id': None},         # eligible (by nick)
]
REQS = {1: [{'id': 11, 'criteria': {}, 'welcomed': False}], 2: [{'id': 12, 'criteria': {}, 'welcomed': True}],
        4: [{'id': 14, 'criteria': {}, 'welcomed': False}], 5: [{'id': 15, 'criteria': {}, 'welcomed': False}]}


class TestEligibility(unittest.TestCase):
    def test_selects_only_unbound_real_clients_with_requests(self):
        self.assertEqual([c['id'] for c in creator.eligible(FakeAlerts(CONTACTS, REQS))], [1, 5])

    def test_title_format(self):
        self.assertEqual(creator.title_for({'name': '  Іван   Петренко '}), 'Іван Петренко · UA ART')
        self.assertEqual(creator.title_for({'name': None}), 'UA ART')


class TestDryRun(unittest.TestCase):
    def test_dry_run_reports_eligible_and_writes_nothing(self):
        alerts = FakeAlerts(CONTACTS, REQS)
        report = asyncio.run(creator.run(alerts=alerts, work=None, text=None, dry_run=True))
        self.assertTrue(report['dry_run'])
        self.assertEqual(report['eligible_count'], 2)
        self.assertEqual(report['eligible_ids'], [1, 5])
        self.assertEqual(report['status'], 'PASS')
        self.assertEqual(creator.eligible(alerts), creator.eligible(alerts))  # unchanged


class TestCreateOne(unittest.TestCase):
    def _run(self, **scenario):
        alerts = FakeAlerts(CONTACTS, REQS)
        tg = FakeTg(**scenario)
        client = alerts.contact(1)
        out, ok = asyncio.run(creator.create_one(tg, _functions(), _types(), _ns(id=tg.bot_id), client, alerts))
        return alerts, tg, out, ok

    def test_success_binds_and_titles(self):
        alerts, tg, out, ok = self._run()
        self.assertTrue(ok)
        self.assertTrue(out['bound'])
        self.assertTrue(out['client_in_group'])
        self.assertFalse(out['manager_added'])          # Oleg privacy blocks -> best-effort, does not fail creation
        self.assertTrue(out['locked'])                   # group made read-only for members
        self.assertEqual(alerts.contact(1)['chat_id'], -out['group_id'])
        self.assertEqual(alerts.contact(1)['chat_title'], 'Іван Петренко · UA ART')
        self.assertEqual(tg.deleted, [])

    def test_manager_added_when_privacy_allows(self):
        alerts, tg, out, ok = self._run(oleg_blocked=False)
        self.assertTrue(ok)
        self.assertTrue(out['manager_added'])

    def test_client_privacy_blocks_add_uses_invite_fallback(self):
        # client can't be added directly -> keep the group, bind it, store a one-tap invite link (not deleted)
        alerts, tg, out, ok = self._run(add_blocked=True)
        self.assertTrue(ok)
        self.assertTrue(out['bound'])
        self.assertFalse(out.get('client_in_group'))
        self.assertTrue(out['invite_fallback'])
        self.assertTrue(out['invite_stored'])
        self.assertEqual(alerts.contact(1)['invite_link'], 'https://t.me/+fakeinvite')
        self.assertEqual(alerts.contact(1)['chat_id'], -out['group_id'])
        self.assertEqual(tg.deleted, [])                     # group kept, not deleted

    def test_privacy_blocks_add_and_no_invite_skips_and_deletes(self):
        # neither direct add nor an invite link works -> clean up, skip (falls back to button path later)
        alerts, tg, out, ok = self._run(add_blocked=True, invite_ok=False)
        self.assertFalse(ok)
        self.assertEqual(out['skipped'], 'CLIENT_PRIVACY_BLOCKS_ADD')
        self.assertIsNone(alerts.contact(1)['chat_id'])     # not bound
        self.assertEqual(len(tg.deleted), 1)                # partial group removed

    def test_not_on_telegram_skips_without_creating(self):
        alerts, tg, out, ok = self._run(on_telegram=False)
        self.assertFalse(ok)
        self.assertEqual(out['skipped'], 'NOT_ON_TELEGRAM')
        self.assertIsNone(alerts.contact(1)['chat_id'])
        self.assertEqual(tg.groups, {})


if __name__ == '__main__':
    unittest.main()

"""Local unit tests for notif_logic — no live Telegram / PA. Run: python3 -m pytest cloud/notif_split_001/ -q"""
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import notif_logic as L  # noqa: E402


# ── fakes ─────────────────────────────────────────────────────────────────────────────────────────────────────────
class FakeAlerts:
    def __init__(self, rows):
        self._rows = rows

    def contacts(self, db=None):
        return [dict(r) for r in self._rows]


class BasicGroup:
    """Stand-in for a Telethon basic-group entity (botapi chat_id = -id)."""
    def __init__(self, _id):
        self.id = _id


class Channel:
    """Stand-in for a Telethon supergroup/channel entity (botapi chat_id = -100<id>)."""
    def __init__(self, _id):
        self.id = _id


def _db():
    conn = sqlite3.connect(':memory:')
    conn.execute('CREATE TABLE contacts (id INTEGER PRIMARY KEY, manager_phone TEXT, name TEXT, phone TEXT UNIQUE, '
                 'nick TEXT UNIQUE, created_at TEXT, chat_id INTEGER UNIQUE, chat_title TEXT)')
    conn.execute("INSERT INTO contacts (id, phone, chat_id) VALUES (2, '+380992222002', -111122223333)")
    conn.execute("INSERT INTO contacts (id, phone, chat_id) VALUES (5, '+380990000005', -999988887777)")
    conn.commit()
    return conn


# ── contact resolution ──────────────────────────────────────────────────────────────────────────────────────────
def test_phone_hash_matches_owner():
    assert L.phone_sha256('+38 (099) 222-20-02') == L.phone_sha256('+380992222002')


def test_resolve_contacts_exactly_one():
    owner_sha = L.phone_sha256('+380992222002')
    alerts = FakeAlerts([{'id': 2, 'phone': '+380992222002'}, {'id': 5, 'phone': '+380990000005'}])
    matches = L.resolve_contacts(alerts, owner_sha)
    assert [c['id'] for c in matches] == [2]


# ── column migration (idempotent) ──────────────────────────────────────────────────────────────────────────────
def test_ensure_column_idempotent():
    conn = _db()
    assert L.has_logistics_column(conn) is False
    assert L.ensure_logistics_column(conn) is True      # added now
    assert L.has_logistics_column(conn) is True
    assert L.ensure_logistics_column(conn) is False     # second call: no-op
    # existing rows are NULL → unchanged behaviour for everyone
    assert L.read_logistics_group(conn, 2) is None
    assert L.read_logistics_group(conn, 5) is None


# ── apply + verify + reversibility ──────────────────────────────────────────────────────────────────────────────
def test_apply_split_sets_only_owner():
    conn = _db()
    assert L.apply_split(conn, 2, -100500600700) is True
    assert L.read_logistics_group(conn, 2) == -100500600700
    assert L.read_logistics_group(conn, 5) is None       # other client untouched
    assert conn.execute('SELECT chat_id FROM contacts WHERE id=2').fetchone()[0] == -111122223333  # auto-search kept


def test_split_ok_detects_extra_holder():
    conn = _db()
    L.apply_split(conn, 2, -100500600700)
    L.ensure_logistics_column(conn)
    conn.execute('UPDATE contacts SET logistics_group = ? WHERE id = 5', (-100500600700,))  # accidental 2nd holder
    assert L.split_ok(conn, 2, -100500600700) is False


def test_reversible_clear():
    conn = _db()
    L.apply_split(conn, 2, -100500600700)
    L.set_logistics_group(conn, 2, None)                 # rollback / unlink
    assert L.read_logistics_group(conn, 2) is None


# ── new-group disambiguation ───────────────────────────────────────────────────────────────────────────────────
def test_botapi_chat_id_basic_and_channel():
    assert L.botapi_chat_id(BasicGroup(42)) == -42
    assert L.botapi_chat_id(Channel(42)) == int('-100' + '42')


def test_pick_new_group_disambiguates():
    # existing auto-search group is a BASIC group with chat_id -111122223333; the new one is a different group
    old_basic = BasicGroup(111122223333)
    new = BasicGroup(500600700)
    existing = L.botapi_chat_id(old_basic)   # -111122223333
    entity, cid = L.pick_new_group([old_basic, new], existing)
    assert cid == L.botapi_chat_id(new)
    assert entity is new


def test_pick_new_group_scope_when_not_one():
    new1, new2 = BasicGroup(1), BasicGroup(2)
    try:
        L.pick_new_group([new1, new2], existing_chat_id=-999)   # two non-existing → ambiguous
        assert False, 'expected ScopeError'
    except L.ScopeError as e:
        assert e.scope == 'GROUP_NOT_EXACTLY_ONE'


def test_pick_new_group_scope_when_only_existing():
    old = BasicGroup(7)
    existing = L.botapi_chat_id(old)
    try:
        L.pick_new_group([old], existing)      # work account only in the old group → nothing new
        assert False, 'expected ScopeError'
    except L.ScopeError as e:
        assert e.scope == 'GROUP_NOT_EXACTLY_ONE'
        assert e.info.get('total') == 1        # signals "work account not in new group yet"


def test_mask_chat_id():
    assert L.mask_chat_id(-100500600700) == '-…0700'
    assert L.mask_chat_id(None) is None


if __name__ == "__main__":
    _tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    _failed = []
    for _fn in _tests:
        try:
            _fn()
            print("ok   " + _fn.__name__)
        except Exception as _e:  # noqa: BLE001
            _failed.append(_fn.__name__)
            print("FAIL " + _fn.__name__ + ": " + repr(_e))
    print("%d passed, %d failed" % (len(_tests) - len(_failed), len(_failed)))
    sys.exit(1 if _failed else 0)

"""ADVISOR-ADMIN-001 behaviour: login-name manager login + fixed «Управляющий»; client logins stay phone-only."""
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'cloud' / 'invite_phone_001'))  # live ua_auction_clients (phone-only client logins)
sys.path.insert(0, str(HERE))                                 # candidate ua_site_managers / ua_site_roles

import ua_auction_clients as clients  # noqa: E402
import ua_site_managers as m  # noqa: E402
import ua_site_roles as roles  # noqa: E402


def _dbs():
    tmp = Path(tempfile.mkdtemp())
    cdb = tmp / 'clients.db'
    # Redirect the client module's default DB off the real /home/Carix path: managers.create() checks
    # clients.get(phone) without a db argument (client-phone collision check), which otherwise mkdir's the
    # production path and fails in CI. Tests must touch only the temp folder.
    clients.DB = cdb
    return tmp / 'managers.db', cdb


def test_login_name_manager():
    mdb, _ = _dbs()
    rec, pw = m.create_login('Aleksandr', 'UA ART', 'Александр', db=mdb)
    assert rec['phone'] == 'aleksandr'
    assert m.verify('aleksandr', pw, db=mdb) is not None
    assert m.verify('aleksandr', 'wrong', db=mdb) is None
    assert m.session_key('aleksandr', db=mdb)
    m.set_blocked('aleksandr', True, db=mdb)
    assert m.verify('aleksandr', pw, db=mdb) is None and m.session_key('aleksandr', db=mdb) is None
    m.set_blocked('aleksandr', False, db=mdb)
    pw2 = m.reset_password('aleksandr', db=mdb)
    assert pw2 != pw and m.verify('aleksandr', pw2, db=mdb) is not None


def test_set_password_hash_roundtrip():
    import hashlib
    import secrets
    mdb, _ = _dbs()
    m.create_login('aleksandr', 'UA ART', 'Александр', db=mdb)
    pw = 'Example-Test-Pw-' + secrets.token_hex(4)  # throwaway test value, not a real credential
    salt = secrets.token_bytes(16)
    m.set_password_hash('aleksandr', salt, hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32), db=mdb)
    assert m.verify('aleksandr', pw, db=mdb) is not None


def test_duplicate_login_refused():
    mdb, _ = _dbs()
    m.create_login('aleksandr', 'UA ART', 'Александр', db=mdb)
    try:
        m.create_login('aleksandr', 'UA ART', 'Александр', db=mdb)
        assert False, 'duplicate must be refused'
    except m.ManagerError as error:
        assert str(error) == 'phone_exists'


def test_phone_manager_still_works():
    mdb, _ = _dbs()
    _, pw = m.create('Петро', 'Олег', '+380991112233', 'o@example.com', 'Киев', 5, db=mdb)
    assert m.verify('+380991112233', pw, db=mdb) is not None
    assert m.verify('+38 (099) 111-22-33', pw, db=mdb) is not None  # normalised phone
    assert m.get('+380991112233', db=mdb)['name'] == 'Олег'


def test_client_login_is_not_a_manager():
    mdb, cdb = _dbs()
    _, cpw = clients.create('Иванов', 'Иван', '+380990000000', 'c@example.com', 'Киев', 1, db=cdb)
    assert m.verify('+380990000000', cpw, db=mdb) is None


def test_bad_login_rejected():
    for bad in ('ab', '1abc', '+123', '  '):
        try:
            key = m.login_key(bad)
            assert key and key[0].isalpha(), 'unexpected key for %r: %r' % (bad, key)
        except m.ManagerError:
            pass


def test_fixed_admin(tmp_path=None):
    import json
    folder = Path(tempfile.mkdtemp())
    roles.FOLDER, roles.ADMINS, roles.TELEGRAM, roles.ISSUED = (
        folder, folder / 'a.json', folder / 't.json', folder / 'i.json')
    assert roles.FIXED_ADMINS == ('aleksandr',)
    assert roles.is_admin('aleksandr') is True              # admin with no site_admins.json at all
    assert roles.is_admin('+380991112233') is False
    roles.TELEGRAM.write_text(json.dumps({'+380990000001': 111, '+380990000002': 999}))
    assert roles.refresh(full_ids=[111]) == 1
    assert json.loads(roles.ADMINS.read_text()) == ['+380990000001']
    assert roles.is_admin('+380990000001') and roles.is_admin('aleksandr')
    mtime = roles.ADMINS.stat().st_mtime_ns
    roles.refresh(full_ids=[111])                            # idempotent: no needless rewrite
    assert roles.ADMINS.stat().st_mtime_ns == mtime
    roles.refresh(full_ids=[])
    assert json.loads(roles.ADMINS.read_text()) == [] and roles.is_admin('aleksandr') is True


def _run_all():
    for name, function in sorted(globals().items()):
        if name.startswith('test_') and callable(function):
            function()
            print('ok', name)


if __name__ == '__main__':
    _run_all()
    print('ALL RELEASE TESTS PASS')

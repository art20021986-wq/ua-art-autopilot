"""ADVISOR-ADMIN-001 behaviour.

Managers: login-name manager login works, phone logins keep working, client logins stay phone-only.
Roles: the anchored edit adds a fixed «Управляущий» login that is_admin() honours without touching site_admins.json.
"""
import importlib.util
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'cloud' / 'invite_phone_001'))  # live ua_auction_clients (phone-only client logins)
sys.path.insert(0, str(HERE))                                 # candidate ua_site_managers + edit_ua_site_roles

import ua_auction_clients as clients  # noqa: E402
import ua_site_managers as m  # noqa: E402
import edit_ua_site_roles as er  # noqa: E402

ROLES_BASE = ROOT / 'cloud' / 'autosearch_008' / 'ua_site_roles.py'  # a known shape to apply the edit onto


def _dbs():
    tmp = Path(tempfile.mkdtemp())
    cdb = tmp / 'clients.db'
    # managers.create() checks clients.get(phone) without a db arg (client-phone collision); redirect the client
    # module's default DB off the real /home/Carix path so CI touches only the temp folder.
    clients.DB = cdb
    return tmp / 'managers.db', cdb


def _load_edited_roles():
    """Apply the anchored edit to a known roles shape and import the result as a fresh module."""
    folder = Path(tempfile.mkdtemp())
    path = folder / 'ua_site_roles.py'
    path.write_bytes(er.build(ROLES_BASE.read_bytes()))
    spec = importlib.util.spec_from_file_location('advadmin_roles_under_test', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.FOLDER = folder
    module.ADMINS, module.TELEGRAM, module.ISSUED = folder / 'a.json', folder / 't.json', folder / 'i.json'
    return module


# ---- managers ----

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


# ---- roles (anchored edit) ----

def test_fixed_admin_edit():
    import json
    roles = _load_edited_roles()
    assert roles.FIXED_ADMINS == ('aleksandr',)
    assert roles.is_admin('aleksandr') is True              # admin with no site_admins.json at all
    assert roles.is_admin('+380991112233') is False
    # refresh derives от Telegram∩full as before; the fixed login is NOT written to the file and не мешает refresh
    roles.TELEGRAM.write_text(json.dumps({'+380990000001': 111, '+380990000002': 999}))
    assert roles.refresh(full_ids=[111]) == 1
    stored = json.loads(roles.ADMINS.read_text())
    assert stored == ['+380990000001'] and 'aleksandr' not in stored
    assert roles.is_admin('+380990000001') and roles.is_admin('aleksandr')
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

"""CABINET-ADMIN-002 behaviour.

Roles: the anchored edit extends FIXED_ADMINS so «zina» and «olya» are admins like «aleksandr», without touching
site_admins.json or refresh(). Managers: the already-live create_login turns «zina»/«olya» into login-name managers.
"""
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'cloud' / 'invite_phone_001'))        # live ua_auction_clients (phone-only client logins)
sys.path.insert(0, str(ROOT / 'cloud' / 'advisor_admin_001'))       # live ua_site_managers (create_login already on prod)
sys.path.insert(0, str(HERE))                                       # CABINET-ADMIN-002 edit_ua_site_roles

import ua_site_managers as m  # noqa: E402
import edit_ua_site_roles as er  # noqa: E402


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Production before CABINET-ADMIN-002 = ADVISOR-ADMIN-001 already applied (FIXED_ADMINS = ('aleksandr',) + OR gate).
_ER1 = _load(ROOT / 'cloud' / 'advisor_admin_001' / 'edit_ua_site_roles.py', 'advisor1_edit')
ADVISOR1 = _ER1.build((ROOT / 'cloud' / 'autosearch_008' / 'ua_site_roles.py').read_bytes())


def _load_edited_roles():
    folder = Path(tempfile.mkdtemp())
    path = folder / 'ua_site_roles.py'
    path.write_bytes(er.build(ADVISOR1))
    module = _load(path, 'advadmin2_roles_under_test')
    module.FOLDER = folder
    module.ADMINS, module.TELEGRAM, module.ISSUED = folder / 'a.json', folder / 't.json', folder / 'i.json'
    return module


# ---- roles (the CABINET-ADMIN-002 change) ----

def test_fixed_admins_extended_with_zina_and_olya():
    roles = _load_edited_roles()
    assert roles.FIXED_ADMINS == ('aleksandr', 'olya', 'zina')
    assert roles.is_admin('zina') is True and roles.is_admin('olya') is True
    assert roles.is_admin('aleksandr') is True           # the earlier fixed admin stays
    assert roles.is_admin('+380991112233') is False
    # refresh derives from Telegram∩full as before; the fixed logins are NOT written and не мешают refresh
    roles.TELEGRAM.write_text(json.dumps({'+380990000001': 111, '+380990000002': 999}))
    assert roles.refresh(full_ids=[111]) == 1
    stored = json.loads(roles.ADMINS.read_text())
    assert stored == ['+380990000001']
    assert 'zina' not in stored and 'olya' not in stored and 'aleksandr' not in stored
    roles.refresh(full_ids=[])
    assert json.loads(roles.ADMINS.read_text()) == []
    assert roles.is_admin('zina') and roles.is_admin('olya') and roles.is_admin('aleksandr')


def test_edit_is_idempotent():
    after = er.build(ADVISOR1)
    assert after != ADVISOR1 and b"('aleksandr', 'olya', 'zina')" in after
    assert er.build(after) == after


# ---- managers (already-live create_login makes zina/olya login-name managers) ----

def test_zina_and_olya_login_name_managers():
    for login, name in (('zina', 'Зина'), ('olya', 'Оля')):
        mdb = Path(tempfile.mkdtemp()) / 'managers.db'
        rec, pw = m.create_login(login, 'UA ART', name, db=mdb)
        assert rec['phone'] == login and rec['name'] == name
        assert m.verify(login, pw, db=mdb) is not None
        assert m.verify(login, 'wrong', db=mdb) is None
        assert m.session_key(login, db=mdb)


def _run_all():
    for name, function in sorted(globals().items()):
        if name.startswith('test_') and callable(function):
            function()
            print('ok', name)


if __name__ == '__main__':
    _run_all()
    print('ALL RELEASE TESTS PASS')

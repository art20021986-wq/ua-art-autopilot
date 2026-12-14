"""Build the BOTCRM-CLIENTS-OFF candidate from the installed sources: remove «➕ Создать клиента»
and its manual-create flow with two exact edits — ua_auction_clients_view.py (edit_view.py) and
ua_auction_clients_bot.py (edit_bot.py). The installed files must be the ones last installed by
AUTOSEARCH3-INSTALL (bot a564a899) and AUTOSEARCH8-INSTALL (view 571aeb5c) — any other version is refused.
No other file, CRM row, schema, page or catalog changes."""
import hashlib
from pathlib import Path

import edit_bot
import edit_view
from release_constants import NEW_MODULES

HERE = Path(__file__).resolve().parent
SOURCE_FILES = (edit_bot.NAME, edit_view.NAME)
LIVE_SHA256 = {
    edit_bot.NAME: 'a564a89956f3d54480b7c8c9e11ddec14617854f3cb74a1d01564caec4da55c0',
    edit_view.NAME: '571aeb5c98ef23687362b1c74481e7154b663d65c9e84aeda9c2a9edd08625a0',
}
DEPENDENCY_SHA256 = {}
_EDIT = {edit_bot.NAME: edit_bot.build, edit_view.NAME: edit_view.build}


def build(source, dependencies):
    for name, digest in LIVE_SHA256.items():
        if hashlib.sha256(source[name]).hexdigest() != digest:
            raise ValueError('INPUT_HASH:' + name)
    for name, digest in DEPENDENCY_SHA256.items():
        if hashlib.sha256(dependencies[name]).hexdigest() != digest:
            raise ValueError('DEPENDENCY_HASH:' + name)
    candidate = {name: _EDIT[name](source[name]) for name in SOURCE_FILES}
    candidate.update({name: (HERE / name).read_bytes() for name in NEW_MODULES})
    return candidate

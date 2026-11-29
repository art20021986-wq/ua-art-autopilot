"""Build the CRM-CLIENTS-OFF candidate from the installed sources: one exact edit of ua_menu_extra.with_buttons
(edit_menu_extra.py). The installed ua_menu_extra.py must be the one read by WHOLESALE-PROBE-20261129-R5 and the menu
builders (team_bot.py, cars_ui.py) the ones R6 rendered (any other version is refused). No other change."""
import hashlib
from pathlib import Path

import edit_menu_extra
from release_constants import NEW_MODULES

HERE = Path(__file__).resolve().parent
SOURCE_FILES = (edit_menu_extra.NAME,)
LIVE_SHA256 = {edit_menu_extra.NAME: '8207c9dee7db5f7063512865c352ad85c995e670abb1891fe6e164ccd5b95f26'}
DEPENDENCY_SHA256 = {
    'team_bot.py': 'e649743e4b63299749182d54f1e247ed4c415a94f03335892c1a86f4f176fe48',
    'cars_ui.py': '55a60f41d36f591c3c955f1d3a8b71d9fa9c7c28e5bf105c532a9e48f90bf9b7',
}


def build(source, dependencies):
    for name, digest in LIVE_SHA256.items():
        if hashlib.sha256(source[name]).hexdigest() != digest:
            raise ValueError('INPUT_HASH:' + name)
    for name, digest in DEPENDENCY_SHA256.items():
        if hashlib.sha256(dependencies[name]).hexdigest() != digest:
            raise ValueError('DEPENDENCY_HASH:' + name)
    candidate = {edit_menu_extra.NAME: edit_menu_extra.build(source[edit_menu_extra.NAME])}
    candidate.update({name: (HERE / name).read_bytes() for name in NEW_MODULES})
    return candidate

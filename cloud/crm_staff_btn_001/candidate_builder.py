"""Build the CRM-STAFF-BTN-OFF candidate: one exact edit of team_bot.py (edit_team_bot.py); live hash pinned (R5).
No other change."""
import hashlib
from pathlib import Path

import edit_team_bot
from release_constants import NEW_MODULES

HERE = Path(__file__).resolve().parent
SOURCE_FILES = (edit_team_bot.NAME,)
LIVE_SHA256 = {edit_team_bot.NAME: 'e649743e4b63299749182d54f1e247ed4c415a94f03335892c1a86f4f176fe48'}
DEPENDENCY_SHA256 = {
    'cars_ui.py': '55a60f41d36f591c3c955f1d3a8b71d9fa9c7c28e5bf105c532a9e48f90bf9b7',
}


def build(source, dependencies):
    for name, digest in LIVE_SHA256.items():
        if hashlib.sha256(source[name]).hexdigest() != digest:
            raise ValueError('INPUT_HASH:' + name)
    for name, digest in DEPENDENCY_SHA256.items():
        if hashlib.sha256(dependencies[name]).hexdigest() != digest:
            raise ValueError('DEPENDENCY_HASH:' + name)
    candidate = {edit_team_bot.NAME: edit_team_bot.build(source[edit_team_bot.NAME])}
    candidate.update({name: (HERE / name).read_bytes() for name in NEW_MODULES})
    return candidate

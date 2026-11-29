"""Build the JAPAN-SHEET-001 candidate: ua_new_car_bot.py is replaced (pinned installed version, VIN-MVS-INSTALL-20261117)
and five modules are new (release_constants.NEW_MODULES). cars_ui.py, photo_card.py, ai_filter.py, db.py and the other CRM
modules are only imported at run time and are not changed; the preview smoke checks the names this release uses."""
import hashlib
from pathlib import Path

from release_constants import NEW_MODULES

HERE = Path(__file__).resolve().parent
SOURCE_SHA256 = {
    'ua_new_car_bot.py': '257b43805c62d9df9d156de28c7973c4cbeef1fbce716fbb3ca13b2a554fe0e5',  # VIN-MVS-INSTALL-20261117
}
SOURCE_FILES = tuple(SOURCE_SHA256)
DEPENDENCY_SHA256 = {}


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        value = source.get(name)
        if value is None or hashlib.sha256(value).hexdigest() != digest:
            raise ValueError('INPUT_HASH:' + name)
    return {name: (HERE / name).read_bytes() for name in SOURCE_FILES + NEW_MODULES}

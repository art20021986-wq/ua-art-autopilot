"""Build the GLOVIS-LOTTE-001 candidate from the installed sources: the new ua_auction_login.py and one block at the
end of cars_ui.py (edit_cars_ui.py). The block only appends, so the live cars_ui.py is checked by shape (both hooks
there, block absent); the preview records its exact hash in the plan and the install accepts only that file.
No page, catalog, CRM row or other module changes."""
from pathlib import Path

import edit_cars_ui
from release_constants import NEW_MODULES

HERE = Path(__file__).resolve().parent
SOURCE_FILES = (edit_cars_ui.NAME,)
DEPENDENCY_SHA256 = {}


def build(source, dependencies):
    candidate = {edit_cars_ui.NAME: edit_cars_ui.build(source[edit_cars_ui.NAME])}
    candidate.update({name: (HERE / name).read_bytes() for name in NEW_MODULES})
    return candidate

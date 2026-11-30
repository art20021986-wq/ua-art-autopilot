"""Build the JAPAN-TERMS-001 candidate from the installed sources: exact text edits (edit_terms) in stranica.py,
master_card.py and catalog_design_guard.py, plus the new module ua_country_terms.py. The live files are checked by their
anchors (each exactly once); the preview plan pins their before/after hashes and the install refuses any drift.
ua_country_site.py (JAPAN-SITE-INSTALL-20261126 and later) is only read; the smoke checks it has country()."""
from pathlib import Path

import edit_terms
from release_constants import NEW_MODULES

HERE = Path(__file__).resolve().parent
SOURCE_FILES = edit_terms.NAMES
DEPENDENCY_SHA256 = {}


def build(source, dependencies):
    candidate = {name: edit_terms.build(name, source[name]) for name in SOURCE_FILES}
    candidate.update({name: (HERE / name).read_bytes() for name in NEW_MODULES})
    return candidate

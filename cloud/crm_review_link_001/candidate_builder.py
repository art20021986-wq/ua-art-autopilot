"""Build the CRM-REVIEW-LINK-001 candidate from the installed sources: the new ua_review_link.py and a tail on
ua_crm_orders.callback (edit_crm_orders.py). The installed ua_crm_orders.py must be the one read by
CRM-REVIEW-PROBE-20261129 (any other version is refused). No page, catalog, CRM row or other module changes."""
import hashlib
from pathlib import Path

import edit_crm_orders
from release_constants import NEW_MODULES

HERE = Path(__file__).resolve().parent
SOURCE_FILES = (edit_crm_orders.NAME,)
# The live ua_crm_orders.py read by CRM-REVIEW-PROBE-20261129 (installed 2026-11-10 19:06Z).
LIVE_SHA256 = {edit_crm_orders.NAME: '9426c7b3e7bef9b853a67b4f5cd8b411778c3edf221578d2f5647d72a068f9b8'}
DEPENDENCY_SHA256 = {}


def build(source, dependencies):
    for name, digest in LIVE_SHA256.items():
        if hashlib.sha256(source[name]).hexdigest() != digest:
            raise ValueError('INPUT_HASH:' + name)
    candidate = {edit_crm_orders.NAME: edit_crm_orders.build(source[edit_crm_orders.NAME])}
    candidate.update({name: (HERE / name).read_bytes() for name in NEW_MODULES})
    return candidate

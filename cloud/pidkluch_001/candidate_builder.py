"""Build the PIDKLUCH-001 candidate from the installed source: the new ua_pidkluch.py and ua_seo_landings.py with a tail
that passes the landing pages through it last. ua_seo_landings.py must be the one read by PIDKLUCH-PROBE-20261201.
No page is in the plan: after the install the existing ua_seo_index.refresh rewrites the two hub pages."""
import hashlib
from pathlib import Path

import edits
from release_constants import NEW_MODULES

HERE = Path(__file__).resolve().parent
MODULES = (edits.LANDINGS,)
# Read by PIDKLUCH-PROBE-20261201 (run 04:04Z).
LIVE_SHA256 = {edits.LANDINGS: 'fd8b88e6d7935df0c7e400407ab96f7b941fd7cd5e5a97eb11d5963771119c78'}
DEPENDENCY_SHA256 = {}


def targets(root):
    return MODULES


def build(source, dependencies):
    for name, digest in LIVE_SHA256.items():
        if hashlib.sha256(source[name]).hexdigest() != digest:
            raise ValueError('INPUT_HASH:' + name)
    candidate = {edits.LANDINGS: edits.landings(source[edits.LANDINGS])}
    candidate.update({name: (HERE / name).read_bytes() for name in NEW_MODULES})
    return candidate

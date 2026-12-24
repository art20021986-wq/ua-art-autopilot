# -*- coding: utf-8 -*-
"""Build candidate files from the exact installed sources (interface as in cloud/crm_menu_002)."""
import hashlib
from pathlib import Path

import candidate
from release_constants import NEW_MODULES

HERE = Path(__file__).resolve().parent
# team_bot.py current hash is confirmed authoritatively at PREFLIGHT from the live source; None = soft check.
# Correctness is enforced by candidate.team_bot()'s exact-fragment guards (any drift raises, nothing is produced).
SOURCE_SHA256 = {'team_bot.py': None}
DEPENDENCY_SHA256 = {}


def build(source, dependencies):
    for name, digest in {**SOURCE_SHA256, **DEPENDENCY_SHA256}.items():
        value = source.get(name, dependencies.get(name))
        if value is None:
            raise ValueError('INPUT_MISSING:' + name)
        if digest is not None and hashlib.sha256(value).hexdigest() != digest:
            raise ValueError('INPUT_HASH:' + name)
    result = {'team_bot.py': candidate.team_bot(source['team_bot.py'].decode('utf-8')).encode('utf-8')}
    result.update({name: (HERE / name).read_bytes() for name in NEW_MODULES})
    return result

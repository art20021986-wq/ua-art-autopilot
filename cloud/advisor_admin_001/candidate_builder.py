"""Build the ADVISOR-ADMIN-001 candidate: full replacement of two files, live hashes pinned.

ua_site_managers.py — вход менеджера может быть по логину-имени (клиентские логины не трогаются);
ua_site_roles.py — постоянный управляющий по логину (FIXED_ADMINS), права как у владельца.
Если прод этих файлов сдвинулся после AUTOSEARCH-008, сборка падает на INPUT_HASH (ничего не пишется) — это сигнал
пересобрать на свежей версии, а не тихая правка поверх чужих изменений.
"""
import hashlib
from pathlib import Path

from release_constants import NEW_MODULES

HERE = Path(__file__).resolve().parent
SOURCE_FILES = ('ua_site_managers.py', 'ua_site_roles.py')
# Текущие прод-версии (как у AUTOSEARCH-008: managers protected, roles after).
LIVE_SHA256 = {
    'ua_site_managers.py': 'bf4e7b675b82380bcc40c5265566ca69a4d47be2ad2689b71802c4a25ad5662f',
    'ua_site_roles.py': '13ff282999eaf9e44ac5e31fbedfe459e36289ae5c2b06b2d611f6d0d176a784',
}
DEPENDENCY_SHA256 = {}  # ничего жёстко не пиним: интеграцию проверяет smoke на живом коде


def build(source, dependencies):
    for name, digest in LIVE_SHA256.items():
        if hashlib.sha256(source[name]).hexdigest() != digest:
            raise ValueError('INPUT_HASH:' + name)
    for name, digest in DEPENDENCY_SHA256.items():
        if hashlib.sha256(dependencies[name]).hexdigest() != digest:
            raise ValueError('DEPENDENCY_HASH:' + name)
    candidate = {name: (HERE / name).read_bytes() for name in SOURCE_FILES}
    candidate.update({name: (HERE / name).read_bytes() for name in NEW_MODULES})
    return candidate

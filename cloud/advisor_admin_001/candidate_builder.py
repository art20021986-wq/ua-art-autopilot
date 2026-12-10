"""Build the ADVISOR-ADMIN-001 candidate.

Two files change:
- ua_site_managers.py — ПОЛНАЯ замена (вход менеджера может быть по логину-имени; клиентские логины не трогаются).
  Живой прод этого файла = bf4e7b67… (подтверждено на превью R3), поэтому полная замена точна и ничего не откатывает.
- ua_site_roles.py — ХИРУРГИЧЕСКАЯ правка по якорю is_admin() (edit_ua_site_roles): добавляет FIXED_ADMINS. Полный хэш
  roles НЕ пинится (на проде он менялся позже снимков в репозитории); якорь одинаков во всех версиях, правка ложится на
  живой файл и не затирает чужие изменения. Нет якоря / он не один → EDIT_TARGET (ничего не пишется).
"""
import hashlib
from pathlib import Path

import edit_ua_site_roles

HERE = Path(__file__).resolve().parent
FULL_FILES = ('ua_site_managers.py',)
EDIT_MODULES = {edit_ua_site_roles.NAME: edit_ua_site_roles}
SOURCE_FILES = FULL_FILES + tuple(EDIT_MODULES)  # все файлы, читаемые с прод-сервера
# Пинится только полная замена (её живой хэш известен и подтверждён). Правка по якорю не пинит полный хэш.
LIVE_SHA256 = {
    'ua_site_managers.py': 'bf4e7b675b82380bcc40c5265566ca69a4d47be2ad2689b71802c4a25ad5662f',
}
DEPENDENCY_SHA256 = {}  # интеграцию проверяет smoke на живом коде


def build(source, dependencies):
    for name, digest in LIVE_SHA256.items():
        if hashlib.sha256(source[name]).hexdigest() != digest:
            raise ValueError('INPUT_HASH:' + name)
    for name, digest in DEPENDENCY_SHA256.items():
        if hashlib.sha256(dependencies[name]).hexdigest() != digest:
            raise ValueError('DEPENDENCY_HASH:' + name)
    candidate = {name: (HERE / name).read_bytes() for name in FULL_FILES}
    for name, module in EDIT_MODULES.items():
        candidate[name] = module.build(source[name])
    return candidate

"""Build the CABINET-ADMIN-002 candidate.

Меняется ОДИН файл: ua_site_roles.py — хирургическая правка по якорю FIXED_ADMINS (edit_ua_site_roles), ИДЕМПОТЕНТНАЯ:
если живой файл уже несёт ('aleksandr', 'olya', 'zina') — кандидат == живой (before==after, нулевой diff); иначе
расширяет кортеж. Полный хэш roles НЕ пинится (правка версионно-независима по якорю, как и в ADVISOR-ADMIN-001). Нет
якоря и не применено → EDIT_TARGET (ничего не пишется). ua_site_managers.py НЕ переустанавливается (create_login уже на
проде) и остаётся в PROTECTED.
"""
import hashlib
from pathlib import Path

import edit_ua_site_roles

HERE = Path(__file__).resolve().parent
FULL_FILES = ()
EDIT_MODULES = {edit_ua_site_roles.NAME: edit_ua_site_roles}
SOURCE_FILES = FULL_FILES + tuple(EDIT_MODULES)  # файлы, читаемые с прод-сервера: ('ua_site_roles.py',)
LIVE_SHA256 = {}          # полный хэш roles не пинится: правка по якорю + идемпотентность + EDIT_TARGET-страховка
DEPENDENCY_SHA256 = {}    # интеграцию проверяет smoke на живом коде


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

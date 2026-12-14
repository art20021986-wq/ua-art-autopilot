"""Build the ADVISOR-ADMIN-001 candidate.

Two files change:
- ua_site_managers.py — ПОЛНАЯ замена (вход менеджера может быть по логину-имени; клиентские логины не трогаются).
  R9' (доустановка 11.12): живой прод этого файла уже = целевой d328e6bc… (ADVISOR-ADMIN уже применён на проде; откат
  застрял и прод де-факто в целевом состоянии), поэтому пин = d328e6bc и полная замена кладёт тот же файл → before==after
  (идемпотентно, нулевой diff), а install лишь подтверждает прод и выдаёт логин.
- ua_site_roles.py — ХИРУРГИЧЕСКАЯ правка по якорю is_admin() (edit_ua_site_roles), ИДЕМПОТЕНТНАЯ: если живой файл уже
  несёт FIXED_ADMINS/OR-ветку — кандидат == живой (before==after); иначе добавляет FIXED_ADMINS по якорю. Полный хэш roles
  НЕ пинится. Нет якоря и не применено → EDIT_TARGET (ничего не пишется).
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
    'ua_site_managers.py': 'd328e6bc2b86bd638bc20679d9961b445c8e923a641612c552517ac671198e38',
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

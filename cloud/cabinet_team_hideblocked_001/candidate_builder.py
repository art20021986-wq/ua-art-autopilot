"""Build the CABINET-TEAM-HIDEBLOCKED-001 candidate.

Меняется ОДИН файл: ua_lot_alerts_web.py — хирургическая правка по якорю (edit_team), ИДЕМПОТЕНТНАЯ: в списке
«Команда» (_team) пропускаем убранных (заблокированных) менеджеров; их данные и журнал в базе сохраняются. Остальной
файл не трогаем. Полный хэш НЕ пинится (правка по якорю + идемпотентность + EDIT_TARGET-страховка): применяется к любой
живой версии файла, где есть якорь; если якоря нет — prepare() падает EDIT_TARGET и ничего не пишет.
"""
import hashlib
from pathlib import Path

import edit_team

HERE = Path(__file__).resolve().parent
FULL_FILES = ()
EDIT_MODULES = {edit_team.NAME: edit_team}
SOURCE_FILES = FULL_FILES + tuple(EDIT_MODULES)  # файлы, читаемые с прод-сервера: ('ua_lot_alerts_web.py',)
LIVE_SHA256 = {}          # полный хэш не пинится: правка по якорю + идемпотентность + EDIT_TARGET-страховка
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

"""Build the CABINET-TEAM-HIDEBLOCKED-001 candidate.

One file changes: ua_lot_alerts_web.py — ПОЛНАЯ замена живого файла на тот же файл с одной правкой в _team: убранные
(заблокированные) менеджеры не попадают в список «Команда» (их данные и журнал в базе сохраняются). Больше ничего.
Живой хэш файла пинится (LIVE_SHA256) — если прод отличается, prepare() упадёт INPUT_HASH и ничего не запишет.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
FULL_FILES = ('ua_lot_alerts_web.py',)
EDIT_MODULES = {}
SOURCE_FILES = FULL_FILES + tuple(EDIT_MODULES)  # все файлы, читаемые с прод-сервера
# Пинится только полная замена: её живой хэш известен и подтверждён (CABSEARCHV2-INSTALL-20261211, прод = 6e99433a…).
LIVE_SHA256 = {
    'ua_lot_alerts_web.py': '6e99433a3553fef981ecd61673c68af1612350673e88e850a0a3a3ab5aa047e8',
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

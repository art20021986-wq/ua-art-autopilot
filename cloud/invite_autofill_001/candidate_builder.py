"""Build the INVITE-AUTOFILL-001 candidate from the installed files (after INVITE-PHONE-001).

Owner 11.12: «➕ Новий клієнт / Запросити клієнта» — у полей Прізвище / Ім'я / Телефон штатные токены автозаполнения
(family-name / given-name / tel), чтобы имя и номер подставлялись у любого, кто заполняет форму (не только у владельца
на его iPhone). Меняется только video/kabinet.html: ua-manager-v12 снимается побайтно и ставится v13 (те же поля,
изменены только атрибуты autocomplete и id версии). Серверные модули не трогаем.
"""
import hashlib
from pathlib import Path

import cabinet_manager
import page_strip

HERE = Path(__file__).resolve().parent
CABINET = 'video/kabinet.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {
    CABINET: 'b8646c4458a8bfa3a24b240be8fc34a93a494f476b4a62a0b0d1909654e9082e',
}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    return cabinet_manager.cabinet(page_strip.strip(live))


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise ValueError('INPUT_HASH:' + name)
    candidate = {name: (HERE / name).read_bytes() for name in REPLACED + NEW}
    candidate[CABINET] = page(source[CABINET].decode('utf-8')).encode('utf-8')
    return candidate

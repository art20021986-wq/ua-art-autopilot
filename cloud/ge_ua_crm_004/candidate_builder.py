"""Build the GE-UA-CRM-004 candidate: VIN autofill on the client delivery order form.

Two existing files are replaced in full, nothing else is touched:
  ua_logistics_web.py     + GET /api/logistics/vin_decode (reuses the installed vin_brand + ua_vin_decode/vPIC);
                            every other route unchanged.
  video/logistika.html    the order form gets a VIN field with a «Определить» button and separate Марка/Модель/Год
                            fields; the old single «Авто: марка, модель, год» field is removed; RU/UA/KA kept.
No module import, CRM, database or bot change; the POST order contract is unchanged.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
WEB = 'ua_logistics_web.py'
PAGE = 'video/logistika.html'
# server path -> local file in this package
SOURCES = {WEB: 'ua_logistics_web.py', PAGE: 'logistika.html'}
TARGETS = (WEB, PAGE)        # existing files replaced in place
DEPENDENCY_SHA256 = {}


def targets(root):
    """Existing files the candidate replaces in place (read for the before-sha)."""
    return TARGETS


def build(source, dependencies):
    """{server path: new bytes}. source holds the current server bytes of each target (before-sha check)."""
    return {name: (HERE / local).read_bytes() for name, local in SOURCES.items()}


def is_page(name):
    return name.endswith('.html')

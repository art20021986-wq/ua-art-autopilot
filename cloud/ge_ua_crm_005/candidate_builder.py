"""Build the GE-UA-CRM-005 candidate: brand/model/year autocomplete on the client delivery order form.

One existing file is replaced in full, nothing else is touched:
  video/logistika.html    the single «Авто: марка, модель, год» text field becomes three search pickers
                          (Марка / Модель / Рік випуску) reusing the live car-search component
                          (/video/order/search-picker.js, MAKE-SEARCH-001) and the shared makes catalog
                          (/api/orders/bootstrap → preferences.makes); manual entry stays; VIN unchanged.
No module, CRM, database or bot change; the POST order contract (car string + VIN) is unchanged.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGE = 'video/logistika.html'
# server path -> local file in this package
SOURCES = {PAGE: 'logistika.html'}
TARGETS = (PAGE,)            # existing file replaced in place
DEPENDENCY_SHA256 = {}


def targets(root):
    """Existing files the candidate replaces in place (read for the before-sha)."""
    return TARGETS


def build(source, dependencies):
    """{server path: new bytes}. source holds the current server bytes of each target (before-sha check)."""
    return {name: (HERE / local).read_bytes() for name, local in SOURCES.items()}


def is_page(name):
    return name.endswith('.html')

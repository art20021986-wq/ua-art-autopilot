"""Build the CRM-THREE-BUTTONS-001 candidate from the installed sources: one exact edit of ua_crm_orders_view.home
(edit_orders_view.py). The installed ua_crm_orders_view.py must be the one read by WHOLESALE-PROBE-20261129-R3 (any
other version is refused). No page, catalog, CRM row or other module changes."""
import hashlib
from pathlib import Path

import edit_orders_view
from release_constants import NEW_MODULES

HERE = Path(__file__).resolve().parent
SOURCE_FILES = (edit_orders_view.NAME,)
# The live ua_crm_orders_view.py read by WHOLESALE-PROBE-20261129-R3 (= cloud/lead_groups_001/ua_crm_orders_view.py).
LIVE_SHA256 = {edit_orders_view.NAME: '030c3963f385823c12492073e673bbe94893b5ad136b33529b0568ab677a5352'}
# The callers of home(), pinned: the extra rows (search, finance, back) come from ua_crm_orders._extra_rows.
DEPENDENCY_SHA256 = {
    'ua_crm_orders.py': '2b4e2319e75cad1c72e62b31f9e6d7c911153c66b1183c989689c9b1dcbe1feb',
    'ua_finance_crm.py': 'f107a940f3e4b702a88b561c54f91c16072bdfd689f3f315808208eb4cf59e61',
}


def build(source, dependencies):
    for name, digest in LIVE_SHA256.items():
        if hashlib.sha256(source[name]).hexdigest() != digest:
            raise ValueError('INPUT_HASH:' + name)
    for name, digest in DEPENDENCY_SHA256.items():
        if hashlib.sha256(dependencies[name]).hexdigest() != digest:
            raise ValueError('DEPENDENCY_HASH:' + name)
    candidate = {edit_orders_view.NAME: edit_orders_view.build(source[edit_orders_view.NAME])}
    candidate.update({name: (HERE / name).read_bytes() for name in NEW_MODULES})
    return candidate

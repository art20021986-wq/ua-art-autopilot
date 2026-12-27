"""CRM-ROUTE (crm_route_001) — task ids and package path in one place.

Adds the route editor to the logistics backend (owner Вариант 2, step 2): two surgical anchor-based patches —
ua_logistics.py (ROUTE_TYPES/EUROPORTS, additive race-safe lazy migration adding orders.route_type/europort,
set_route) and ua_logistics_web.py (STAFF_POST+'route', staff_action 'route' branch -> store.set_route + client
_event, _route_line, text_uk 'route'). No money-model change (that is step 3). Reversible (restore both module
byte-copies); logistics.db is snapshotted (never auto-overwritten — the migration is additive). Governed cycle:
backup (both modules + DB snapshot) -> bot pause + writer-exclusion -> apply -> verify -> reload -> bot resume.
"""
PREVIEW_TASK = 'CRM-ROUTE-PREFLIGHT-20261227-R4'
INSTALL_TASK = 'CRM-ROUTE-INSTALL-20261227-R3'
PACKAGE = 'cloud/crm_route_001'

"""CRM-RORODEST-001 (crm_rorodest_001) — task ids and package path in one place.

Owner 2026-12-31: four «Куда · Украина» route points + route-change attribution.
  - ua_logistics.py (store): DESTS gains 'terminal_odesa' and 'terminal_vinnytsia' (validation list only; `dest` is a
    TEXT column — no schema change, no migration, existing orders/money untouched).
  - ua_logistics_web.py (web): DEST_UK Ukrainian labels for the two new points; action 'route' records WHO (manager
    full name) + WHEN (date/time) into the client route-change notification, persisted by the existing store.notify
    feed journal. The route action already lives in staff_action — clients cannot change the route.
No payments logic change. Governed cycle: backup (both modules + logistics.db byte snapshot) -> bot pause -> apply ->
verify (money invariant: every existing payment + per-order paid total preserved) -> reload -> bot resume.
"""
PREVIEW_TASK = 'CRM-RORODEST-PREFLIGHT-20261231-R3'
INSTALL_TASK = 'CRM-RORODEST-INSTALL-20261231-R3'
PACKAGE = 'cloud/crm_rorodest_001'

"""CRM-ROROSRV-001 (crm_roroserver_001) — task ids and package path in one place.

Server release (owner 2026-12-30, approved Картинка 14): additive backend patch so Ro-Ro route stages are stored
PER ORDER (no container). ua_logistics.py gains the order_stages table (PK order_id,stage), a one-time migration that
un-assigns Ro-Ro orders from containers (and deletes the now-empty inactive ones), order_stage_set_date(), per-order
media on any stage for Ro-Ro, item['ostages'] in the light order view, and form_container refusing Ro-Ro orders.
ua_logistics_web.py gains the 'order_stage_date' action. No payments logic change; CONFIRMED money untouched. Governed
cycle: backup (both modules + logistics.db byte snapshot) -> bot pause -> apply -> verify (money invariant) -> reload ->
bot resume. logistics.db is NOT auto-restored on rollback (the migration is additive/idempotent).
"""
PREVIEW_TASK = 'CRM-ROROSRV-PREFLIGHT-20261230-R3'
INSTALL_TASK = 'CRM-ROROSRV-INSTALL-20261230-R2'
PACKAGE = 'cloud/crm_roroserver_001'

"""CRM-RORONOTIFY-001 (crm_roronotify_001) — task ids and package path in one place.

Owner 2026-12-31: additive backend patch to ua_logistics_web.py only — a new staff action 'order_stage_notify' that
publishes a Ro-Ro route stage (sets its date via the existing order_stage_set_date) and sends the client the stage
message + that stage's photos/videos through the existing _event/telegram path, plus the Ukrainian text for it
(kind 'rorostage'). ua_logistics.py (store) is untouched and byte-protected. No payments logic change. Governed cycle:
backup (web module + logistics.db byte snapshot) -> bot pause -> apply -> verify (money invariant) -> reload -> bot resume.
"""
PREVIEW_TASK = 'CRM-RORONOTIFY-PREFLIGHT-20261231-R3'
INSTALL_TASK = 'CRM-RORONOTIFY-INSTALL-20261231-R3'
PACKAGE = 'cloud/crm_roronotify_001'

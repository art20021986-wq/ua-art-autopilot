"""CRM-STAGEUPD-001 (crm_stageupd_001) — task ids and package path in one place.

Server release stage 1 (owner 2026-12-29): two surgical, display-only anchor-based patches to the logistics backend —
ua_logistics.py (_declared_list returns the declarer label `by`, surfacing the pay_declared.by that is already stored at
declare time) and ua_logistics_web.py (the 'declare' branch records the declarer NAME from the login instead of the
phone; GET board adds me={name,is_owner,is_admin} of the viewer). No schema change, no new table, no payments logic
change: CONFIRMED payments and the OWNERPAY owner-only confirm gate are untouched. Reversible (restore both module
byte-copies); logistics.db is snapshotted, never written. Governed cycle: backup (both modules + DB snapshot) -> bot
pause + writer-exclusion -> apply -> verify (incl. money invariant) -> reload -> bot resume.
"""
PREVIEW_TASK = 'CRM-STAGEUPD-PREFLIGHT-20261229'
INSTALL_TASK = 'CRM-STAGEUPD-INSTALL-20261229'
PACKAGE = 'cloud/crm_stageupd_001'

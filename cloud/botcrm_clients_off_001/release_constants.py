"""BOTCRM-CLIENTS-OFF: «➕ Создать клиента» and its manual-create flow off the CRM auction-clients
screen (owner 2026-12-10, session 54; clients are created only on the site by invitation)."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
# PREVIEW_TASK carries the active retry suffix so the controller's context() accepts the launched task_id
# (R1/R2/R3 preview attempts are terminal; R4 re-runs the same re-anchored package after the lock reconciliation).
PREVIEW_TASK = 'BOTCRM-NEWOFF-PREFLIGHT-20261210-R4'
INSTALL_TASK = 'BOTCRM-NEWOFF-INSTALL-20261210'
PACKAGE = 'cloud/botcrm_clients_off_001'
NEW_MODULES = ()

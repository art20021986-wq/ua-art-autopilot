"""BOTCRM-CLIENTS-OFF: «➕ Создать клиента» and its manual-create flow off the CRM auction-clients
screen (owner 2026-12-10, session 54; clients are created only on the site by invitation)."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
# Both carry the active retry suffix so the controller's context() accepts the launched task_id and so a fresh
# install is not blocked by the earlier base install id (its files, autostart ledger and nonce are consumed on
# main from the #1514 validate failure — STORAGE_PROBE_STALE). R5 preview runs back-to-back before install so the
# storage probe stays inside the 15-min claim window.
PREVIEW_TASK = 'BOTCRM-NEWOFF-PREFLIGHT-20261210-R5'
INSTALL_TASK = 'BOTCRM-NEWOFF-INSTALL-20261210-R2'
PACKAGE = 'cloud/botcrm_clients_off_001'
NEW_MODULES = ()

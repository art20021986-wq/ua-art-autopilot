"""CRM-RORODEST-STAFFPOST (owner 2027-01-02, from the owner's live test): «Сообщить» returned «Не получилось» and Ro-Ro
per-order stage dates would not save. Root cause (read-only server probe): the POST handler only dispatches actions in
the STAFF_POST whitelist, else returns 404 → «Не получилось»; order_stage_notify / order_stage_date / stage_date were
added to staff_action but never to STAFF_POST. Web-only fix: one edit adds those three actions to STAFF_POST (marker
roro-staffpost-v1). Store untouched; no DB/money/schema change."""
PREVIEW_TASK = 'CRM-RORODEST-STAFFPOST-PREFLIGHT-20270102-R1'
INSTALL_TASK = 'CRM-RORODEST-STAFFPOST-INSTALL-20270102-R1'
PACKAGE = 'cloud/crm_rorodest_003'

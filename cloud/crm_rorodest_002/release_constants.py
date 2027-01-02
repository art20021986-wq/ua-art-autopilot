"""CRM-RORODEST-FIX (owner 2027-01-01, from the owner's live test): «Сообщить» returned «Не получилось» when an order's
«Куда · Украина» (dest) was not set — text_uk/_route_line read the city label with a hard index DEST_UK[dest] → KeyError.
Web-only fix: three surgical edits replace DEST_UK[dest] with a safe DEST_UK.get(dest, '—') (marker rorodest-v2), so a
not-yet-chosen destination shows «—» instead of crashing the notification. Store untouched; no DB/money/page change."""
PREVIEW_TASK = 'CRM-RORODEST-FIX-PREFLIGHT-20270102-R1'
INSTALL_TASK = 'CRM-RORODEST-FIX-INSTALL-20270102-R1'
PACKAGE = 'cloud/crm_rorodest_002'

"""CRM-CLIENTS-FRONT (owner 02.01 «добавь клиентов»). Page-only change to video/logistika_work.html (marker
clientsreg-front-v1): S.clients merges the board's `registered` list (from CRM-CLIENTS backend) into the «Клиенты»
screen, so managers see every registered client, not only those with a logistics order. Built inline JS node --check'd.
NB: SOURCE_SHA256 pinned to current live 4f863fef; if the DESTSTAGE fix installs first, re-pin to its built page sha
(edits don't overlap — destfix is in roroOrderBlock, this is in S.clients)."""
PREVIEW_TASK = 'CRM-CLIENTS-FRONT-PREFLIGHT-20270102-R1'
INSTALL_TASK = 'CRM-CLIENTS-FRONT-INSTALL-20270102-R1'
PACKAGE = 'cloud/crm_clients_front'

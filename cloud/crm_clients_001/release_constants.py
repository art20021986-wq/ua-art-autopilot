"""CRM-CLIENTS backend (owner 02.01 «добавь клиентов, основа бизнеса»; approved «первая да»). Web-only change to
ua_logistics_web.py (marker clientsreg-v1): the staff board gains a `registered` list of all registered site clients
(ua_auction_clients.all_clients(), PUBLIC fields only) so managers see every client in CRM, not only those with a
logistics order. Defensive (try/except → []), no store/DB/money change. Frontend merge in crm_clients_front."""
PREVIEW_TASK = 'CRM-CLIENTS-PREFLIGHT-20270102-R1'
INSTALL_TASK = 'CRM-CLIENTS-INSTALL-20270102-R1'
PACKAGE = 'cloud/crm_clients_001'

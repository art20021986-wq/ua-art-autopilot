"""CRM-MONEYUI-001: the money screen on the order card (s1b) of video/logistika_work.html — Stage 3 frontend for the
approved prototype order screen, wired to the CRM-MONEY backend endpoints (set_price / declare_payment / delete_declared
/ confirm_declared, and the o.price/o.paid/o.declared/o.declared_list board fields)."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'CRM-MONEYUI-PREFLIGHT-20261228-R2'
INSTALL_TASK = 'CRM-MONEYUI-INSTALL-20261228-R2'
PACKAGE = 'cloud/crm_moneyui_001'

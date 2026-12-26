"""CRM-HOME-001: rebuild the owner-cabinet HOME screen to match the approved prototype one-to-one — hero → «Доставки и
заявки», «💳 Оплаты на подтверждение (подтверждает только владелец)» queue, «🔔 Уведомления» + «Все уведомления ›», a
6-item menu, foot note — and add the unified «Доставки и заявки» screen (S.deliveries). Static page only (owner 26.12)."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'HOME-PREFLIGHT-20261226'
INSTALL_TASK = 'HOME-INSTALL-20261226'
PACKAGE = 'cloud/crm_home_001'

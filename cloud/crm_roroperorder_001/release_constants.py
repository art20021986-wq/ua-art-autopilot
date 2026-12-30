"""CRM-ROROPERORDER-001: split the «Доставки и заявки» screen (S.deliveries) of video/logistika_work.html into two
folders — «📥 Заявки» (new requests, no payment yet) and «📦 Заказы» (advance confirmed · in work) — owner request
2026-12-29 («Когда заходишь, должно быть две папки. Кто в заявке дал и кто в заказах»). Page-only change; the order
cards and их переход в карточку (s1b) не меняются."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'CRM-ROROPERORDER-PREFLIGHT-20261230-R11'
INSTALL_TASK = 'CRM-ROROPERORDER-INSTALL-20261230-R11'
PACKAGE = 'cloud/crm_roroperorder_001'

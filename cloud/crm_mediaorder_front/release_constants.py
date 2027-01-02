"""CRM-PAYNOTIF (owner backlog #7): owner notification when a manager declares a prepayment, and a tap that opens
that order's card. Page-only change to video/logistika_work.html (marker paynotif-v1): events() gains a
«💳 Внесена предоплата … ждёт подтверждения» item built from the order's declared_list (go→s1b card), and ev() renders
a data-arg so a tap opens the specific order card. No server/DB/money change; the built inline JS is node --check'd."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'CRM-MEDIAORDER-FRONT-PREFLIGHT-20270102-R1'
INSTALL_TASK = 'CRM-MEDIAORDER-FRONT-INSTALL-20270102-R1'
PACKAGE = 'cloud/crm_mediaorder_front'

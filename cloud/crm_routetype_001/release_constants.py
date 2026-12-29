"""CRM-ROUTETYPE-001: rename the route-type option «Контейнеровоз» → «Контейнер» in the route editor (routeui-v1) of
the owner/manager CRM page video/logistika_work.html (owner request 2026-12-29 «Тип маршрута измени. Вместо
контейнеровоз — контейнер»). Page-only change: the pill now reads and stores «Контейнер», and any order that still
carries the old «Контейнеровоз» value shows and re-saves as «Контейнер» (no server module, no CRM/DB write)."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'CRM-ROUTETYPE-PREFLIGHT-20261229'
INSTALL_TASK = 'CRM-ROUTETYPE-INSTALL-20261229'
PACKAGE = 'cloud/crm_routetype_001'

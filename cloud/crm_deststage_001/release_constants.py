"""CRM-DESTSTAGE (owner замечание 02.01): убрать лишний этап «Растаможка · Одесса» из карточки заказа. Растаможка
проходит на таможенном терминале (это и есть пункт назначения), поэтому отдельный этап дублирует назначение. Page-only
change to video/logistika_work.html (marker destfix-v1): в roroOrderBlock массив этапов теряет [4,"Растаможка · Одесса"],
а назначение city(o.dest) становится финальным этапом для всех маршрутов (push ключ 5, даты не теряются). No server/DB
change; the built inline JS is node --check'd."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'CRM-DESTSTAGE-PREFLIGHT-20270102-R9'
INSTALL_TASK = 'CRM-DESTSTAGE-INSTALL-20270102-R1'
PACKAGE = 'cloud/crm_deststage_001'

"""CRM-ROROSAYBTN-001 (owner 2026-12-31): on the per-order Ro-Ro card in video/logistika_work.html, add a green
«🔔 Сообщить» button next to «Добавить фото/видео» (press, with a confirm, publishes the stage — sets its date — and
notifies the client with that stage's photos/videos via the backend order_stage_notify action), and REMOVE the manual
«Сохранить дату» row. Page-only change; the stage's date still shows once set; nothing sends until the owner presses.
Requires the CRM-RORONOTIFY-001 backend (order_stage_notify action) to be live first."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'CRM-ROROSAYBTN-PREFLIGHT-20261231-R1'
INSTALL_TASK = 'CRM-ROROSAYBTN-INSTALL-20261231-R1'
PACKAGE = 'cloud/crm_rorosay_001'

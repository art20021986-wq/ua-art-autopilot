"""CRM-RORODEST-FRONT (owner 2026-12-31): on the (staff-only) route editor in video/logistika_work.html, expose the four
«Куда · Украина» points — Одесса, Таможенный терминал Одесса, Киев, Таможенный терминал Винница — teach city() the two
new codes for the route line, and add the note «⚠ Маршрут меняет только управляющий. Клиент маршрут не меняет.» at the
bottom. Page-only change (marker rorodest-front-v1); saybtn-v2 date/«Сообщить», money, documents and the CRM shell stay.
REQUIRES the CRM-RORODEST-001 backend (store DESTS with the two terminals + web DEST_UK) to be live first."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'CRM-RORODEST-FRONT-PREFLIGHT-20261231-R1'
INSTALL_TASK = 'CRM-RORODEST-FRONT-INSTALL-20261231-R1'
PACKAGE = 'cloud/crm_rorosay_002'

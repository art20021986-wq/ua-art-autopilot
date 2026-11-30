"""JAPAN-SHEET-001: a Japanese car from its auction sheet in «Создать новое объявление» of the CRM bot (owner 2026-11-29)."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'JAPAN-SHEET-PREFLIGHT-20261129-R3'  # R1 46425494532: no Pillow in the runner; R2 46432597600: smoke unpacking bug
INSTALL_TASK = 'JAPAN-SHEET-INSTALL-20261129'
PACKAGE = 'cloud/japan_sheet_001'
NEW_MODULES = ('ua_sheet_ai.py', 'ua_car_photo.py', 'ua_japan_draft.py', 'ua_japan_card.py', 'ua_japan_bot.py')

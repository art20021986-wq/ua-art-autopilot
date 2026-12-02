"""The home page sections, the strip of our cars instead of the photo, the CRM home photo button out (HOME-BLOCKS-002,
owner 2026-11-29)."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
# Installed 30.11 (HOME-BLOCKS2-INSTALL-20261129, run 46394887368); update 01.12 HOME-BLOCKS2-SYNC-INSTALL-20261201
# (run 46528088474). Update 02.12 (owner): no back/forward arrows on the home strips, our cars as tall as the auction cards.
PREVIEW_TASK = 'HOME-BLOCKS2-ARROWS-PREFLIGHT-20261202'
INSTALL_TASK = 'HOME-BLOCKS2-ARROWS-INSTALL-20261202'
PACKAGE = 'cloud/home_blocks_002'
# Checked before and after the install: only pages that exist before it (video/home/own.html is new; the controller
# checks it after the install).
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/katalog.html',
                 'https://www.uaart.com.ua/video/korea.html')

"""The home page sections, the strip of our cars instead of the photo, the CRM home photo button out (HOME-BLOCKS-002,
owner 2026-11-29)."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'HOME-BLOCKS2-PREFLIGHT-20261130-R3'  # R1 PASS run 46255745576; R2 superseded (lazy photos), never launched
INSTALL_TASK = 'HOME-BLOCKS2-INSTALL-20261129'
PACKAGE = 'cloud/home_blocks_002'
# Checked before and after the install: only pages that exist before it (video/home/own.html is new; the controller
# checks it after the install).
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/katalog.html',
                 'https://www.uaart.com.ua/video/korea.html')

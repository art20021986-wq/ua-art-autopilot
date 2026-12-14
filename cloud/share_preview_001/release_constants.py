"""Per-lot Telegram link preview (SHARE-PREVIEW-001, owner «Да» 2026-12-11 on the before/after example)."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'SHARE-PREVIEW-PREFLIGHT-20261211-R2'
INSTALL_TASK = 'SHARE-PREVIEW-INSTALL-20261211'
PACKAGE = 'cloud/share_preview_001'
# Checked before and after the install: pages that must stay healthy (unchanged by this release).
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/korea.html',
                 'https://www.uaart.com.ua/video/japan.html', 'https://www.uaart.com.ua/video/order/lot-share.js')

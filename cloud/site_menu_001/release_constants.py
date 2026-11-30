"""The site menu, «Особистий кабінет» and the one login window (SITE-MENU-001, owner 2026-11-29)."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'SITE-MENU-PREFLIGHT-20261130-R3'  # + SITE-EMAIL-001
PREVIEW_TASK_R2 = 'SITE-MENU-PREFLIGHT-20261130-R2'  # 20261129: no server ua_korea_login.py; 20261130 PASS, then the
# daily check's service-page filter (share copies, reports) was added
INSTALL_TASK = 'SITE-MENU-INSTALL-20261130'
PACKAGE = 'cloud/site_menu_001'
# Checked before and after the install: only pages that exist before it (video/order/ua-login.js is new; the controller
# checks it after the install).
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/katalog.html',
                 'https://www.uaart.com.ua/video/korea.html', 'https://www.uaart.com.ua/video/podbor.html')

"""The home page sections in the site menu (MENU-SECTIONS-001, owner «Да» 2026-11-30 on 49-MENU-SECTIONS.png), on top
of SITE-EMAIL-001."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'MENU-SECTIONS-PREFLIGHT-20261130'
INSTALL_TASK = 'MENU-SECTIONS-INSTALL-20261130'
PACKAGE = 'cloud/menu_sections_001'
# Checked before and after the install: pages that exist before it.
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/katalog.html',
                 'https://www.uaart.com.ua/video/korea.html', 'https://www.uaart.com.ua/video/info.html')

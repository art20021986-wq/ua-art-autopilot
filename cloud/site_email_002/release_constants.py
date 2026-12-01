"""The official email uaart.llc@outlook.com on the site (SITE-EMAIL-002, owner 2026-12-01), on top of MENU-SECTIONS-001."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'SITE-EMAIL2-PREFLIGHT-20261201'
INSTALL_TASK = 'SITE-EMAIL2-INSTALL-20261201'
PACKAGE = 'cloud/site_email_002'
# Checked before and after the install: pages that exist before it.
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/katalog.html',
                 'https://www.uaart.com.ua/video/korea.html', 'https://www.uaart.com.ua/video/info.html')

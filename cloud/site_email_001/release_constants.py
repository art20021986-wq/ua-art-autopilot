"""The work email in the site contacts (SITE-EMAIL-001, owner «Да» 2026-11-30 15d3f62d), on top of SITE-MENU-001."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'SITE-EMAIL-PREFLIGHT-20261130'
INSTALL_TASK = 'SITE-EMAIL-INSTALL-20261130'
PACKAGE = 'cloud/site_email_001'
# Checked before and after the install: pages that exist before it.
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/katalog.html',
                 'https://www.uaart.com.ua/video/korea.html', 'https://www.uaart.com.ua/video/info.html')

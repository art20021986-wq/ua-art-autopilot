"""Logistics cabinet Georgia → Ukraine (GE-UA-CRM-001, owner «Да» 2026-12-14 on Картинки 29–50)."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'GE-UA-CRM-PREFLIGHT-20261214-R3'
INSTALL_TASK = 'GE-UA-CRM-INSTALL-20261214-R3'
PACKAGE = 'cloud/ge_ua_crm_001'
# Checked before and after the install: pages that must stay healthy (unchanged by this release).
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/kabinet.html',
                 'https://www.uaart.com.ua/video/korea.html', 'https://www.uaart.com.ua/video/japan.html')

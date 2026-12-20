"""VIN autofill on the delivery order form (GE-UA-CRM-004, owner «Утверждаю тут!» 2026-12-20, Картинка 60)."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'GE-UA-CRM4-PREFLIGHT-20261220'
INSTALL_TASK = 'GE-UA-CRM4-INSTALL-20261220'
PACKAGE = 'cloud/ge_ua_crm_004'
# Checked before and after the install: pages that must stay healthy (unchanged by this release).
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/kabinet.html',
                 'https://www.uaart.com.ua/video/korea.html', 'https://www.uaart.com.ua/video/japan.html')

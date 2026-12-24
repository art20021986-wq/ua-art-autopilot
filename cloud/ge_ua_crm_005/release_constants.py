"""Brand/model/year autocomplete on the delivery order form (GE-UA-CRM-005, Картинка 61)."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'GE-UA-CRM5-PREFLIGHT-20261223-R5'
INSTALL_TASK = 'GE-UA-CRM5-INSTALL-20261223-R5'
PACKAGE = 'cloud/ge_ua_crm_005'
# Checked before and after the install: pages that must stay healthy (unchanged by this release).
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/kabinet.html',
                 'https://www.uaart.com.ua/video/korea.html', 'https://www.uaart.com.ua/video/japan.html')

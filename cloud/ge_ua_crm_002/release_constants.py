"""«Мій кабінет» ⇄ кабинет логистики (GE-UA-CRM-002, owner 14.12: «делай уже, завершай», Картинки 53/54)."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'GE-UA-CRM2-PREFLIGHT-20261214-R2'
INSTALL_TASK = 'GE-UA-CRM2-INSTALL-20261214-R2'
PACKAGE = 'cloud/ge_ua_crm_002'
# Checked before and after the install: pages that must stay healthy (unchanged by this release).
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/korea.html',
                 'https://www.uaart.com.ua/video/japan.html', 'https://www.uaart.com.ua/video/katalog.html')

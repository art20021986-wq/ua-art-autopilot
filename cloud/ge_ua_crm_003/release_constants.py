"""Исправления входа в кабинет логистики (GE-UA-CRM-003, владелец 15.12: оформление как в кабинете — синий/золото,
«‹ Мой кабинет» со страницы владельца; «мой кабинет точно такой же, как у всех»)."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'GE-UA-CRM3-PREFLIGHT-20261215-R2'
INSTALL_TASK = 'GE-UA-CRM3-INSTALL-20261215-R2'
PACKAGE = 'cloud/ge_ua_crm_003'
# Checked before and after the install: pages that must stay healthy (unchanged by this release).
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/korea.html',
                 'https://www.uaart.com.ua/video/japan.html', 'https://www.uaart.com.ua/video/katalog.html')

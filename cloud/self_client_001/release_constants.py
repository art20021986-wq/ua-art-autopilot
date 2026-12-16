"""SELF-CLIENT-001 (владелец 15.12, Картинка 57 «да»): «мой кабинет точно такой же, как у всех» — свой клиентский логин
в «👥 Люди → Клиенти», «Открыть» → обычный клиентский кабинет."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'SELF-CLIENT-PREFLIGHT-20261216'
INSTALL_TASK = 'SELF-CLIENT-INSTALL-20261216'
PACKAGE = 'cloud/self_client_001'
# Checked before and after the install: pages that must stay healthy (unchanged by this release).
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/korea.html',
                 'https://www.uaart.com.ua/video/japan.html', 'https://www.uaart.com.ua/video/katalog.html')

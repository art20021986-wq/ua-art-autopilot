"""IAAI-CARDS (owner: «Добавь IAAI США и IAAI Канада», Картинка 23, live «Да»): add one informational auction card
to the «Аукціони, до яких ви отримуєте доступ» section — «IAAI США» on video/usa.html and «IAAI Канада» on
video/canada.html. Text only (like Copart/Manheim), no links; one kr-card per page, nothing else changes."""
PREVIEW_TASK = 'IAAI-CARDS-PREVIEW-20261222'
INSTALL_TASK = 'IAAI-CARDS-INSTALL-20261222'  # the controller reads the task name here: a retry suffix goes here
PACKAGE = 'cloud/iaai_cards_001'
# All edited pages (and index) already open BEFORE the install.
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/usa.html',
                 'https://www.uaart.com.ua/video/canada.html')

"""CANADA-SWITCHER (owner: «Добавь Канаду в переключатель Корея/Японія/США»): add the «Канада» pill to the ua-cty
country switcher on video/korea.html and video/japan.html (usa.html and canada.html already carry it). One <a> added
per page, nothing else changes."""
PREVIEW_TASK = 'CANADA-SWITCHER-PREVIEW-20261219'
INSTALL_TASK = 'CANADA-SWITCHER-INSTALL-20261219'  # the controller reads the task name here: a retry suffix goes here
PACKAGE = 'cloud/canada_switcher_001'
# Both edited pages (and index) already open BEFORE the install.
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/korea.html',
                 'https://www.uaart.com.ua/video/japan.html')

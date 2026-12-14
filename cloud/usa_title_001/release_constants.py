"""Remove «Copart · IAAI» from the USA page (USA-TITLE, owner 2026-12-11 in this session's chat)."""
PREVIEW_TASK = 'USA-TITLE-PREFLIGHT-20261211'
INSTALL_TASK = 'USA-TITLE-INSTALL-20261211'  # the controller reads the task name here: a retry suffix goes here
PACKAGE = 'cloud/usa_title_001'
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/usa.html',
                 'https://www.uaart.com.ua/video/korea.html')

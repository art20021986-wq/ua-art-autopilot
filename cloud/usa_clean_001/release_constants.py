"""USA-CLEAN: two condition values of the USA lots cleaned in lots.json (owner 2026-12-21, coordinator chat)."""
PREVIEW_TASK = 'USA-CLEAN-PREFLIGHT-20261221'
INSTALL_TASK = 'USA-CLEAN-INSTALL-20261221'  # the controller reads the task name here: a retry suffix goes here
PACKAGE = 'cloud/usa_clean_001'
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/usa.html',
                 'https://www.uaart.com.ua/video/korea.html')

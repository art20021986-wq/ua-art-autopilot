"""Remove the previous US supplier and the US lots (USA-REMOVE, owner 2026-12-09 and 2026-12-11 in this session's chat)."""
PREVIEW_TASK = 'USA-REMOVE-PREFLIGHT-20261211-R2'
INSTALL_TASK = 'USA-REMOVE-INSTALL-20261211'  # the controller reads the task name here: a retry suffix goes here
PACKAGE = 'cloud/usa_remove_001'
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/usa.html',
                 'https://www.uaart.com.ua/video/korea.html')

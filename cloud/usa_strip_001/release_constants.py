"""Remove the US info block the owner called incorrect (USA-STRIP, owner 2026-12-01 event 5aa816e7)."""
PREVIEW_TASK = 'USA-STRIP-PREFLIGHT-20261201'
INSTALL_TASK = 'USA-STRIP-INSTALL-20261201'  # the controller reads the task name here: a retry suffix goes here
PACKAGE = 'cloud/usa_strip_001'
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/usa.html',
                 'https://www.uaart.com.ua/video/korea.html')

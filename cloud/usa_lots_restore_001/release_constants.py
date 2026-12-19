"""Put back only the USA IAAI lots collector and its hourly task (USA-RESTORE, removed by USA-REMOVE 2026-12-11)."""
PREVIEW_TASK = 'USA-RESTORE-PREFLIGHT-20261219'
INSTALL_TASK = 'USA-RESTORE-INSTALL-20261219'  # the controller reads the task name here: a retry suffix goes here
PACKAGE = 'cloud/usa_lots_restore_001'
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/usa.html',
                 'https://www.uaart.com.ua/video/korea.html')

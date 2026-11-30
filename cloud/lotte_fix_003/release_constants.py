"""LOTTE-SCORE-001: the Lotte condition grade written like the Korea lots («A/C» -> «AC»), owner «Да» 30.11 event 1a0c0ed5."""
PREVIEW_TASK = 'LOTTE-SCORE-PREFLIGHT-20261130'
INSTALL_TASK = 'LOTTE-SCORE-INSTALL-20261130'  # the controller reads the task name here: a retry suffix goes here
PACKAGE = 'cloud/lotte_fix_003'
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/korea.html')

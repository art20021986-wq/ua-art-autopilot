"""AUCTION-AUTO-FIX2: the Lotte cars named only by the English line (13 of 710 after AUCTION-AUTO-FIX, probe 30.11)."""
PREVIEW_TASK = 'AUCTION-AUTO-FIX2-PREFLIGHT-20261130'
INSTALL_TASK = 'AUCTION-AUTO-FIX2-INSTALL-20261130'  # the controller reads the task name here: a retry suffix goes here
PACKAGE = 'cloud/lotte_fix_002'
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/korea.html')

"""USA-MAX: as many USA IAAI lots on the site as IAAI's open pages give gently (owner 2026-12-19)."""
PREVIEW_TASK = 'USA-MAX-PREFLIGHT-20261219-R3'  # retry: the R1 install stopped on a network error
INSTALL_TASK = 'USA-MAX-INSTALL-20261219-R3'  # the controller reads the task name here: a retry suffix goes here
PACKAGE = 'cloud/usa_max_001'
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/usa.html',
                 'https://www.uaart.com.ua/video/korea.html')

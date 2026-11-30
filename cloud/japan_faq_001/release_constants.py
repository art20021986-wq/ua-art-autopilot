"""The Japan page's delivery time in a «Часті питання» block, as on the Korea page (JAPAN-FAQ-TERMS, owner 30.11)."""
PREVIEW_TASK = 'JAPAN-FAQ-PREFLIGHT-20261130'
INSTALL_TASK = 'JAPAN-FAQ-INSTALL-20261130'  # the controller reads the task name here: a retry suffix goes here
PACKAGE = 'cloud/japan_faq_001'
# Checked before and after the install: only pages that exist before it.
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/korea.html',
                 'https://www.uaart.com.ua/video/japan.html')

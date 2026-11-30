"""JAPAN-FAQ-SUMMARY: the Japan delivery time block (JAPAN-FAQ-TERMS) and the home Korea count with Lotte
(SUMMARY-LOTTE-001) in one install (coordinator 30.11 07:32Z)."""
PREVIEW_TASK = 'JAPAN-FAQ-SUMMARY-PREFLIGHT-20261130'
INSTALL_TASK = 'JAPAN-FAQ-SUMMARY-INSTALL-20261130'  # the controller reads the task name here: a retry suffix goes here
PACKAGE = 'cloud/japan_faq_summary_001'
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/korea.html',
                 'https://www.uaart.com.ua/video/japan.html')

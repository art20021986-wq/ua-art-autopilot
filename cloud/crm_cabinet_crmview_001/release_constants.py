"""Срез C1 кабинета управления: вход «Управление CRM / логистики» (video/logistika_work.html)."""
PREVIEW_TASK = 'CRM-CRMVIEW-PREFLIGHT-001'
INSTALL_TASK = 'CRM-CRMVIEW-INSTALL-001'
PACKAGE = 'cloud/crm_cabinet_crmview_001'
# Страницы, которые должны остаться здоровыми (этот релиз их не меняет).
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/kabinet.html',
                 'https://www.uaart.com.ua/video/korea.html', 'https://www.uaart.com.ua/video/japan.html')

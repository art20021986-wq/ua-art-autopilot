"""Срез CRM-KBSTAFF-001: вход управляющего в CRM из личного кабинета (video/kabinet.html)."""
PREVIEW_TASK = 'CRM-KBSTAFF-PREFLIGHT-20261225B'
INSTALL_TASK = 'CRM-KBSTAFF-INSTALL-20261225B'
PACKAGE = 'cloud/crm_kabinet_staff_entry_001'
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/kabinet.html',
                 'https://www.uaart.com.ua/video/logistika.html', 'https://www.uaart.com.ua/video/logistika_work.html')

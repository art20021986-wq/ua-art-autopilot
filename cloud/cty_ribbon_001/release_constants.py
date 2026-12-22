"""CTY-RIBBON (owner: «лента-переключатель, щоб гортався вліво-вправо», Картинка 21 approved): make the ua-cty
country switcher a horizontally scrollable ribbon on video/korea.html, video/japan.html, video/usa.html and
video/canada.html. CSS only, layout only — pills stop shrinking and the nav scrolls left-right; nothing else changes."""
PREVIEW_TASK = 'CTY-RIBBON-PREVIEW-20261222-R2'
INSTALL_TASK = 'CTY-RIBBON-INSTALL-20261222-R2'  # the controller reads the task name here: a retry suffix goes here
PACKAGE = 'cloud/cty_ribbon_001'
# All edited pages (and index) already open BEFORE the install.
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/korea.html',
                 'https://www.uaart.com.ua/video/usa.html')

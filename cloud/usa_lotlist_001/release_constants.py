"""USA-LOTLIST (owner: «Лоти по стандарту, по нашому»): add the standard Korea/Japan lot list (kl-* cards + lot card
with photo gallery, specs and manager contact) to video/usa.html, fed by /video/usa/lots.json. One page changes."""
PREVIEW_TASK = 'USA-LOTLIST-PREVIEW-20261223-R7'
INSTALL_TASK = 'USA-LOTLIST-INSTALL-20261223-R7'  # the controller reads the task name here: a retry suffix goes here
PACKAGE = 'cloud/usa_lotlist_001'
# usa.html and the health anchors already open BEFORE the install.
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/usa.html',
                 'https://www.uaart.com.ua/video/korea.html')

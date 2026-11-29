"""The auction pages without the yellow strip and the hero, with a country switcher (AUCTION-HERO-001)."""
PREVIEW_TASK = 'AUCTION-HERO-PREFLIGHT-20261129'
INSTALL_TASK = 'AUCTION-HERO-INSTALL-20261129'  # the controller reads the task name here: a retry suffix goes here
PACKAGE = 'cloud/auction_hero_001'
# Checked before and after the install: only pages that exist before it.
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/korea.html',
                 'https://www.uaart.com.ua/video/japan.html', 'https://www.uaart.com.ua/video/usa.html')
OWNER_YES = ''  # the owner's «да» on the mockup (event id), set before the install request is written

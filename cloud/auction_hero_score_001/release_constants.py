"""AUCTION-HERO-SCORE: the auction pages with a country switcher (AUCTION-HERO-001) and the Lotte grade «AC»
(LOTTE-SCORE-001) in one install (owner asked to combine)."""
PREVIEW_TASK = 'AUCTION-HERO-SCORE-PREFLIGHT-20261130'
INSTALL_TASK = 'AUCTION-HERO-SCORE-INSTALL-20261130'  # the controller reads the task name here: a retry suffix goes here
PACKAGE = 'cloud/auction_hero_score_001'
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/korea.html',
                 'https://www.uaart.com.ua/video/japan.html', 'https://www.uaart.com.ua/video/usa.html')

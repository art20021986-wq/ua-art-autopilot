"""CARD-SWIPE (owner «да» on Картинка 63, 2026-12-23): the auction lot card on a phone shows one big photo swiped by a
finger with the thumbnail rail under it, then the description — video/order/photo-strip.js no longer makes a lot card a
column of every photo, video/order/lot-card.css hides the card's arrows on a phone. One exact edit per file."""
PREVIEW_TASK = 'CARD-SWIPE-PREVIEW-20261223'
INSTALL_TASK = 'CARD-SWIPE-INSTALL-20261223'  # the controller reads the task name here: a retry suffix goes here
PACKAGE = 'cloud/card_swipe_001'
# The pages that use both files (and index) already open BEFORE the install.
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/korea.html',
                 'https://www.uaart.com.ua/video/japan.html', 'https://www.uaart.com.ua/video/usa.html')

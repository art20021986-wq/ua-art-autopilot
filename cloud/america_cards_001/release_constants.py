"""AMERICA-CARDS ① (owner approved by image «США · Картинка 4» / «Канада · Картинка 5»): add the auction cards to
video/usa.html (Copart США, Manheim) and create video/canada.html (Copart Canada). Cards only — no live lots, no terms.
The korea/japan switcher pill is a separate step (ticker.py)."""
PREVIEW_TASK = 'AMC-CARDS-PREVIEW-20261217-R2'  # R1 failed intake (undeclared fixture .py); snapshot moved to .txt
INSTALL_TASK = 'AMC-CARDS-INSTALL-20261217'  # the controller reads the task name here: a retry suffix goes here
PACKAGE = 'cloud/america_cards_001'
# Pages that already open BEFORE the install (the new canada.html is checked only in the post-install public verify).
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/usa.html',
                 'https://www.uaart.com.ua/video/korea.html')

"""AMERICA-CARDS ① (owner approved by image «США · Картинка 4» / «Канада · Картинка 5»): add the auction cards to
video/usa.html (Copart США, Manheim) and create video/canada.html (Copart Canada). Cards only — no live lots, no terms.
The korea/japan switcher pill is a separate step (ticker.py)."""
PREVIEW_TASK = 'AMC-CARDS-PREVIEW-20261217-R5'  # fresh probe after HALT lift (R2 install failed on transient PA 500)
INSTALL_TASK = 'AMC-CARDS-INSTALL-20261217-R3'  # retry after transient PA API failure
PACKAGE = 'cloud/america_cards_001'
# Pages that already open BEFORE the install (the new canada.html is checked only in the post-install public verify).
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/usa.html',
                 'https://www.uaart.com.ua/video/korea.html')

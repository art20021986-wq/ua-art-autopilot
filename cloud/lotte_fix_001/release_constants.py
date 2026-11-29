"""AUCTION-AUTO-FIX: the Lotte list reading corrected after the first live run (makers, Korean words, model after year)."""
PREVIEW_TASK = 'AUCTION-AUTO-FIX-PREFLIGHT-20261129-R4'  # R1 file changed while running; R2, R3 PASS but the install missed its 30-min window (queue; R2 launch was a merge commit)
INSTALL_TASK = 'AUCTION-AUTO-FIX-INSTALL-20261129'
PACKAGE = 'cloud/lotte_fix_001'
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/korea.html')

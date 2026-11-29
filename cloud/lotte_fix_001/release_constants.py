"""AUCTION-AUTO-FIX: the Lotte list reading corrected after the first live run (makers, Korean words, model after year)."""
PREVIEW_TASK = 'AUCTION-AUTO-FIX-PREFLIGHT-20261129-R3'  # R1 file changed while running; R2 PASS but the install waited in the queue and its storage probe went stale
INSTALL_TASK = 'AUCTION-AUTO-FIX-INSTALL-20261129'
PACKAGE = 'cloud/lotte_fix_001'
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/korea.html')

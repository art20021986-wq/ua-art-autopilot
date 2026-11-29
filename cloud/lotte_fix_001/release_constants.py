"""AUCTION-AUTO-FIX: the Lotte list reading corrected after the first live run (makers, Korean words, model after year)."""
PREVIEW_TASK = 'AUCTION-AUTO-FIX-PREFLIGHT-20261129-R2'  # R1: make_release.py changed while it ran (DEPENDENCY_SHA_MISMATCH at persist)
INSTALL_TASK = 'AUCTION-AUTO-FIX-INSTALL-20261129'
PACKAGE = 'cloud/lotte_fix_001'
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/korea.html')

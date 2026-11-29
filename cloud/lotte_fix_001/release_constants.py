"""AUCTION-AUTO-FIX: the Lotte list reading corrected after the first live run (makers, Korean words, model after year)."""
PREVIEW_TASK = 'AUCTION-AUTO-FIX-PREFLIGHT-20261129-R5'  # R1 file changed mid-run; R2-R4 PASS but no install ran (queue window; merge-commit launch; -R3 halted on TASK_IDENTITY)
INSTALL_TASK = 'AUCTION-AUTO-FIX-INSTALL-20261129-R4'  # the controller reads the task name here: a retry suffix goes in this constant, not as a make_release argument
PACKAGE = 'cloud/lotte_fix_001'
HEALTH_CHECKS = ('https://www.uaart.com.ua/video/index.html', 'https://www.uaart.com.ua/video/korea.html')

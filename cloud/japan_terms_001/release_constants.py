"""JAPAN-TERMS-001: delivery days by the car's country on the card pages and the catalog (owner 2026-11-30)."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'JAPAN-TERMS-PREFLIGHT-20261130-R3'  # R1 46463040053 smoke modules; R2 46465367105 du raced a temp file (not ours)
INSTALL_TASK = 'JAPAN-TERMS-INSTALL-20261130'
PACKAGE = 'cloud/japan_terms_001'
NEW_MODULES = ('ua_country_terms.py',)

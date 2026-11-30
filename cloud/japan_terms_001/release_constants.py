"""JAPAN-TERMS-001: delivery days by the car's country on the card pages and the catalog (owner 2026-11-30)."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'JAPAN-TERMS-PREFLIGHT-20261130-R2'  # R1 run 46463040053: smoke loaded modules unregistered (dataclasses)
INSTALL_TASK = 'JAPAN-TERMS-INSTALL-20261130'
PACKAGE = 'cloud/japan_terms_001'
NEW_MODULES = ('ua_country_terms.py',)

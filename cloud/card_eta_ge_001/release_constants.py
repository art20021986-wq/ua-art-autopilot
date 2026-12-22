"""Card ETA fix: UA-0009/0010/0012 in Georgia, past arrival date and stale sentences (owner 2026-12-09)."""
# R1: the UA-0012 CRM text differs in spaces/dashes from the page — matching made tolerant, excerpt reported.
# R2: the CRM says «следует морем» (the site prints «паромом») — that form added.
# 22.12: the 09.12 previews are stale; fresh preview and install names.
PREVIEW_TASK = 'CARD-ETA-GE-PREFLIGHT-20261222'
INSTALL_TASK = 'CARD-ETA-GE-INSTALL-20261222'
PACKAGE = 'cloud/card_eta_ge_001'

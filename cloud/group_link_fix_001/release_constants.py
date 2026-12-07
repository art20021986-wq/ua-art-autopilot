"""GROUP-LINK-FIX-001: the client group link command is handled before the storefront start (07.12)."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'GROUPLINK-PREFLIGHT-20261207-R2'
INSTALL_TASK = 'GROUPLINK-INSTALL-20261207'
PACKAGE = 'cloud/group_link_fix_001'

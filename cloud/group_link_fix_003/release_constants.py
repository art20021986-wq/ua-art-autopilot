"""GROUP-LINK-FIX-003: start_link no longer silently falls through to the storefront on a group /start (08.12)."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'GROUPLINK3-PREFLIGHT-20261208-R3'
INSTALL_TASK = 'GROUPLINK3-INSTALL-20261208-R3'
PACKAGE = 'cloud/group_link_fix_003'

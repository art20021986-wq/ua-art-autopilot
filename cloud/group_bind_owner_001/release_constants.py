"""OWNER-GROUP-BIND (owner's own test contact) — one place for the task ids and package path.

make_release.py writes the requests; the controller accepts only these ids. This is a DATA-only bind of ONE
existing Telegram group to ONE CRM contact (the owner's own test record «Боровинський», +380992222002) in the live
alerts.db, done the production way: backup → bot pause + writer-exclusion → bind → verify → bot resume, with a full
rollback (restore the alerts.db copy + unlink the group). No site/page or crm.db (vehicle) change.
"""
PREVIEW_TASK = 'GRPBINDOWNER-PREFLIGHT-20261220-R2'
INSTALL_TASK = 'GRPBINDOWNER-INSTALL-20261220'
PACKAGE = 'cloud/group_bind_owner_001'

# The ONE contact to bind: sha256 of the normalised phone (ua_auction_clients.phone == '+380992222002').
# Resolve must find EXACTLY ONE contact with this hash, else the whole operation STOPs / ROLLS BACK with 'SCOPE'
# and writes nothing. The raw phone is never stored in the repo — only its hash.
PHONE_SHA256 = '48a6f208b3ce63e1286aca930087e9f906685edb4d9d19117d148dd073343c43'

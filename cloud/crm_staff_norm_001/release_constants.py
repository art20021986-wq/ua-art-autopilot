"""CRM-STAFF-NORM (crm_staff_norm_001) — task ids and package path in one place.

CRM-LOGISTAFF made the logistics gate honour ua_site_roles.is_admin(client['phone']), but is_admin is an EXACT string
match and the owner's client phone format can differ from the admins() keys — so the owner still saw the client view.
This slice makes the admin check in ua_logistics_web.handle()/file() FORMAT-ROBUST: it ALSO matches admins() by the
last 9 digits, on top of the exact is_admin (can only ADD a match). ONE surgical code patch (the two LOGISTAFF admin
checks); NO data op, NO alerts.db, NO crm.db, NO public page. The NOTIF-SPLIT `_chat` patch and the `(real or client)`
actor widening are preserved byte-for-byte. Reversible (restore the module byte-copy). Production way: backup -> bot
pause + writer-exclusion -> apply -> verify -> webapp reload -> bot resume, with full rollback.

The preview additionally READS (never writes) the live admin registry AND resolves the owner's client record to report
is_admin EXACT vs last-9-digits — so the diagnosis is confirmed before any install.
"""
PREVIEW_TASK = 'CRM-STAFFNORM-PREFLIGHT-20261225'
INSTALL_TASK = 'CRM-STAFFNORM-INSTALL-20261225'
PACKAGE = 'cloud/crm_staff_norm_001'

# The ONE code target replaced in place on the server (surgical patch, verified against its before-sha).
TARGET_MODULE = 'ua_logistics_web.py'
# The owner's company phone (already public: wa.me/380992222002) — used only to resolve his client record and report
# whether the admin check recognises it (exact vs last-9). No client PII is stored here.
OWNER_PHONE = '+380992222002'

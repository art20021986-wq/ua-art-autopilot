"""CRM-LOGISTAFF (crm_logistics_staff_001) — task ids and package path in one place.

Makes the logistics STAFF gate recognise site admins (the owner-managed ua_site_roles registry / site_admins.json),
so the owner and managers who sign in with their ORDINARY account land in the management cabinet — instead of the
gate recognising only a separate ua_site_managers login. ONE surgical code patch to ua_logistics_web.py (two staff
lines + two actor args); NO data op, NO alerts.db, NO crm.db, NO public page, NO Telegram. The NOTIF-SPLIT `_chat`
patch is preserved byte-for-byte. Reversible (restore the module byte-copy). Done the production way: backup (the one
module) -> bot pause + writer-exclusion -> apply -> verify -> webapp reload -> bot resume, with a full rollback.

WHO gets the cabinet is NOT decided here: it is exactly whoever the owner already put in site_admins.json via the CRM
bot (one phone = one line). This package only changes the ENTRY POINT (ordinary login now honours that list too).
"""
PREVIEW_TASK = 'CRM-LOGISTAFF-PREFLIGHT-20261225'
INSTALL_TASK = 'CRM-LOGISTAFF-INSTALL-20261224'
PACKAGE = 'cloud/crm_logistics_staff_001'

# The ONE code target replaced in place on the server (surgical patch, verified against its before-sha).
TARGET_MODULE = 'ua_logistics_web.py'
# The owner's company phone (already public: wa.me/380992222002) — used only to report whether the owner is in the
# admin registry. No client PII is stored here.
OWNER_PHONE = '+380992222002'

"""NOTIF-SPLIT (notif_split_001) — task ids and package path in one place.

Splits the OWNER's (contact 2, «Боровинський», +380992222002) notifications into TWO Telegram groups:
  * LOGISTICS events (order created / payments / stages / accepted / container / ready) -> NEW group
    «Личный кабинет логистика»  (contacts.logistics_group)
  * AUTO-SEARCH (lot alerts, ua_lot_alerts_bot) -> UNCHANGED, stays in the existing group (contacts.chat_id)
Every OTHER client (logistics_group IS NULL) is unchanged — logistics keeps falling back to chat_id.

Shape: ONE surgical code patch (ua_logistics_web._chat) + a DATA op on alerts.db
(idempotent ALTER add column `logistics_group`, then set it for contact 2 only). ua_lot_alerts.py and
ua_lot_alerts_bot.py are NOT edited. Reversible (logistics_group -> NULL restores the single-group behaviour).
Done the production way: backup (alerts.db + the one module) -> bot pause + writer-exclusion -> apply -> verify
-> webapp reload -> bot resume, with a full rollback.
"""
PREVIEW_TASK = 'NOTIFSPLIT-PREFLIGHT-20261224-3'
INSTALL_TASK = 'NOTIFSPLIT-INSTALL-20261224'
# One-off STANDARD task (no backup/pause/write): send ONE test "order created" logistics notification through the
# LIVE patched module, to PROVE the owner's logistics notifications now land in the NEW group. Writes nothing.
TESTNOTIFY_TASK = 'NOTIFSPLIT-TESTNOTIFY-20261224-2'
PACKAGE = 'cloud/notif_split_001'

# The ONE contact: sha256 of the normalised phone (same hash group_bind_owner_001 used for the owner's record).
# Resolve must find EXACTLY ONE contact with this hash, else STOP / ROLL BACK with 'SCOPE' and write nothing.
# The raw phone is never stored in the repo — only its hash.
PHONE_SHA256 = '48a6f208b3ce63e1286aca930087e9f906685edb4d9d19117d148dd073343c43'

# The ONE code target replaced in place on the server (surgical one-return patch, verified against its before-sha).
TARGET_MODULE = 'ua_logistics_web.py'

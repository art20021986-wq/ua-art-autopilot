"""CRM-MONEY (crm_money_001) — task ids and package path in one place.

Adds the money screen to the logistics backend (owner 2026-12-27, Stage 3 «Деньги»: «Да»): two surgical anchor-based
patches — ua_logistics.py (new additive `pay_declared` table created lazily on connect with CREATE TABLE IF NOT EXISTS,
plus declared/_declared_list/set_price/declare_payment/delete_declared/confirm_declared and item['declared']+item['declared_list'] in the order views) and
ua_logistics_web.py (STAFF_POST+'price','declare','declare_delete', price/declare/declare_delete branches, and the owner-only 'pay' branch
repurposed from confirm_payment to confirm_declared — the OWNERPAY owner gate on action=='pay' is unchanged). CONFIRMED
money is immutable: the `payments` table keeps its schema and stays append-only (confirm only adds one row). Reversible
(restore both module byte-copies); logistics.db is snapshotted (never auto-overwritten — the new table is additive and
old code ignores it). Governed cycle: backup (both modules + DB snapshot) -> bot pause + writer-exclusion -> apply ->
verify (incl. money invariant) -> reload -> bot resume.
"""
PREVIEW_TASK = 'CRM-MONEY-PREFLIGHT-20261228-R8'
INSTALL_TASK = 'CRM-MONEY-INSTALL-20261228-R3'
PACKAGE = 'cloud/crm_money_001'

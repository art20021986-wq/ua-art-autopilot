"""HANDLERDIAG-001: temporary read-only in-process diagnostic in ua_lot_alerts_bot.py (09.12).

Adds ONLY diagnostics (no behaviour change): a startup job dumps the live app.handlers, and a TypeHandler at a fixed
ultra-low group traces, on a group /start, which handlers' check_update match the REAL update and in what order —
writing to /home/Carix/ua_handler_diag.json. It never stops/consumes updates. Used to find why start_link (group -4
in every build) does not win the live group /start; removed by a follow-up once the cause is fixed.
"""
PREVIEW_TASK = 'HANDLERDIAG-PREFLIGHT-20261209-R2'
INSTALL_TASK = 'HANDLERDIAG-INSTALL-20261209-R2'
PACKAGE = 'cloud/group_handler_diag_001'

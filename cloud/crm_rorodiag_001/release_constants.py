"""CRM-RORODIAG — READ-ONLY diagnostic. PREVIEW ONLY (never installed). A server-side probe in deployment_remote.smoke
reproduces the «Сообщить» (order_stage_notify) path against the LIVE modules with all writes + Telegram monkeypatched to
no-ops, and returns the exact per-order/per-stage exception so the real cause of «Не получилось» can be read off."""
PREVIEW_TASK = 'CRM-RORODIAG-SRCDUMP-20270102-R5'
INSTALL_TASK = 'CRM-RORODIAG-SRCDUMP-INSTALL-20270102-R4'  # defined for symmetry only — this package is NEVER installed
PACKAGE = 'cloud/crm_rorodiag_001'

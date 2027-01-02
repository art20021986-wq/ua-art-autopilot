"""Client bot lead desk: retry a passing order storage outage, then a plain message (LEAD-DESK-ERR-001, owner «Да» 2027-01-02)."""
# One place for the task names: make_release.py writes the requests, the controller accepts only these.
PREVIEW_TASK = 'LEAD-DESK-RETRY-PREFLIGHT-20270102-R3'  # R1: intake refused exec() in tests (now importlib); R2: PA API HTTP_500 on task start
INSTALL_TASK = 'LEAD-DESK-RETRY-INSTALL-20270102'
PACKAGE = 'cloud/lead_desk_retry_001'

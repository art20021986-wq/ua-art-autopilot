"""Build the client bot lead desk candidate (LEAD-DESK-ERR-001, owner «Да» 2027-01-02): a passing outage of the order
storage is retried and then shown as a plain message instead of a traceback.

Bound by exact context, not by a whole-file hash: every original fragment must occur exactly once and an applied
fragment is refused (edits.apply). The preview records the file's before/after hash and the install applies only
that previewed plan.
"""
import edit_lead_desk
import edits

EDITORS = (edit_lead_desk,)
SOURCE_FILES = tuple(module.NAME for module in EDITORS)
DEPENDENCY_SHA256 = {}


def build(source, dependencies):
    return {module.NAME: edits.apply(source[module.NAME], module.EDITS) for module in EDITORS}

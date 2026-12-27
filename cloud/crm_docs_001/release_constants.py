"""CRM-DOCS (crm_docs_001) — task ids and package path in one place.

Adds the documents screen to the logistics backend (owner 2026-12-27: «Делай экран документов»): two surgical
anchor-based patches — ua_logistics.py (new additive `documents` table created lazily on connect with CREATE TABLE
IF NOT EXISTS, plus add_document/document/delete_document/may_see_document/_doc_list and item['docs'] in the order
views) and ua_logistics_web.py (LIMITS gains a document cap, STAFF_POST+'doc_delete', a doc_delete branch,
save_document, POST upload_doc, GET doc/<id> -> doc_file attachment). Fully ADDITIVE: orders/payments/media/money and
the route editor are untouched. Reversible (restore both module byte-copies); logistics.db is snapshotted (never
auto-overwritten — the new table is additive and old code ignores it). Governed cycle: backup (both modules + DB
snapshot) -> bot pause + writer-exclusion -> apply -> verify (incl. money invariant) -> reload -> bot resume.
"""
PREVIEW_TASK = 'CRM-DOCS-PREFLIGHT-20261227-R2'
INSTALL_TASK = 'CRM-DOCS-INSTALL-20261227'
PACKAGE = 'cloud/crm_docs_001'

"""Build the CRM-ROUTETYPE-001 candidate from the installed owner/manager CRM page.

Owner request 2026-12-29 («Тип маршрута измени. Вместо контейнеровоз — контейнер»): in the route editor (routeui-v1)
of video/logistika_work.html the «Тип маршрута» choice offers «Контейнеровоз» and «Ro-Ro». Rename the first option to
«Контейнер». On the live page that word is both the button label AND the value stored on the order (the pill is
[value, label] with both set to «Контейнеровоз»), and it is shown nowhere else. So two surgical, anchor-based edits:

  1. the pill becomes [["Контейнер","Контейнер"],["Ro-Ro","Ro-Ro"]] — new orders read and store «Контейнер»;
  2. the route-editor seed (rsel) maps a legacy stored «Контейнеровоз» to «Контейнер», so an order saved before this
     change shows «Контейнер», highlights the «Контейнер» pill, and re-saves as «Контейнер» — the old word is never
     shown and is corrected on the next save (no DB migration, no CRM write, no money/data touched).

Marker /*routetype-v1*/ (on the pill line) makes the change detectable and keeps the install idempotent. Only the
single static page video/logistika_work.html is rebuilt; the money screen (moneyui-v1), the documents screen
(docsui-v1), the rest of the route editor, the CRM shell and every other screen stay byte-for-byte except these edits.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {
    TARGET: '45d52784cf51c6a028d8cf2c882e1c7072613e31ab5c7fc8b5875fa176bd6180',
}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)
MARK = 'routetype-v1'

# 1) Rename the route-type pill «Контейнеровоз» → «Контейнер» (value and label), marker /*routetype-v1*/ on the line.
_ANCHOR_PILL = 'rpills(o.id,"route_type",[["Контейнеровоз","Контейнеровоз"],["Ro-Ro","Ro-Ro"]])'
_PILL = 'rpills(o.id,"route_type",[["Контейнер","Контейнер"],["Ro-Ro","Ro-Ro"]])/*routetype-v1*/'

# 2) Seed (rsel): a legacy order stored as «Контейнеровоз» is treated as «Контейнер» (shown, highlighted, re-saved).
_ANCHOR_SEED = 'route_type:o.route_type||""'
_SEED = 'route_type:(o.route_type==="Контейнеровоз"?"Контейнер":o.route_type||"")'

EDITS = (
    (_ANCHOR_PILL, _PILL),
    (_ANCHOR_SEED, _SEED),
)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    """The owner/manager CRM page with the route-type option renamed «Контейнеровоз» → «Контейнер» (legacy-safe)."""
    if MARK in live:
        raise ValueError('ALREADY_PATCHED')
    out = live
    for old, new in EDITS:
        n = out.count(old)
        if n != 1:
            raise ValueError('ANCHOR_NOT_UNIQUE:%d:%s' % (n, old[:28]))
        out = out.replace(old, new, 1)
    checks = {
        'mark': out.count('/*routetype-v1*/') == 1,
        'pill_renamed': out.count('[["Контейнер","Контейнер"],["Ro-Ro","Ro-Ro"]]') == 1,
        'seed_normalizes_legacy': out.count('o.route_type==="Контейнеровоз"?"Контейнер"') == 1,
        # «Контейнеровоз» must survive ONLY inside the legacy-normalizer expression, nowhere a user can see it.
        'old_word_only_in_normalizer': out.count('Контейнеровоз') == 1,
        'route_save_contract_kept': out.count('route_type:rsv.route_type') == 1,
        # everything this rename must leave intact:
        'route_editor_kept': out.count('routeui-v1') == 1 and out.count('function routeEditor(o)') == 1,
        'money_screen_kept': out.count('moneyui-v1') == 1 and out.count('function payCard(o)') == 1,
        'docsui_kept': out.count('docsui-v1') == 1 and out.count('function docList(o)') == 1,
        'sitebtn_kept': out.count('sitebtn-v1') == 1,
        'crmfull_kept': out.count('crmfull-v1') == 1,
        'clients_live_kept': out.count('clients-live-v1') == 1,
    }
    if not all(checks.values()):
        raise ValueError('PATCH_FAILED:' + ','.join(k for k, v in checks.items() if not v))
    return out


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise ValueError('INPUT_HASH:' + name)
    candidate = {name: (HERE / name).read_bytes() for name in REPLACED + NEW}
    candidate[TARGET] = page(source[TARGET].decode('utf-8')).encode('utf-8')
    return candidate

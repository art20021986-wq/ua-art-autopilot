"""Build the auction-card package (owner «да» 2026-11-29 in the session 40 chat, all five points):

JAPAN-HOUSE-HIDE-001: the Japan lot card has no «Аукціон» row; the coming-day tiles show only «старт 03:00 Київ».
AUCTION-NAMES-001: makes in their usual spelling (BMW, Mercedes-Benz…) and the gearbox in words (uk/ru/ka), Korea and
Japan — korea_auction/names.py (new, one module) used by the Korea list (public.py), the titles (collect.display_name,
also the Japan titles) and the Japan list (views.py); the card's gearbox row shows 'gear_tr' in the site language.
LOT-CARD-LANDSCAPE-001: video/order/lot-card.css (the lot card on any phone or tablet, the photo never cropped) and
video/order/photo-strip.js (new: every gallery as a vertical strip with the thumbnail rail in step), one line each page;
video/usa.html gets both lines (the same cards on Korea, Japan and USA).

Every change is an exact edit of the live file (each anchor once; the file without the edits is the file as it was);
no other module, page or CRM change. The catalogue cards (UA-xxxx) get photo-strip.js in a separate package.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
KOREA, JAPAN, USA = 'video/korea.html', 'video/japan.html', 'video/usa.html'
COLLECT, PUBLIC, VIEWS = 'korea_auction/collect.py', 'korea_auction/public.py', 'japan_auction/views.py'
STYLE, STRIP, NAMES = 'video/order/lot-card.css', 'video/order/photo-strip.js', 'korea_auction/names.py'
NEW = {NAMES: 'names.py', STRIP: 'photo-strip.js'}
REPLACED = {STYLE: 'lot-card.css'}  # the installed stylesheet, replaced as a whole (CARD-FULLSCREEN-001 → v2)

GEAR = ('row("gear",l.transmission)',
        '(l.gear_tr?rowh("gear",\'<span data-uk="\'+esc(l.gear_tr[0])+\'" data-ru="\'+esc(l.gear_tr[1])+\'" data-ka="\''
        '+esc(l.gear_tr[2])+\'">\'+esc(l.gear_tr[0])+"</span>"):row("gear",l.transmission))')
STYLE_LINK = ('lot-card.css?v=card-fullscreen-1', 'lot-card.css?v=card-fullscreen-2')
STRIP_LINE = ('</body>', '<script src="/video/order/photo-strip.js?v=photo-strip-1" defer></script></body>')
STYLE_HEAD = ('</head>', '<link rel="stylesheet" href="/video/order/lot-card.css?v=card-fullscreen-2"></head>')
HOUSE_ROW = ('+row("score",l.score)+row("house",l.house)+', '+row("score",l.score)+')
PLAN_TILE = (
    'return p.map(function(h){return \'<span class="kl-plan">\'+tri(function(i){var k=h.start?kyiv(h.start):"";'
    'return h.name+(k?" · "+ST[i]+" "+k+" "+ZN[i][1]:"");})+"</span>";}).join("");',
    '{var seen={};return p.filter(function(h){var k=h.start?kyiv(h.start):"";if(!k||seen[k])return false;'
    'seen[k]=1;return true;}).map(function(h){return \'<span class="kl-plan">\'+tri(function(i){'
    'return ST[i]+" "+kyiv(h.start)+" "+ZN[i][1];})+"</span>";}).join("")||t("soon");}')
EDITS = {
    KOREA: (GEAR, STYLE_LINK, STRIP_LINE),
    JAPAN: (GEAR, STYLE_LINK, STRIP_LINE, HOUSE_ROW, PLAN_TILE),
    USA: (STYLE_HEAD, STRIP_LINE),  # the USA page (session 45) had neither line; its data and gearbox stay as they are
    COLLECT: (
        ('from . import catalog, lots, nbu, schedule, selection, week_tile\n',
         'from . import catalog, lots, names, nbu, schedule, selection, week_tile\n'),
        ("    words = (maker + ' ' + MODEL_FIXES.get(model.strip().upper(), model)).split()\n"
         "    return ' '.join(w if any(c.isdigit() for c in w) else '-'.join(p.capitalize() for p in w.split('-'))\n"
         "                    for w in words)\n",
         "    # AUCTION-NAMES-001: the make in its usual spelling (names.make: BMW, Mercedes-Benz, KG Mobility…)\n"
         "    words = MODEL_FIXES.get(model.strip().upper(), model).split()\n"
         "    return ' '.join([names.make(maker)] + [w if any(c.isdigit() for c in w)\n"
         "                                           else '-'.join(p.capitalize() for p in w.split('-'))\n"
         "                                           for w in words]).strip()\n"),
    ),
    PUBLIC: (
        ('from . import color, drive, fuel, nbu\n', 'from . import color, drive, fuel, names, nbu\n'),
        ("'maker': lot['maker'].title(),", "'maker': names.make(lot['maker']),"),
        ("'transmission': lot['transmission'],",
         "'transmission': lot['transmission'], 'gear_tr': names.gear(lot['transmission']),"),
    ),
    VIEWS: (
        ('from korea_auction import color, drive, fuel, week_tile\n',
         'from korea_auction import color, drive, fuel, names, week_tile\n'),
        ("'maker': lot['maker'].title(),", "'maker': names.make(lot['maker']),"),
        ("'transmission': lot['transmission'],",
         "'transmission': lot['transmission'], 'gear_tr': names.gear(lot['transmission']),"),
    ),
}
DEPENDENCY_SHA256 = {}


def targets(root):
    """Existing files the candidate edits or replaces (the new files are added beside them)."""
    return tuple(EDITS) + tuple(REPLACED)


def apply(text, pairs, name):
    for old, new in pairs:
        if new in text and new not in old:  # (a removal's new text is part of its old text)
            raise ValueError('AUCTION_CARDS_ALREADY_APPLIED:' + name)
        if text.count(old) != 1:
            raise ValueError('AUCTION_CARDS_ANCHOR:' + name + ':' + old[:40])
        text = text.replace(old, new)
    return text


def undo(text, pairs):
    """The file with the edits taken out (the exact file before the install)."""
    for old, new in reversed(pairs):
        text = text.replace(new, old, 1)
    return text


def build(source, dependencies):
    """{name: new bytes}."""
    result = {name: (HERE/local).read_bytes() for name, local in {**NEW, **REPLACED}.items()}
    for name, pairs in EDITS.items():
        result[name] = apply(source[name].decode('utf-8'), pairs, name).encode('utf-8')
    return result


def is_page(name):
    return name.endswith('.html')

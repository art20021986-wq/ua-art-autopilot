"""Which IAAI lots the site shows (owner 2026-11-27): models popular in Ukraine, runs and drives, minimal damage.

Pure functions of a parsed lot (lot_page.parse): no network. One responsibility: the choice.
"""
import re

# Models most bought from the USA for Ukraine (make: model words as IAAI writes them, lower case)
POPULAR = {  # USA-MAX (owner 2026-12-19: «покажи максимальное количество»): the wider list of models bought for Ukraine
    'tesla': ('model 3', 'model y', 'model s', 'model x', 'cybertruck'),
    'toyota': ('camry', 'rav4', 'corolla', 'highlander', 'prius', 'venza', 'c-hr', 'sienna', '4runner', 'tacoma',
               'tundra', 'sequoia', 'avalon', 'bz4x', 'crown', 'land cruiser', 'grand highlander'),
    'volkswagen': ('tiguan', 'jetta', 'passat', 'atlas', 'golf', 'id.4', 'arteon', 'taos', 'gti'),
    'ford': ('escape', 'fusion', 'edge', 'explorer', 'mustang mach-e', 'mustang', 'f-150', 'bronco', 'expedition',
             'ranger', 'maverick'),
    'nissan': ('rogue', 'leaf', 'sentra', 'altima', 'murano', 'pathfinder', 'kicks', 'maxima', 'frontier', 'ariya',
               'armada', 'versa'),
    'hyundai': ('tucson', 'sonata', 'santa fe', 'elantra', 'ioniq', 'kona', 'palisade', 'venue', 'santa cruz'),
    'kia': ('sportage', 'k5', 'optima', 'sorento', 'niro', 'soul', 'telluride', 'seltos', 'forte', 'carnival', 'ev6',
            'ev9', 'stinger'),
    'chevrolet': ('malibu', 'bolt', 'equinox', 'volt', 'traverse', 'blazer', 'tahoe', 'silverado', 'camaro', 'trax',
                  'trailblazer', 'suburban', 'colorado'),
    'jeep': ('compass', 'cherokee', 'grand cherokee', 'renegade', 'wrangler', 'gladiator'),
    'audi': ('q5', 'q7', 'a4', 'a6', 'q3', 'e-tron', 'a5', 'a3', 'q8', 'a7', 'a8', 's4', 's5'),
    'bmw': ('x5', 'x3', '330', '530', 'i3', 'x1', 'x4', 'x6', 'x7', '540', '430', '230', 'm3', 'm4', 'm5', 'i4', 'ix',
            '740', '750'),
    'mercedes-benz': ('glc', 'gle', 'c 300', 'e 350', 'gla', 'glb', 'gls', 'cla', 'c 43', 'e 450', 'e 300', 's 500',
                      's 580', 'gl', 'ml', 'eqs', 'eqe'),
    'honda': ('cr-v', 'accord', 'civic', 'hr-v', 'pilot', 'odyssey', 'passport', 'ridgeline'),
    'mazda': ('cx-5', 'cx-30', 'mazda3', '3', 'cx-9', 'cx-50', 'mazda6', '6', 'cx-90', 'mx-5'),
    'subaru': ('forester', 'outback', 'crosstrek', 'impreza', 'ascent', 'legacy', 'wrx'),
    'lexus': ('rx', 'nx', 'es', 'is', 'gx', 'ux', 'lx', 'gs', 'rc'),
    'porsche': ('macan', 'cayenne', 'panamera', 'taycan', '911'),
    'volvo': ('xc60', 'xc90', 'xc40', 's60', 's90', 'v60'),
    'acura': ('rdx', 'mdx', 'tlx', 'ilx', 'integra'),
    'infiniti': ('qx50', 'qx60', 'q50', 'qx80', 'qx55'),
    'mitsubishi': ('outlander', 'eclipse cross', 'mirage'),
    'genesis': ('g70', 'g80', 'gv70', 'gv80'),
    'land rover': ('range rover', 'discovery', 'defender'),
    'mini': ('cooper', 'countryman'),
    'dodge': ('charger', 'challenger', 'durango', 'journey'),
    'gmc': ('terrain', 'acadia', 'yukon', 'sierra'),
    'cadillac': ('xt4', 'xt5', 'xt6', 'escalade', 'ct5'),
    'lincoln': ('nautilus', 'aviator', 'corsair', 'navigator'),
    'jaguar': ('f-pace', 'e-pace', 'xf'),
    'chrysler': ('pacifica', '300'),
    'ram': ('1500',),
}
# IAAI «Primary Damage» words. USA-MAX: also the usual body damage of cars bought for Ukraine (front, rear, side),
# mechanical, electrical, vandalism, theft — the car still runs and drives (keep) and nothing ruinous (NEVER)
MINIMAL_DAMAGE = ('minor dent', 'scratch', 'normal wear', 'hail', 'front', 'rear', 'side', 'mechanical', 'electrical',
                  'vandal', 'theft')
NEVER = re.compile(r'(?i)water|flood|fire|burn|biohazard|rollover|undercarriage|frame|all over|stripped|junk|parts only')
MIN_YEAR = 2013  # USA-MAX
SIZE = 1000  # USA-MAX R2 (owner 2026-12-21 via display session: show all, ~1000 at auction; was 500). Owner 2026-12-19 lifted his «as many as Japan» of 2026-11-27): as many as read gently
PER_MODEL = 10  # USA-MAX: was 3


def _key(value):
    return re.sub(r'[^a-z0-9]', '', (value or '').lower())


def popular(make, model):
    """The make's model word, spelled any way IAAI writes it («MODEL 3», «MODEL-3», «Model3»); a word of up to 2
    characters («3», «es») matches only exactly, a longer one also a longer name («RAV4 HYBRID», «X5 M»)."""
    words = POPULAR.get((make or '').strip().lower())
    name, raw = _key(model), (model or '').strip().lower()
    return bool(words) and any(name == _key(w) or (len(_key(w)) > 2 and name.startswith(_key(w)))
                               or raw.startswith(w + ' ') for w in words)


def candidate(lot):
    """USA-LOTS-FIX-002 (live 27.11: the listing does not show the start code): what the listing can tell —
    popular model, from MIN_YEAR, a minimal primary damage, nothing ruinous anywhere."""
    damage = ' '.join((lot.get('damage', ''), lot.get('secondary_damage', ''), lot.get('title_type', '')))
    return (popular(lot.get('make'), lot.get('model')) and lot.get('year', 0) >= MIN_YEAR
            and any(w in lot.get('damage', '').lower() for w in MINIMAL_DAMAGE) and not NEVER.search(damage))


def keep(lot):
    """A candidate that also runs and drives (the lot page's start code)."""
    return candidate(lot) and bool(lot.get('runs'))


def choose(lots, size=SIZE, rule=keep):
    """The lots `rule` keeps, at most `size`, at most PER_MODEL of one model (variety). USA-LOTS-FIX-006 (owner 28.11: the whole
    week, not only the nearest sale): one lot of each model in turn (soonest auction first within a model), so the
    choice does not lean on the lot numbers (the listing has no auction date)."""
    per_model = {}
    for lot in sorted((l for l in lots if rule(l)), key=lambda l: (l.get('auction_start') or '9', l['id'])):
        per_model.setdefault((lot['make'].lower(), lot['model'].lower()), []).append(lot)
    queues = [found[:PER_MODEL] for found in per_model.values()]
    out = []
    for turn in range(PER_MODEL):
        out += [found[turn] for found in queues if len(found) > turn]
    return out[:size]


def spread(lots, size=SIZE):
    """USA-LOTS-FIX-006: the shown lots spread over the auction days: one of each day in turn (soonest day first, soonest
    lot first), up to `size` — no day has more than one lot over another day that still has lots."""
    days = {}
    for lot in sorted(lots, key=lambda l: (l.get('auction_start') or '9', l['id'])):
        days.setdefault((lot.get('auction_start') or '')[:10], []).append(lot)
    queues = [days[day] for day in sorted(days)]
    out = []
    for turn in range(max(map(len, queues), default=0)):
        out += [found[turn] for found in queues if len(found) > turn]
    return out[:size]

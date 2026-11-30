"""The home page strip of our own cars (HOME-BLOCKS-002, owner 2026-11-29).

Owner: «where our car stands on the home page, make a strip of our cars — in stock, on the way, on the ferry —
their main photos turning by themselves like the auction strip above; and take the home page photo out of the CRM».

One job: the published catalogue (video/katalog.html, read from disk; the CRM is not read) -> video/home/own.html,
a slider of the catalogue cars ordered by stage (Kyiv, Georgia, ferry, bought), each with its main photo, stage,
turnkey price and link to its card; a card's photo loads only when it nears the screen (loading="lazy", owner
2026-11-30: «photos only when scrolled to»). The cards and their look are the auction strip's own (korea_auction.catalog,
korea_auction.ticker, imported, not copied); only the slider script is this module's, bound to this strip alone
(the auction strip's script binds every .korea-ticker on the page at once). The file is written only when it
changes; an empty catalogue writes an empty file (the home page then shows no strip).
Run hourly by a PythonAnywhere scheduled task: python3.10 /home/Carix/ua_own_strip.py
"""
from html import escape
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path('/home/Carix')
OUT = 'video/home/own.html'
STAGES = ('kiev', 'georgia', 'sea', 'korea')  # the order on the strip: in Kyiv first, bought last
STEP_MS, PAUSE_MS = 2000, 6000  # as the auction strip: a card every 2 s, a touch pauses for 6 s
TITLE = ('Наші авто в наявності та в дорозі', 'Наши авто в наличии и в пути', 'ჩვენი ავტომობილები ადგილზე და გზაში')
# where the car is now, large on its photo (owner 2026-11-30: «the most important — where they are»)
WHERE = {'kiev': ('📍 У Києві', '📍 В Киеве', '📍 კიევში'),
         'georgia': ('🇬🇪 У Грузії', '🇬🇪 В Грузии', '🇬🇪 საქართველოში'),
         'sea': ('⛴ На поромі', '⛴ На пароме', '⛴ ბორანზე'),
         'korea': ('✅ Викуплено', '✅ Выкуплено', '✅ შეძენილია')}

JS = (
    "(function(){var box=document.querySelector('#ua-own-strip .korea-ticker');if(!box)return;"
    "var t=box.querySelector('.kt-track'),hold=0;"
    "function card(){var c=t.children[0];return c?c.getBoundingClientRect().width+16:300;}"
    "function go(d){var end=t.scrollLeft+t.clientWidth>=t.scrollWidth-4;"
    "if(d>0&&end){t.scrollTo({left:0});}else if(d<0&&t.scrollLeft<=4){t.scrollTo({left:t.scrollWidth});}"
    "else{t.scrollBy({left:d*card()});}}"
    "function pause(){hold=Date.now()+" + str(PAUSE_MS) + ";}"
    "box.querySelector('.kt-prev').addEventListener('click',function(){pause();go(-1);});"
    "box.querySelector('.kt-next').addEventListener('click',function(){pause();go(1);});"
    "['pointerdown','wheel','touchstart','mouseenter','focusin'].forEach(function(ev){"
    "t.addEventListener(ev,pause,{passive:true});});"
    "if(window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches)return;"
    "setInterval(function(){if(!document.hidden&&Date.now()>hold)go(1);}," + str(STEP_MS) + ");})();"
)


def _modules(root):
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from korea_auction import catalog, collect, ticker
    return catalog, collect, ticker


def cars(catalogue_html, catalog, collect):
    """Catalogue cars with a photo and a price, absolute links, in stage order (the catalogue order within a stage)."""
    found = [c for c in catalog.parse(catalogue_html) if c['photo'] and c['price_usd'] and c['url']]
    rank = {stage: n for n, stage in enumerate(STAGES)}
    found.sort(key=lambda c: rank.get(c['stage'], len(STAGES)))
    return [dict(c, title=collect.display_name(*c['title'].split(' ', 1)) if ' ' in c['title'] else c['title'],
                 photo=catalog.absolute(c['photo']), url=catalog.absolute(c['url'])) for c in found]


def render(own, ticker):
    """Cars -> the strip (the auction strip's cards and styles), or '' without cars."""
    if not own:
        return ''
    return ('<section class="korea-ticker ua-own-strip" aria-label="%s"><style>%s</style><div class="kt-slide">'
            '<button class="kt-arrow kt-prev" type="button" aria-label="‹">‹</button>'
            '<div class="kt-track">%s</div>'
            '<button class="kt-arrow kt-next" type="button" aria-label="›">›</button>'
            '</div><script>%s</script></section>') % (
        escape(TITLE[0]), ticker.CSS, ''.join(_where(_lazy(ticker._own(car)), car) for car in own), JS)


def _where(card, car):
    """The card with a label of where the car is now, right after the card's opening tag (styled by the home page)."""
    stage = car['stage'] if car['stage'] in WHERE else 'sea'
    uk, ru, ka = WHERE[stage]
    label = '<span class="kt-where kt-where-%s" data-uk="%s" data-ru="%s" data-ka="%s">%s</span>' % (stage, uk, ru, ka, uk)
    at = card.find('>') + 1
    return card[:at] + label + card[at:]


def _lazy(card):
    """The card's photo loads when it nears the screen (the card keeps its width and height, so nothing jumps)."""
    return card.replace('<img ', '<img loading="lazy" ', 1) if card.count('<img ') == 1 else card


def build(root=ROOT):
    catalog, collect, ticker = _modules(root)
    page = (Path(root)/'video/katalog.html').read_text('utf-8')
    return render(cars(page, catalog, collect), ticker)


def write(value, root=ROOT):
    """Atomic write, only when the strip changed; returns True when written."""
    path = Path(root)/OUT
    data = value.encode('utf-8')
    if path.is_file() and path.read_bytes() == data:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(dir=path.parent, prefix='.own-')
    try:
        with os.fdopen(descriptor, 'wb') as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(name, 0o644)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)
    return True


if __name__ == '__main__':
    print('written' if write(build()) else 'unchanged')

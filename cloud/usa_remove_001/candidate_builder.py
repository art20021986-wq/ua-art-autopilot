"""USA-REMOVE: what the release removes (owner 2026-12-09, this chat: «Да, удалить полностью предыдущего поставщика…
Лоты тоже убираем, ждём нового поставщика»; the ads stay).

The previous US supplier: its tariffs (video/usa/tariffs.json), the dead calculator (video/usa/usa-calc.js), the cost
module (usa_costs.py) and the weekly tariff copy from the supplier's site (usa_tariffs_sync.py + its daily task).
The US lots: the IAAI collector (usa_ticker_job.py, usa_auction/, its data usa_auction_data/ + its hourly task), the
published lots (everything else under video/usa/) and the lots block of video/usa.html. The eyebrow, h1 and the
country switcher «Корея / Японія / США» of video/usa.html stay (the page address stays: menu, search and ads lead here).
Readers of the removed lot files already treat a missing file as «no lots» (summary «скоро», ticker, client alerts).
"""
PAGE = 'video/usa.html'
PAGES = (PAGE,)
# Fixed code files: removed with their exact hash pinned by the preview.
DELETE_FILES = ('usa_costs.py', 'usa_tariffs_sync.py', 'usa_ticker_job.py')
# Folders removed whole (generated data changes hourly: their content is copied under the job locks at the install).
DELETE_FOLDERS = ('video/usa', 'usa_auction', 'usa_auction_data')
# The only entries video/usa may hold (anything else stops the preview: nothing unknown is removed).
USA_WEB_ENTRIES = {'tariffs.json', 'usa-calc.js', 'lots.json', 'feed.json', 'gallery', 'lots'}
# Byte-code copies of the removed root modules (Python writes them on import).
PYCACHE_PREFIXES = ('usa_costs.', 'usa_tariffs_sync.', 'usa_ticker_job.')
# The scheduled tasks removed (matched by their exact command).
JOB_COMMANDS = ('python3.10 /home/Carix/usa_tariffs_sync.py', 'python3.10 /home/Carix/usa_ticker_job.py')

LOTS_START = '<!--UA-USA-LOTS-V1-->'
LOTS_END = '<!--/UA-USA-LOTS-V1-->'
HERO_STYLE = '<style id="ua-auction-hero-v1">'
NAV_START = '<nav class="ua-cty"'
NAV_END = '</nav>'
EXPECT = {LOTS_START: 1, LOTS_END: 1, HERO_STYLE: 1, NAV_START: 1, 'id="lots"': 1}
GONE = ('Зараз на торгах у США', 'Сейчас на торгах в США', 'id="kl-card"', 'id="kl-grid"', 'usa/lots.json',
        'quick-lead-dialog', 'IAAI. Ваша ціна')
DEPENDENCY_SHA256 = {}


def targets(root):
    """Existing files the candidate replaces."""
    return PAGES


def page(html):
    """usa.html with the lots block replaced by the country switcher alone (its own style kept); all else as it was."""
    for mark, count in EXPECT.items():
        if html.count(mark) != count:
            raise ValueError('USA_REMOVE_PAGE_SHAPE:' + mark[:30])
    a, b = html.index(LOTS_START), html.index(LOTS_END) + len(LOTS_END)
    block = html[a:b]
    style = block[block.index(HERO_STYLE):block.index('</style>', block.index(HERO_STYLE)) + len('</style>')]
    nav = block[block.index(NAV_START):block.index(NAV_END, block.index(NAV_START)) + len(NAV_END)]
    out = html[:a] + '<section class="ua-us" id="lots">' + style + nav + '</section>' + html[b:]
    if any(g in out for g in GONE) or out.count('<h1') != 1 or 'class="ey"' not in out or 'usa.html#lots' not in out:
        raise ValueError('USA_REMOVE_RESULT')
    return out


def build(source, dependencies):
    """{name: new bytes}."""
    return {PAGE: page(source[PAGE].decode('utf-8')).encode('utf-8')}


def restore_text(before):
    return before


def is_page(name):
    return name.endswith('.html')

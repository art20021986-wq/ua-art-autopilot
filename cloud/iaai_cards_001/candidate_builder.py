"""Build the IAAI-CARDS candidate (owner: «Добавь IAAI США и IAAI Канада», Картинка 23 approved, live «Да»).

Scope: add one informational auction card to the «Аукціони, до яких ви отримуєте доступ» (kr-grid) section on two
pages — «IAAI США» on video/usa.html (after Copart США / Manheim) and «IAAI Канада» on video/canada.html (after
Copart Canada). Text only, like the existing Copart/Manheim cards (no links, no buttons). One <div class="kr-card">
inserted per page, proven by an exact length/count check; everything else byte-for-byte unchanged.

The kr-grid section is static page markup; the hourly auction jobs write only lot data (lots.json / ticker), never
this navigation section, so the one-time edit persists.
"""
USA = 'video/usa.html'
CANADA = 'video/canada.html'
PAGES = (USA, CANADA)
DEPENDENCY_SHA256 = {}

# The unique tail of each page's kr-grid: the last existing card's visible text + the card/grid/section close.
ANCHOR = {
    USA: 'Огляд ринку США · оптовий аукціон</span></div></div></section>',
    CANADA: 'Онлайн-торги вт і чт · Онтаріо 10:00 ET</span></div></div></section>',
}
# The card inserted on each page (mirrors the existing kr-card markup; title plain like «Copart США», subtitle translated).
CARD = {
    USA: ('<div class="kr-card"><b>IAAI США</b>'
          '<span data-uk="Онлайн-торги · страхові та пошкоджені авто США"'
          ' data-ru="Онлайн-торги · страховые и повреждённые авто США"'
          ' data-ka="ონლაინ-ვაჭრობა · სადაზღვევო და დაზიანებული ავტომობილები (აშშ)">'
          'Онлайн-торги · страхові та пошкоджені авто США</span></div>'),
    CANADA: ('<div class="kr-card"><b>IAAI Канада</b>'
             '<span data-uk="Онлайн-торги · страхові та пошкоджені авто Канади"'
             ' data-ru="Онлайн-торги · страховые и повреждённые авто Канады"'
             ' data-ka="ონლაინ-ვაჭრობა · სადაზღვევო და დაზიანებული ავტომობილები (კანადა)">'
             'Онлайн-торги · страхові та пошкоджені авто Канади</span></div>'),
}
GRID_CLOSE = '</div></section>'


def _require(html, token, count):
    if html.count(token) != count:
        raise ValueError('IAAI_SHAPE:%s:%d!=%d' % (token[:30], html.count(token), count))


def _page_of(html):
    found = [p for p in PAGES if html.count(ANCHOR[p]) == 1]
    if len(found) != 1:
        raise ValueError('IAAI_SHAPE:anchor:%d' % len(found))
    return found[0]


def switch_page(html):
    """One page with its IAAI card appended to the kr-grid; everything else byte-for-byte as it was."""
    page = _page_of(html)
    anchor, card = ANCHOR[page], CARD[page]
    _require(html, '<div class="kr-grid">', 1)
    _require(html, card, 0)  # not already added (idempotency guard)
    head = anchor[:-len(GRID_CLOSE)]          # the last card's close, before the grid/section close
    if not head.endswith('</span></div>'):
        raise ValueError('IAAI_RESULT:anchor-shape')
    out = html.replace(anchor, head + card + GRID_CLOSE, 1)
    if out.count(card) != 1 or len(out) != len(html) + len(card):
        raise ValueError('IAAI_RESULT')
    return out


def targets(root):
    return PAGES


def build(source, dependencies):
    return {name: switch_page(source[name].decode('utf-8')).encode('utf-8') for name in PAGES}


def is_page(name):
    return name.endswith('.html')

"""Build the CTY-RIBBON candidate (owner: «лента-переключатель, щоб гортався вліво-вправо», Картинка 21 approved).

Scope: turn the top ua-cty country switcher into a horizontally scrollable ribbon on all four auction pages
(video/korea.html, video/japan.html, video/usa.html, video/canada.html). CSS only, layout only: the pills stop
shrinking (so their labels stay readable) and the nav scrolls left-right when they overflow a narrow screen; on a
wide screen they still fill the row as before. No markup, no links, no pills and no page content change — the Канада
pill stays where it is. The two ua-cty CSS rules are byte-identical on all four pages, so the edit is one exact
find-replace per page, proven by an exact length check.

The ua-cty block is static page markup; the hourly auction job writes only lot data (lots.json / ticker), never the
page navigation or its styles, so this one-time CSS edit persists.
"""
KOREA = 'video/korea.html'
JAPAN = 'video/japan.html'
USA = 'video/usa.html'
CANADA = 'video/canada.html'
PAGES = (KOREA, JAPAN, USA, CANADA)
DEPENDENCY_SHA256 = {}

# The two ua-cty rules, byte-identical on all four pages. CSS_OLD is the whole .ua-cty rule (closing brace included);
# A_OLD is the start of the .ua-cty a rule up to and including max-width, so the replacement only prepends flex/wrap.
CSS_OLD = '.ua-cty{display:flex;gap:8px;margin:0 0 18px}'
CSS_NEW = ('.ua-cty{display:flex;gap:8px;margin:0 0 18px;overflow-x:auto;scrollbar-width:none;'
           '-webkit-overflow-scrolling:touch}.ua-cty::-webkit-scrollbar{display:none}')
A_OLD = '.ua-cty a{flex:1;max-width:220px;'
A_NEW = '.ua-cty a{flex:1 0 auto;max-width:220px;white-space:nowrap;'
RIBBON_MARK = '.ua-cty::-webkit-scrollbar'  # present only once the ribbon is applied
DELTA = (len(CSS_NEW) - len(CSS_OLD)) + (len(A_NEW) - len(A_OLD))


def _require(html, token, count):
    if html.count(token) != count:
        raise ValueError('RIBBON_SHAPE:%s:%d!=%d' % (token[:30], html.count(token), count))


def switch_page(html):
    """One page with the ua-cty switcher turned into a left-right ribbon; everything else byte-for-byte as it was."""
    _require(html, '<nav class="ua-cty"', 1)
    _require(html, CSS_OLD, 1)
    _require(html, A_OLD, 1)
    _require(html, RIBBON_MARK, 0)  # not already a ribbon (idempotency guard)
    out = html.replace(CSS_OLD, CSS_NEW, 1).replace(A_OLD, A_NEW, 1)
    if not (CSS_NEW in out and A_NEW in out and out.count(RIBBON_MARK) == 1
            and len(out) == len(html) + DELTA):
        raise ValueError('RIBBON_RESULT')
    return out


def targets(root):
    return PAGES


def build(source, dependencies):
    return {name: switch_page(source[name].decode('utf-8')).encode('utf-8') for name in PAGES}


def is_page(name):
    return name.endswith('.html')

"""Build the CANADA-SWITCHER candidate (owner: «Добавь Канаду в переключатель Корея/Японія/США»).

Scope: add the «Канада» pill to the top ua-cty country switcher on video/korea.html and video/japan.html, right after
the США pill (usa.html and canada.html already carry the four-country switcher from AMERICA-CARDS). Nothing else on the
pages changes — the single edit is the inserted pill, proven by an exact length/count check.

The ua-cty nav on korea/japan is static page markup: the hourly korea_auction job (job.publish_lots) writes only the
lot data (lots.json / ticker), never the page navigation, so this one-time edit persists. The USA pill has been stable
there since it was added the same way.
"""
KOREA = 'video/korea.html'
JAPAN = 'video/japan.html'
PAGES = (KOREA, JAPAN)
DEPENDENCY_SHA256 = {}

# The США pill is the last pill before </nav> and is NOT aria-current on korea/japan — unique anchor on each page.
USA_END = ('<a href="/video/usa.html#lots"><span aria-hidden="true">\U0001F1FA\U0001F1F8</span> '
           '<span data-uk="США" data-ru="США" data-ka="\u10d0\u10e8\u10e8">США</span></a></nav>')
PILL_CANADA = ('<a href="/video/canada.html#lots"><span aria-hidden="true">\U0001F1E8\U0001F1E6</span> '
               '<span data-uk="Канада" data-ru="Канада" data-ka="\u10d9\u10d0\u10dc\u10d0\u10d3\u10d0">Канада</span></a>')
USA_END_NEW = USA_END[:-6] + PILL_CANADA + '</nav>'  # keep the США pill, insert Канада, then close the nav


def _require(html, token, count):
    if html.count(token) != count:
        raise ValueError('CANSW_SHAPE:%s:%d!=%d' % (token[:30], html.count(token), count))


def switch_page(html):
    """One page with the Канада pill added to its ua-cty switcher; everything else byte-for-byte as it was."""
    _require(html, '<nav class="ua-cty"', 1)
    _require(html, USA_END, 1)
    _require(html, '/video/canada.html#lots', 0)  # the switcher pill is not there yet (menu tile has no #lots)
    out = html.replace(USA_END, USA_END_NEW, 1)
    if (out.count('/video/canada.html#lots') != 1 or out.count('<nav class="ua-cty"') != 1
            or len(out) != len(html) + len(PILL_CANADA)):
        raise ValueError('CANSW_RESULT')
    return out


def targets(root):
    return PAGES


def build(source, dependencies):
    return {name: switch_page(source[name].decode('utf-8')).encode('utf-8') for name in PAGES}


def is_page(name):
    return name.endswith('.html')

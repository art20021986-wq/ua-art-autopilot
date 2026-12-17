"""Build the AMERICA-CARDS candidate (owner approved by image «США · Картинка 4» / «Канада · Картинка 5»).

Scope ① (cards only, no live lots, no terms):
- video/usa.html: a lead line, the «Канада» pill in the country switcher, and an «Аукціони, до яких ви отримуєте
  доступ» section (mirror of the Korea/Japan one) with the cards Copart США and Manheim.
- video/canada.html (new): the same minimal cards page, Canada-branded, with the card Copart Canada; the switcher marks
  Канада current; its own menu marks Канада online.
The site menu marks Canada «● онлайн» by itself once video/canada.html exists (ua_site_menu._flags/exists + the daily
menu job), so no menu module is changed here. The korea/japan switcher pill is a separate step (ticker.py).

Card schedule text is the owner-approved wording (days/times from the public Copart sale calendar). Every live phrase
must be found exactly as counted; usa.html without the edits is usa.html as it was.
"""
import re

USA = 'video/usa.html'
CANADA = 'video/canada.html'
PAGES = (USA, CANADA)
DEPENDENCY_SHA256 = {}

# ---- exact live anchors on usa.html (USA-TITLE state, 2026-12-11) ----
NAV_USA = ('<nav class="ua-cty" aria-label="Аукціони за країнами">'
           '<a href="/video/korea.html#lots"><span aria-hidden="true">🇰🇷</span> '
           '<span data-uk="Корея" data-ru="Корея" data-ka="კორეა">Корея</span></a>'
           '<a href="/video/japan.html#lots"><span aria-hidden="true">🇯🇵</span> '
           '<span data-uk="Японія" data-ru="Япония" data-ka="იაპონია">Японія</span></a>'
           '<a href="/video/usa.html#lots" aria-current="page"><span aria-hidden="true">🇺🇸</span> '
           '<span data-uk="США" data-ru="США" data-ka="აშშ">США</span></a></nav>')

PILL_KOREA = ('<a href="/video/korea.html#lots"><span aria-hidden="true">🇰🇷</span> '
              '<span data-uk="Корея" data-ru="Корея" data-ka="კორეა">Корея</span></a>')
PILL_JAPAN = ('<a href="/video/japan.html#lots"><span aria-hidden="true">🇯🇵</span> '
              '<span data-uk="Японія" data-ru="Япония" data-ka="იაპონია">Японія</span></a>')
PILL_USA = ('<a href="/video/usa.html#lots"%s><span aria-hidden="true">🇺🇸</span> '
            '<span data-uk="США" data-ru="США" data-ka="აშშ">США</span></a>')
PILL_CANADA = ('<a href="/video/canada.html#lots"%s><span aria-hidden="true">🇨🇦</span> '
               '<span data-uk="Канада" data-ru="Канада" data-ka="კანადა">Канада</span></a>')

CUR = ' aria-current="page"'


def nav(current):
    """The four-country switcher; `current` is 'usa' or 'canada'."""
    return ('<nav class="ua-cty" aria-label="Аукціони за країнами">' + PILL_KOREA + PILL_JAPAN
            + PILL_USA % (CUR if current == 'usa' else '')
            + PILL_CANADA % (CUR if current == 'canada' else '') + '</nav>')


H1_USA = ('<h1 data-uk="Авто з аукціонів Америки — під ключ" data-ru="Авто с аукционов Америки — под ключ" '
          'data-ka="ავტომობილები ამერიკის აუქციონებიდან — სრული მომსახურებით">Авто з аукціонів Америки — під ключ</h1>')
H1_USA_NEW = ('<h1 data-uk="Авто з аукціонів США — під ключ" data-ru="Авто с аукционов США — под ключ" '
              'data-ka="ავტომობილები აშშ-ის აუქციონებიდან — სრული მომსახურებით">Авто з аукціонів США — під ключ</h1>')
H1_CANADA = ('<h1 data-uk="Авто з аукціонів Канади — під ключ" data-ru="Авто с аукционов Канады — под ключ" '
             'data-ka="ავტომობილები კანადის აუქციონებიდან — სრული მომსახურებით">Авто з аукціонів Канади — під ключ</h1>')

EY_USA = ('<div data-uk="🇺🇸 Аукціони США" data-ru="🇺🇸 Аукционы США" data-ka="🇺🇸 აშშ-ის აუქციონები" '
          'class="ey">🇺🇸 Аукціони США</div>')
EY_CANADA = ('<div data-uk="🇨🇦 Аукціони Канади" data-ru="🇨🇦 Аукционы Канады" data-ka="🇨🇦 კანადის აუქციონები" '
             'class="ey">🇨🇦 Аукціони Канади</div>')

LEAD_USA = ('<p class="ua-amc-lead" data-uk="Авто з аукціонів США — онлайн, разом з нами." '
            'data-ru="Авто с аукционов США — онлайн, вместе с нами." '
            'data-ka="ავტომობილები აშშ-ის აუქციონებიდან — ონლაინ, ჩვენთან ერთად.">'
            'Авто з аукціонів США — онлайн, разом з нами.</p>')
LEAD_CANADA = ('<p class="ua-amc-lead" data-uk="Авто з аукціонів Канади — онлайн, разом з нами." '
               'data-ru="Авто с аукционов Канады — онлайн, вместе с нами." '
               'data-ka="ავტომობილები კანადის აუქციონებიდან — ონლაინ, ჩვენთან ერთად.">'
               'Авто з аукціонів Канади — онлайн, разом з нами.</p>')

# Reuse the Korea/Japan source-section look; usa.html does not carry these classes, so ship them once.
STYLE = ('<style id="ua-amc">.ua-amc-lead{font-size:15px;line-height:1.5;margin:10px 0 0;color:#c9d3e0;max-width:760px}'
         '.kr-sec{margin-top:34px}.kr-sec h2{font-size:26px;margin:0 0 16px}'
         '.kr-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px}'
         '.kr-card{background:#13233a;border:1px solid #23344f;border-radius:16px;padding:18px}'
         '.kr-card b{display:block;font-size:17px;margin-bottom:6px}.kr-card span{opacity:.85}</style>')

SEC_TITLE = ('<h2><span data-uk="Аукціони, до яких ви отримуєте доступ" '
             'data-ru="Аукционы, к которым вы получаете доступ" '
             'data-ka="აუქციონები, რომლებზეც იღებთ წვდომას">Аукціони, до яких ви отримуєте доступ</span></h2>')


def card(name, uk, ru, ka):
    return ('<div class="kr-card"><b>%s</b><span data-uk="%s" data-ru="%s" data-ka="%s">%s</span></div>'
            % (name, uk, ru, ka, uk))


CARDS_USA = (
    card('Copart США', 'Онлайн-торги пн–пт · старт 10:00–12:00 за місцевим часом',
         'Онлайн-торги пн–пт · старт 10:00–12:00 по местному времени',
         'ონლაინ-ვაჭრობა ორშ–პარ · დაწყება 10:00–12:00 ადგილობრივი დროით'),
    card('Manheim', 'Огляд ринку США · оптовий аукціон', 'Обзор рынка США · оптовый аукцион',
         'აშშ-ის ბაზრის მიმოხილვა · საბითუმო აუქციონი'),
)
CARDS_CANADA = (
    card('Copart Canada', 'Онлайн-торги вт і чт · Онтаріо 10:00 ET', 'Онлайн-торги вт и чт · Онтарио 10:00 ET',
         'ონლაინ-ვაჭრობა სამ და ხუთ · ონტარიო 10:00 ET'),
)


def section(cards):
    return STYLE + '<section class="kr-sec">' + SEC_TITLE + '<div class="kr-grid">' + ''.join(cards) + '</div></section>'


# usa.html menu tile for Canada (to-order); on canada.html we flip it to online.
MENU_CANADA_OFFLINE = ('<a class="ua-sm-flag" href="/video/podbor.html?strana=canada">'
                       '<img src="/video/order/flags/canada.svg" width="32" height="21" alt="" loading="lazy">'
                       '<b data-uk="Канада" data-ru="Канада" data-ka="კანადა">Канада</b>'
                       '<small data-uk="під замовлення" data-ru="под заказ" data-ka="შეკვეთით">під замовлення</small></a>')
MENU_CANADA_ONLINE = ('<a class="ua-sm-flag ua-sm-on" href="/video/canada.html">'
                      '<img src="/video/order/flags/canada.svg" width="32" height="21" alt="" loading="lazy">'
                      '<b data-uk="Канада" data-ru="Канада" data-ka="კანადა">Канада</b>'
                      '<small data-uk="● онлайн" data-ru="● онлайн" data-ka="● ონლაინ">● онлайн</small></a>')


def _require(html, token, count):
    if html.count(token) != count:
        raise ValueError('AMC_SHAPE:%s:%d!=%d' % (token[:30], html.count(token), count))


def usa_page(html):
    """usa.html with the Канада pill, a lead and the sources section; everything else as it was."""
    _require(html, NAV_USA, 1)
    _require(html, H1_USA, 1)
    _require(html, 'id="ua-amc"', 0)
    out = html.replace(H1_USA, H1_USA_NEW + LEAD_USA, 1)
    out = out.replace(NAV_USA, nav('usa') + section(CARDS_USA), 1)
    if 'kr-card' not in out or 'Copart США' not in out or 'Manheim' not in out \
            or out.count('/video/canada.html#lots') != 1:
        raise ValueError('AMC_USA_RESULT')
    return out


# USA-identity strings on usa.html that must read Canada on canada.html (the USA menu flag tile «Америка → usa.html»
# and the USA switcher pill stay as they are: they point at the USA page). Each is replaced exactly, all languages.
CANADA_TRANSLATIONS = (
    ('<link rel="canonical" href="https://www.uaart.com.ua/video/usa.html">',
     '<link rel="canonical" href="https://www.uaart.com.ua/video/canada.html">'),
    ('<meta property="og:url" content="https://www.uaart.com.ua/video/usa.html">',
     '<meta property="og:url" content="https://www.uaart.com.ua/video/canada.html">'),
    ('Аукціони США — авто під ключ', 'Аукціони Канади — авто під ключ'),
    ('Аукционы США — авто под ключ', 'Аукционы Канады — авто под ключ'),
    ('აშშ-ის აუქციონები — ავტომობილი სრული მომსახურებით', 'კანადის აუქციონები — ავტომობილი სრული მომსახურებით'),
    ('Авто з аукціонів США під ключ до Києва.', 'Авто з аукціонів Канади під ключ до Києва.'),
    ('Авто с аукционов США под ключ до Киева.', 'Авто с аукционов Канады под ключ до Киева.'),
    ('ავტომობილები აშშ-ის აუქციონებიდან კიევამდე.', 'ავტომობილები კანადის აუქციონებიდან კიევამდე.'),
    ('{"@type":"ListItem","position":2,"name":"Аукціони США","item":"https://www.uaart.com.ua/video/usa.html"}',
     '{"@type":"ListItem","position":2,"name":"Аукціони Канади","item":"https://www.uaart.com.ua/video/canada.html"}'),
)


def canada_page(usa_html):
    """A new canada.html built from the usa.html template: Canada branding, the Copart Canada card, menu online."""
    _require(usa_html, EY_USA, 1)
    _require(usa_html, MENU_CANADA_OFFLINE, 1)
    for old, _new in CANADA_TRANSLATIONS:
        if old not in usa_html:
            raise ValueError('AMC_TR_MISSING:' + old[:30])
    out = usa_html
    for old, new in CANADA_TRANSLATIONS:
        out = out.replace(old, new)
    out = out.replace(EY_USA, EY_CANADA, 1)
    out = out.replace(H1_USA, H1_CANADA + LEAD_CANADA, 1)
    out = out.replace(NAV_USA, nav('canada') + section(CARDS_CANADA), 1)
    out = out.replace(MENU_CANADA_OFFLINE, MENU_CANADA_ONLINE)
    # Identity text that must now read Canada. The USA switcher pill (/video/usa.html#lots) and the USA menu flag tile
    # (/video/usa.html, «Америка») are kept on purpose — they point at the USA page.
    for bad in ('аукціонів США', 'Аукціони США', 'Аукционы США', 'аукционов США',
                'аукціонів Америки', 'Америки', 'canonical" href="https://www.uaart.com.ua/video/usa.html'):
        if bad in out:
            raise ValueError('AMC_CANADA_RESIDUAL:' + bad)
    if ('Copart Canada' not in out or 'Авто з аукціонів Канади' not in out
            or 'ua-sm-on" href="/video/canada.html"' not in out or 'Copart США' in out
            or out.count('/video/canada.html#lots') != 1):
        raise ValueError('AMC_CANADA_RESULT')
    return out


def targets(root):
    """Existing files the candidate reads (canada.html is new, built from usa.html)."""
    return (USA,)


def build(source, dependencies):
    usa = source[USA].decode('utf-8')
    return {USA: usa_page(usa).encode('utf-8'), CANADA: canada_page(usa).encode('utf-8')}


def is_page(name):
    return name.endswith('.html')


def menu_autoflip_ok(menu_module):
    """Prove the site menu marks Canada «● онлайн» → /video/canada.html by itself once video/canada.html exists:
    run the live ua_site_menu._flags() for every language with the online country pages present, and check Canada is
    online with the right link while the eight tiles, their order and the other hrefs are unchanged (no broken links)."""
    import os
    import tempfile
    online = ('korea', 'japan', 'usa', 'canada')
    to_order = ('europe', 'china', 'uae', 'georgia')
    with tempfile.TemporaryDirectory() as root:
        for slug in online:
            open(os.path.join(root, slug + '.html'), 'w').close()
        for lang in ('uk', 'ru', 'ka'):
            strip = menu_module._flags(lang, '/video/canada.html', root)
            if strip.count('<a class="ua-sm-flag') != 8:
                return False
            if 'ua-sm-flag ua-sm-on" href="/video/canada.html"' not in strip:
                return False
            if any('href="/video/%s.html"' % slug not in strip for slug in online):
                return False
            if any('podbor.html?strana=%s' % slug not in strip for slug in to_order):
                return False
            # the eight country slugs stay in their fixed order
            order = [s for s in ('korea', 'japan', 'usa', 'europe', 'china', 'canada', 'uae', 'georgia')
                     if ('flags/%s.svg' % s) in strip]
            if order != ['korea', 'japan', 'usa', 'europe', 'china', 'canada', 'uae', 'georgia']:
                return False
    return True

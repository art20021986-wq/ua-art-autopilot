"""The site menu: one source of the site's sections, the same menu on every page (SITE-MENU-001, session 49).

Owner 2026-11-29: «Справа вверху у нас типа меню. И скелет сайта сделай грамотно…»; «Особистий кабінет / Личный кабинет»
first in the menu, top right (owner via coordinator, chat 51 event 2895ecb1); the menu follows the site by itself.

apply(html) writes one block into the page header, right before the RU / UA / GE switch (after the «Головна» / «Назад»
buttons of ua_header_nav): on a phone a ☰ button top right opening a drawer (native <dialog>), on a computer the sections
in a row with an «Аукціони онлайн» drop-down (native <details>) and the «Особистий кабінет» button. The links are plain
HTML (search engines and any phone see them); labels carry data-uk / data-ru / data-ka like the rest of the site, so the
site's language switch translates them. The header's old three-link nav (.desktop-nav, the source of the old ☰ that
i18n-home-ge.js builds) is taken out: the old ☰ is not built any more.
Items come only from ITEMS / COUNTRIES; an item is shown only while its page exists under VIDEO (a new country page shows
up by itself, a removed one disappears). The current page gets aria-current="page" (a dot, not the open-parent mark).
The login button is <a href="/video/kabinet.html" data-ua-login>: the shared login window (ua-login.js) opens on it for a
visitor who is not logged in; without the script it is a plain link to the cabinet.
Pages without a brand header (privacy) are returned unchanged. remove(html) takes the block out (the old .desktop-nav is
not written back: a page rollback restores files from the backup).
"""
import html as _html
import os
import re

START = '<!--UA-SITE-MENU-V1-->'
END = '<!--/UA-SITE-MENU-V1-->'
VIDEO = os.environ.get('UA_SITE_MENU_VIDEO', '/home/Carix/video')
LOGIN = '/video/kabinet.html'
# The one login window of the site (data-ua-login opens it); the menu block loads it on every page.
LOGIN_JS = '<script src="/video/order/ua-login.js?v=site-menu-1" defer></script>'

# (key, href, uk, ru, ka, short uk, short ru, short ka) — short labels stand in the computer row.
ITEMS = (
    ('home', '/video/index.html', 'Головна', 'Главная', 'მთავარი', '', '', ''),
    ('auctions', '', 'Аукціони онлайн', 'Аукционы онлайн', 'ონლაინ აუქციონები',
     'Аукціони онлайн', 'Аукционы онлайн', 'ონლაინ აუქციონები'),
    ('podbor', '/video/podbor.html', 'Замовити авто', 'Заказать авто', 'ავტომობილის შეკვეთა',
     'Замовити авто', 'Заказать авто', 'შეკვეთა'),
    ('katalog', '/video/katalog.html', 'Автомобілі в наявності', 'Автомобили в наличии', 'ავტომობილები მარაგში',
     'В наявності', 'В наличии', 'მარაგში'),
    ('fin', '', '', '', '', '', '', ''),
    ('how', '', '', '', '', '', '', ''),
    ('rev', '', '', '', '', '', '', ''),
    ('info', '/video/info.html', 'Умови купівлі та доставки', 'Условия покупки и доставки',
     'ყიდვისა და მიწოდების პირობები', 'Умови', 'Условия', 'პირობები'),
)
HOME = '/video/index.html'
# MENU-SECTIONS-001 (owner 2026-11-30): the menu repeats the numbered sections of the home page (HOME-BLOCKS-002, anchors
# id="razdil-<kind>"). An item whose section is on the home page opens it there; while it is not, «Аукціони онлайн»,
# «Замовити авто» and «Автомобілі в наявності» keep their own pages and the other sections are not shown.
# key: (anchor kind, number, uk, ru, ka, short uk, short ru, short ka)
SECTIONS = {
    'auctions': ('auc', 1, 'Онлайн-аукціони', 'Онлайн-аукционы', 'ონლაინ აუქციონები', 'Аукціони', 'Аукционы',
                 'აუქციონები'),
    'podbor': ('ord', 2, 'Авто під замовлення', 'Авто под заказ', 'ავტომობილი შეკვეთით', 'Під замовлення', 'Под заказ',
               'შეკვეთით'),
    'katalog': ('own', 3, 'Наші авто в наявності та в дорозі', 'Наши авто в наличии и в пути',
                'ჩვენი ავტომობილები ადგილზე და გზაში', 'Наші авто', 'Наши авто', 'ჩვენი ავტო'),
    'fin': ('fin', 4, 'Кредит і лізинг', 'Кредит и лизинг', 'კრედიტი და ლიზინგი', 'Кредит', 'Кредит', 'კრედიტი'),
    'how': ('how', 5, '5 кроків до вашого авто', '5 шагов к вашему авто', '5 ნაბიჯი თქვენი ავტომობილისკენ',
            '5 кроків', '5 шагов', '5 ნაბიჯი'),
    'rev': ('rev', 6, 'Відгуки та історія продажів', 'Отзывы и история продаж', 'შეფასებები და გაყიდვების ისტორია',
            'Відгуки', 'Отзывы', 'შეფასებები'),
}
ALL_AUCTIONS = ('Усі аукціони', 'Все аукционы', 'ყველა აუქციონი')
_ANCHOR = re.compile(r'id="razdil-([a-z]+)"')
_SEEN = {}
# The countries the home page already names (data-ua-country): a country is listed while video/<slug>.html exists.
COUNTRIES = (
    ('korea', 'Корея', 'Корея', 'კორეა'), ('japan', 'Японія', 'Япония', 'იაპონია'),
    ('usa', 'Америка', 'Америка', 'აშშ'), ('europe', 'Європа', 'Европа', 'ევროპა'),
    ('china', 'Китай', 'Китай', 'ჩინეთი'), ('canada', 'Канада', 'Канада', 'კანადა'),
    ('uae', 'ОАЕ', 'ОАЭ', 'ემირატები'), ('georgia', 'Грузія', 'Грузия', 'საქართველო'),
)
CABINET = ('Особистий кабінет', 'Личный кабинет', 'პირადი კაბინეტი')
# The 8 countries as on the home page (owner 2026-11-30): a country whose page exists is «● онлайн» and opens it; the
# others are «під замовлення» and open the order form for that country. Flags: /video/order/flags/<slug>.svg.
ONLINE = ('● онлайн', '● онлайн', '● ონლაინ')
TO_ORDER = ('під замовлення', 'под заказ', 'შეკვეთით')
FLAGS_BEFORE = 'info'  # the strip stands right above this item (with the sections: under «Авто під замовлення»)
FLAGS_AFTER = 'podbor'
MENU = ('Меню', 'Меню', 'მენიუ')
CLOSE = ('Закрити меню', 'Закрыть меню', 'მენიუს დახურვა')
CONTACTS = (
    ('call', 'tel:+380992222002', ('Зателефонувати +380 99 222 20 02', 'Позвонить +380 99 222 20 02',
                                   'დარეკვა +380 99 222 20 02')),
    ('', 'https://wa.me/380992222002', ('WhatsApp',) * 3),
    ('', 'https://t.me/UA_artcompany_LLC_bot', ('Telegram',) * 3),
    ('', 'viber://chat?number=%2B380992222002', ('Viber',) * 3),
    ('', 'https://maps.app.goo.gl/8T9A5H8YCtSs5eHH8', ('Офіс на мапі', 'Офис на карте', 'ოფისი რუკაზე')),
    # SITE-EMAIL-001 (owner 2026-11-30): the company's work email.
    ('mail', 'mailto:uaartcompanyllc@gmail.com', ('✉️ uaartcompanyllc@gmail.com',) * 3),
)
_LANGS = ('uk', 'ru', 'ka')
_HEADER = re.compile(r'<a [^>]*class="brand"|<div class=[\'"]logo[\'"]>')
_SWITCH = re.compile(r'<(?:div|nav) class="lang-toggle[^"]*"')
_SVYAZ = re.compile(r'<div class=[\'"]svyaz[\'"]>')
_HNAV_END = '<!--/UA-HEADER-NAV-V1-->'
_OLD_NAV = re.compile(r'<nav class="desktop-nav".*?</nav>', re.S)
_LANG = re.compile(r'<html[^>]*\slang=["\']?([a-z]{2})', re.I)
_CANONICAL = re.compile(r'<link[^>]+rel=["\']canonical["\'][^>]+href=["\']([^"\']+)["\']', re.I)
_ICON = {
    'menu': '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" '
            'stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>',
    'close': '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.2" '
             'stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg>',
    'user': '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.9" '
            'stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="8" r="4"/><path d="M4 21c1.5-4 4.5-6 8-6s6.5 '
            '2 8 6"/></svg>',
}


def _esc(value):
    return _html.escape(value, quote=True)


def _t(labels, lang, tag='span', attrs=''):
    """A label the site's language switch translates (data-uk / data-ru / data-ka), shown in the page language."""
    text = labels[_LANGS.index(lang)]
    return '<%s%s data-uk="%s" data-ru="%s" data-ka="%s">%s</%s>' % (
        tag, attrs, _esc(labels[0]), _esc(labels[1]), _esc(labels[2]), _esc(text), tag)


def _aria(labels, lang, name='aria-label'):
    return ' %s="%s" data-uk-aria="%s" data-ru-aria="%s" data-ka-aria="%s"' % (
        name, _esc(labels[_LANGS.index(lang)]), _esc(labels[0]), _esc(labels[1]), _esc(labels[2]))


def exists(href, root=None):
    """The page behind a /video/… link is on the server."""
    return os.path.isfile(os.path.join(root or VIDEO, href[len('/video/'):]))


def countries(root=None):
    """(slug, uk, ru, ka) of the countries whose page exists, in the fixed order."""
    return tuple(c for c in COUNTRIES if exists('/video/%s.html' % c[0], root))


def sections(root=None, html=None):
    """The section kinds on the home page (its html when given: the home page being written, else the file)."""
    if html is None:
        path = os.path.join(root or VIDEO, 'index.html')
        try:
            stat = os.stat(path)
        except OSError:
            return frozenset()
        key = (path, stat.st_mtime_ns, stat.st_size)
        if key not in _SEEN:
            with open(path, encoding='utf-8', errors='replace') as source:
                _SEEN.clear()
                _SEEN[key] = frozenset(_ANCHOR.findall(source.read()))
        return _SEEN[key]
    return frozenset(_ANCHOR.findall(html))


def items(root=None, home=None):
    """The menu as it stands now: (key, href, labels, short labels, number) of the items shown. An item whose section is
    on the home page opens it (number 1-6); otherwise its own page, while that exists."""
    found = sections(root, home)
    out = []
    for key, href, uk, ru, ka, suk, sru, ska in ITEMS:
        section = SECTIONS.get(key)
        if section and section[0] in found:
            if key == 'auctions' and not countries(root):
                continue
            out.append((key, HOME + '#razdil-' + section[0], section[2:5], section[5:8], section[1]))
            continue
        if key == 'auctions':
            if not countries(root):
                continue
        elif not href or not exists(href, root):
            continue
        out.append((key, href, (uk, ru, ka), (suk or uk, sru or ru, ska or ka), 0))
    return tuple(out)


def state(root=None):
    """What the menu shows, for the daily check: item keys, country slugs and the home page sections it opens."""
    menu = items(root)
    return {'items': [i[0] for i in menu], 'countries': [c[0] for c in countries(root)],
            'cabinet': exists(LOGIN, root), 'sections': [SECTIONS[i[0]][0] for i in menu if i[4]]}


def _country_href(slug, path, root):
    """The Russian copy of a country page only from a Russian page (an address with /ru/): the html lang of a page is
    not its visible language (the catalogue is marked ru and shown in Ukrainian by default)."""
    ru = '/video/ru/%s.html' % slug
    return ru if '/ru/' in path and exists(ru, root) else '/video/%s.html' % slug


def _current(href, path):
    return ' aria-current="page"' if href and path == href else ''


def _flags(lang, path, root):
    """The countries strip of the drawer (8 tiles, 4 per row)."""
    tiles = []
    for slug, uk, ru, ka in COUNTRIES:
        page = '/video/%s.html' % slug
        online = exists(page, root)
        href = _country_href(slug, path, root) if online else '/video/podbor.html?strana=' + slug
        tiles.append('<a class="ua-sm-flag%s" href="%s"><img src="/video/order/flags/%s.svg" width="32" height="21" '
                     'alt="" loading="lazy">%s%s</a>' % (' ua-sm-on' if online else '', _esc(href), slug,
                                                       _t((uk, ru, ka), lang, 'b'),
                                                       _t(ONLINE if online else TO_ORDER, lang, 'small')))
    return '<li class="ua-sm-flags">' + ''.join(tiles) + '</li>'


def _num(number):
    return '<i class="ua-sm-n" aria-hidden="true">%d</i>' % number if number else ''


def render(lang='uk', path='', root=None, home=None):
    """The menu block for a page in `lang` (uk / ru / ka) whose address is `path` (/video/…); `home`: the home page's
    html when it is the page being written."""
    lang = lang if lang in _LANGS else 'uk'
    menu = items(root, home)
    flags_at = FLAGS_AFTER if any(m[4] for m in menu if m[0] == FLAGS_AFTER) else None
    land = [(_country_href(c[0], path, root), c[1:]) for c in countries(root)]
    in_auctions = any(path == href or path == href.replace('/video/ru/', '/video/') for href, _ in land)
    cabinet = exists(LOGIN, root)
    login = ('<a class="ua-sm-login" href="%s" data-ua-login>%s%s</a>' % (LOGIN, _ICON['user'], _t(CABINET, lang))
             if cabinet else '')
    # Computer row.
    row = []
    for key, href, labels, short, number in menu:
        if key == 'home':
            continue
        if key == 'auctions':
            links = ''.join('<a href="%s"%s>%s</a>' % (h, _current(h, path), _t(names, lang)) for h, names in land)
            if number:
                links = '<a href="%s">%s</a>' % (href, _t(ALL_AUCTIONS, lang)) + links
            row.append('<details class="ua-sm-dd"><summary%s>%s</summary><div class="ua-sm-drop">%s</div></details>' % (
                ' class="ua-sm-here"' if in_auctions else '', _t(short, lang), links))
        else:
            row.append('<a href="%s"%s>%s</a>' % (href, _current(href, path), _t(short, lang)))
    desk = '<nav class="ua-sm-row"%s>%s</nav>' % (_aria(MENU, lang), ''.join(row)) + login.replace(
        'class="ua-sm-login"', 'class="ua-sm-login ua-sm-desk"')
    # Phone drawer.
    lis = []
    for key, href, labels, short, number in menu:
        if key == FLAGS_BEFORE and not flags_at:
            lis.append(_flags(lang, path, root))
        if key == 'auctions':
            links = ''.join('<a href="%s"%s>%s</a>' % (h, _current(h, path), _t(names, lang)) for h, names in land)
            if number:
                links = '<a href="%s">%s</a>' % (href, _t(ALL_AUCTIONS, lang)) + links
            lis.append('<li><details%s><summary>%s%s</summary><div class="ua-sm-sub">%s</div></details></li>' % (
                ' open' if in_auctions else '', _num(number), _t(labels, lang), links))
        else:
            lis.append('<li><a href="%s"%s>%s%s</a></li>' % (href, _current(href, path), _num(number),
                                                         _t(labels, lang)))
        if key == flags_at:
            lis.append(_flags(lang, path, root))
    contacts = ''.join('<a%s href="%s"%s>%s</a>' % (
        {'call': ' class="ua-sm-call"', 'mail': ' class="ua-sm-mail"'}.get(cls, ''), _esc(href),
        ' target="_blank" rel="noopener noreferrer"' if href.startswith('https:') else '', _t(names, lang))
        for cls, href, names in CONTACTS)
    drawer = ('<dialog class="ua-sm-drawer" id="ua-sm-drawer"%s><div class="ua-sm-head">%s'
              '<button type="button" class="ua-sm-x"%s>%s</button></div>%s<ul class="ua-sm-list">%s</ul>'
              '<div class="ua-sm-foot">%s</div></dialog>') % (
        _aria(MENU, lang), _t(MENU, lang, 'b'), _aria(CLOSE, lang), _ICON['close'], login, ''.join(lis), contacts)
    button = ('<button type="button" class="ua-sm-btn" aria-haspopup="dialog" aria-controls="ua-sm-drawer" '
              'aria-expanded="false"%s>%s</button>') % (_aria(MENU, lang), _ICON['menu'])
    # ua-sm-br: on a wide brand header the line break before «Головна» / «Назад» and the cabinet button.
    return (START + '<div class="ua-sm">' + desk + '<i class="ua-sm-br" aria-hidden="true"></i>' + button + drawer
            + '</div>' + JS + (LOGIN_JS if cabinet else '') + END)


# Opens / closes the drawer (native <dialog>: Esc, focus and the backdrop come with it) and the computer drop-down.
# The drawer is moved to the end of <body> at start (out of the header: a tap on a drawer item must never reach the
# header under it — owner 2026-11-30, «Головна» opened the map on an iPhone); a link in it is not closed under the
# finger (the page changes anyway), only the login button closes it (the login window opens instead).
JS = ('<script>(function(){var b=document.querySelector(".ua-sm-btn"),d=document.getElementById("ua-sm-drawer");'
      'if(!b||!d||!d.showModal)return;document.body.appendChild(d);function x(){d.close()}'
      # The card / order headers open the home page on a click: clicks in the menu stay in the menu.
      'b.parentNode.addEventListener("click",function(e){e.stopPropagation()});'
      'b.addEventListener("click",function(){d.showModal();b.setAttribute("aria-expanded","true")});'
      'd.addEventListener("close",function(){b.setAttribute("aria-expanded","false")});'
      'd.querySelector(".ua-sm-x").addEventListener("click",x);'
      'd.addEventListener("click",function(e){if(e.target===d||e.target.closest("[data-ua-login]"))x()});'
      # A section of this very page (the home page's numbered sections): the drawer closes and the page scrolls to it.
      'document.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest(".ua-sm a[href*=\'#\'],'
      '.ua-sm-drawer a[href*=\'#\']");if(!a||a.pathname!==location.pathname)return;var t=document.getElementById('
      'a.hash.slice(1));if(!t)return;e.preventDefault();if(d.open)x();a.closest("details")&&a.closest(".ua-sm-dd")&&'
      'a.closest(".ua-sm-dd").removeAttribute("open");setTimeout(function(){t.scrollIntoView({behavior:"smooth",'
      'block:"start"});history.replaceState(null,"",a.hash)},0)});'
      'document.addEventListener("click",function(e){document.querySelectorAll(".ua-sm-dd[open]").forEach(function(o)'
      '{if(!o.contains(e.target))o.removeAttribute("open")})});'
      'document.addEventListener("keydown",function(e){if(e.key==="Escape")document.querySelectorAll(".ua-sm-dd[open]")'
      '.forEach(function(o){o.removeAttribute("open")})})})();</script>')

GOLD = '#efa938'
WIDE = 1200  # from this width the sections stand in a row; below it the ☰ drawer (the row does not fit)
CSS = (
    # MENU-SECTIONS-001: the section number (as on the home page) and room above a section opened from the menu.
    '.ua-sm-n{display:inline-grid;place-items:center;flex:none;width:24px;height:24px;margin-right:10px;'
    'border:1px solid rgba(239,169,56,.75);border-radius:50%;color:' + GOLD + ';font:700 13px/1 system-ui,sans-serif;'
    'font-style:normal}.ua-sm-n~span{margin-right:auto;text-align:left}[id^="razdil-"]{scroll-margin-top:16px}'
    # ☰ top right of the header (the headers are sticky or at the page top: no position is changed here).
    '.ua-sm{display:contents}'
    '.ua-sm-btn{position:absolute;top:12px;right:16px;z-index:5;display:grid;place-items:center;width:44px;height:44px;'
    'margin:0;padding:0;border:1px solid rgba(239,169,56,.75);border-radius:12px;background:#0a1728;color:' + GOLD + ';'
    'cursor:pointer}'
    '.ua-sm-row,.ua-sm-desk,.ua-sm-br{display:none!important}'
    # The card's «Поділитися» circle stands top right too: it moves left of ☰.
    '@media (max-width:%dpx){.v171_knopka{right:68px!important}}' % (WIDE - 1)
    + '@media (min-width:901px) and (max-width:%dpx){.header-main>.ua-sm .ua-sm-btn{position:static;order:6;'
    'margin-left:auto}}' % (WIDE - 1)
    + '.ua-sm-drawer{position:fixed;inset:0 0 0 auto;width:min(86vw,360px);max-width:none;height:100%;max-height:none;'
    'margin:0;padding:0;border:0;border-left:1px solid #263d59;background:#0a1728;color:#f5f7fb;'
    'font:15px/1.3 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif;overflow:auto}'
    '.ua-sm-drawer[open]{display:flex;flex-direction:column}'
    '.ua-sm-drawer::backdrop{background:rgba(3,8,15,.72)}'
    '.ua-sm-head{display:flex;align-items:center;justify-content:space-between;padding:10px 16px;'
    'border-bottom:1px solid #263d59}'
    '.ua-sm-head b{font-size:13px;letter-spacing:.12em;color:#a8b5c8;text-transform:uppercase}'
    '.ua-sm-x{display:grid;place-items:center;width:44px;height:44px;border:1px solid ' + GOLD + ';border-radius:12px;'
    'background:none;color:' + GOLD + ';cursor:pointer}'
    '.ua-sm-login{display:flex;align-items:center;justify-content:center;gap:8px;min-height:44px;margin:10px 16px 4px;'
    'border:1px solid ' + GOLD + ';border-radius:12px;color:' + GOLD + '!important;font-weight:700;font-size:16px;'
    'text-decoration:none!important}'
    # The cabinet's «Увійти» button (opens the one login window).
    '.ua-sm-enter{display:inline-flex;align-items:center;min-height:44px;margin:4px 16px 10px 0;padding:0 22px;'
    'border:1px solid ' + GOLD + ';border-radius:12px;background:none;color:' + GOLD + ';font-weight:700;font-size:16px;'
    'cursor:pointer}'
    '.ua-sm-list{list-style:none;margin:0;padding:6px 0;flex:1}'
    '.ua-sm-list>li>a:not(.ua-sm-flag),.ua-sm-list summary{display:flex;align-items:center;justify-content:space-between;min-height:44px;'
    'padding:0 18px;border-bottom:1px solid rgba(38,61,89,.6);color:#f5f7fb!important;font-size:17px;font-weight:600;'
    'text-decoration:none!important;cursor:pointer;list-style:none}'
    '.ua-sm-list summary::-webkit-details-marker{display:none}'
    '.ua-sm-list>li>a:not(.ua-sm-flag)::after{content:"\\203A";color:' + GOLD + '}'
    '.ua-sm-list summary::after{content:"\\2304";color:' + GOLD + '}'
    '.ua-sm-list details[open]>summary{background:#12243a}'
    '.ua-sm-list details[open]>summary::after{content:"\\2303"}'
    '.ua-sm-sub{background:#0e1d31}'
    '.ua-sm-sub a{display:flex;align-items:center;min-height:40px;padding:0 18px 0 34px;'
    'border-bottom:1px solid rgba(38,61,89,.6);color:#a8b5c8!important;font-size:16px;text-decoration:none!important}'
    '.ua-sm [aria-current="page"],.ua-sm-drawer [aria-current="page"]{color:' + GOLD + '!important}'
    '.ua-sm [aria-current="page"]>span::before,.ua-sm-drawer [aria-current="page"]>span::before{content:"";display:inline-block;width:7px;height:7px;margin:0 10px 2px 0;'
    'border-radius:50%;background:' + GOLD + '}'
    '.ua-sm-flags{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;padding:10px 12px;'
    'border-bottom:1px solid rgba(38,61,89,.6)}'
    '.ua-sm-flag{display:flex;flex-direction:column;align-items:center;gap:3px;min-height:64px;padding:6px 2px;'
    'border:1px solid #263d59;border-radius:10px;background:#0e1d31;color:#f5f7fb!important;text-decoration:none!important;'
    'text-align:center}'
    '.ua-sm-flag img{width:32px;height:21px;border-radius:3px;object-fit:cover}'
    '.ua-sm-flag b{font-size:12px;font-weight:700;line-height:1.1}'
    '.ua-sm-flag small{font-size:10px;line-height:1.1;color:#a8b5c8}'
    '.ua-sm-flag.ua-sm-on{border-color:rgba(239,169,56,.7)}'
    '.ua-sm-flag.ua-sm-on small{color:#5fd289;font-weight:700}'
    # The cabinet's compact header (owner 2026-11-30): logo, «← На сайт», ☰ on every width; nothing else of the site
    # header (contacts, «Головна / Назад», switch, the sections row).
    '.ua-cab-head .header-contacts,.ua-cab-head .ua-hnav,.ua-cab-head .lang-toggle,.ua-cab-head .ua-sm-row,'
    '.ua-cab-head .ua-sm-desk,.ua-cab-head .ua-sm-br{display:none!important}'
    '.ua-cab-head .header-main{display:flex!important;align-items:center;flex-wrap:nowrap!important;gap:10px;'
    'padding-right:72px!important}'
    '.ua-cab-head .ua-sm-btn{display:grid!important;position:absolute!important;top:50%!important;right:16px!important;'
    'margin:0!important;transform:translateY(-50%)}'
    '.ua-cab-back{display:inline-flex;align-items:center;min-height:36px;padding:0 12px;border:1px solid '
    'rgba(232,200,125,.6);border-radius:999px;color:#e8c87d!important;font-size:14px;font-weight:600;white-space:nowrap;'
    'text-decoration:none!important}'
    '.ua-sm-foot{display:grid;grid-template-columns:1fr 1fr;gap:6px;padding:10px 16px 14px;border-top:1px solid #263d59}'
    '.ua-sm-foot a{display:flex;align-items:center;justify-content:center;min-height:40px;border:1px solid #263d59;'
    'border-radius:12px;color:#f5f7fb!important;font-size:14px;font-weight:600;text-decoration:none!important}'
    '.ua-sm-foot .ua-sm-mail{grid-column:1/-1}'
    # The email in the card / order / terms header contacts (SITE-EMAIL-001, the terms page).
    '.svyaz .ua-mail{display:flex;align-items:center;justify-content:center;min-height:46px;margin-top:8px;'
    'border:1px solid #263d59;border-radius:12px;color:#f5f7fb!important;text-decoration:none!important;flex-basis:100%}'
    '.ua-sm-foot .ua-sm-call{grid-column:1/-1;border-color:' + GOLD + ';color:' + GOLD + '!important}'
    # Wide screen: the row and the cabinet button; the drop-down under «Аукціони онлайн»; no ☰.
    '@media (min-width:%dpx){' % WIDE
    + '.ua-sm-btn{display:none}'
    '.ua-sm-row{display:flex!important;align-items:center;gap:16px;margin-left:auto;font:600 14px/1.2 -apple-system,'
    'BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif;white-space:nowrap}'
    '.ua-sm-row>a,.ua-sm-row summary{padding:10px 0;color:#f5f7fb!important;text-decoration:none!important;cursor:pointer;'
    'list-style:none}'
    '.ua-sm-row summary::-webkit-details-marker{display:none}'
    '.ua-sm-row summary::after{content:" \\2304";color:' + GOLD + '}'
    '.ua-sm-dd{position:relative}'
    '.ua-sm-dd[open]>summary,.ua-sm-row summary.ua-sm-here{color:' + GOLD + '!important;box-shadow:inset 0 -2px 0 ' + GOLD
    + '}'
    '.ua-sm-dd[open]>summary::after{content:" \\2303"}'
    '.ua-sm-drop{position:absolute;top:calc(100% + 10px);left:-14px;z-index:20;min-width:220px;padding:8px;'
    'border:1px solid #263d59;border-radius:14px;background:#0a1728;box-shadow:0 24px 70px rgba(0,0,0,.45)}'
    '.ua-sm-drop::before{content:"";position:absolute;top:-8px;left:34px;width:14px;height:14px;background:#0a1728;'
    'border-left:1px solid #263d59;border-top:1px solid #263d59;transform:rotate(45deg)}'
    '.ua-sm-drop a{display:block;padding:12px 14px;border-radius:10px;color:#f5f7fb!important;font-weight:500;'
    'text-decoration:none!important}'
    '.ua-sm-drop a:hover{background:#12243a}'
    '.ua-sm-desk{display:flex!important;margin:0;padding:0 14px;min-height:40px;font-size:14px;white-space:nowrap}'
    # Brand headers (home, catalogue, auctions, landings): logo, sections, switch; on the next row «Головна» / «Назад»
    # left and the cabinet button right (all of it does not fit one row of the 1110 px header).
    '.header-main:has(>.ua-sm){flex-wrap:wrap;row-gap:10px}'
    '.header-main>.ua-sm .ua-sm-br{display:block!important;order:8;flex-basis:100%;height:0}'
    '.header-main>.ua-hnav{order:9}'
    '.header-main>.ua-sm .ua-sm-desk{order:10;margin-left:auto}'
    # Card / order / terms headers: the row and the cabinet button on the logo's row, right (left of «Поділитися»).
    '.shapka>.ua-sm{position:absolute;top:14px;right:16px;display:flex;align-items:center;gap:16px;height:41px}'
    '.shapka>.ua-sm .ua-sm-row{margin:0}.shapka>.ua-sm .ua-sm-desk{margin:0}'
    'body:has(.v171_knopka) .shapka>.ua-sm{right:76px}'
    '}'
)


def _lang(html):
    m = _LANG.search(html)
    lang = (m.group(1).lower() if m else 'uk')
    return 'uk' if lang not in _LANGS else lang


def _path(html):
    m = _CANONICAL.search(html)
    if not m:
        return ''
    href = m.group(1)
    at = href.find('/video/')
    path = href[at:] if at >= 0 else ''
    return '/video/index.html' if path == '/video/' else path.split('?')[0].split('#')[0]


def apply(html, root=None):
    """The menu written into the header (once, fresh); a page without a brand header and switch is unchanged."""
    if not isinstance(html, str):
        return html
    html = remove(html)
    header = _HEADER.search(html, max(html.find('<body'), 0))
    if header is None:
        return html
    nav = _OLD_NAV.search(html, header.start())
    anchor = _SWITCH.search(html, header.end()) or _SVYAZ.search(html, header.end())
    if anchor is None:
        return html
    if nav is not None and nav.end() <= anchor.start():
        html = html[:nav.start()] + html[nav.end():]
        anchor = _SWITCH.search(html, header.end()) or _SVYAZ.search(html, header.end())
    at = anchor.start()
    hnav = html.rfind(_HNAV_END, header.end(), at)
    if hnav >= 0 and html[hnav + len(_HNAV_END):at].strip() == '':
        at = hnav + len(_HNAV_END)
    path = _path(html)
    return html[:at] + render(_lang(html), path, root, html if path == HOME else None) + html[at:]


def remove(html):
    """The block taken out (the old .desktop-nav is not written back)."""
    if not isinstance(html, str):
        return html
    start = html.find(START)
    end = html.find(END, start) if start >= 0 else -1
    return html if end < 0 else html[:start] + html[end + len(END):]

"""The home page auctions block title (SEARCH-HOME-001 B, owner «Да» 2026-11-27; HOME-BLOCKS-002, owner 2026-11-30).

Only this: the inside of the auctions section (<section class="ua-kr-auc">, written by ua_korea_home) is its title
«Пошук авто на аукціонах світу» and one line under it. HOME-BLOCKS-002 (owner, step by step on photos): the counter
«Зараз на торгах» and the search form (countries with flags, make, model, year, price) are gone — the auction week
tile under it (korea_auction/country_tabs.py) now shows the counts over each country, the «Усі країни» choice and
«Знайти авто», so this block no longer repeats them. The section and its class stay, so the home sections frame
(ua_home_blocks) and the ticker under it stay as they are. Texts carry the site's data-uk/ru/ka twins.
"""
from html import escape

MARK = 'UA-SEARCH-HOME-V1'
OPEN = '<section class="ua-kr-auc">'
CLOSE = '</section>'
T = {
    'h2': ('Пошук авто на аукціонах світу', 'Поиск авто на аукционах мира', 'ავტომობილის ძიება მსოფლიოს აუქციონებზე'),
    'sub': ('Оберіть країну або шукайте одразу всюди — тисячі лотів на торгах щодня.',
            'Выберите страну или ищите сразу везде — тысячи лотов на торгах каждый день.',
            'აირჩიეთ ქვეყანა ან მოძებნეთ ყველგან — ათასობით ლოტი ყოველდღე.'),
}


def _attrs(texts, prefix='data'):
    return ' '.join('%s-%s="%s"' % (prefix, lang, escape(t, quote=True)) for lang, t in zip(('uk', 'ru', 'ka'), texts))


def _t(tag, texts, extra=''):
    return '<%s %s%s>%s</%s>' % (tag, _attrs(texts), extra, escape(texts[0]), tag)


def block():
    return ('<!--%s--><style>%s</style>' % (MARK, CSS) + _t('h2', T['h2']) + _t('p', T['sub'], ' class="sh-sub"')
            + '<!--/%s-->' % MARK)


def apply(html):
    """Home page HTML -> the same with the title inside the auctions section; an earlier version of this block is
    replaced (idempotent)."""
    if not isinstance(html, str) or html.count(OPEN) != 1:
        return html
    start, end = _inside(html)
    value = block()
    return html if html[start:end] == value else html[:start] + value + html[end:]


def _inside(html):
    start = html.index(OPEN) + len(OPEN)
    return start, html.index(CLOSE, start)


def remove(html, before):
    """The page with this block taken out: the auctions section gets back the inside it has in `before` (rollback of
    a page another writer rewrote since the install)."""
    if not isinstance(html, str) or '<!--%s-->' % MARK not in html or html.count(OPEN) != 1 or before.count(OPEN) != 1:
        return html
    start, end = _inside(html)
    old_start, old_end = _inside(before)
    return html[:start] + before[old_start:old_end] + html[end:]


CSS = (
    '.ua-kr-auc{padding:22px 16px 6px}'
    '.ua-kr-auc h2{color:#fff;font-size:clamp(24px,4vw,40px);line-height:1.15;margin:0 0 6px}'
    '.ua-kr-auc .sh-sub{color:#c9d3e0;margin:0;font-size:15px}'
    '@media(min-width:900px){.ua-kr-auc{padding:30px 40px 8px}}'
)

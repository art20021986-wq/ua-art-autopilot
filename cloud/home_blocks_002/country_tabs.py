"""Country switch on the home ticker's week tile (SEARCH-HOME-001, owner «Да» 2026-11-26 12:19 UTC).

HOME-BLOCKS-002 (owner 2026-11-30, step by step on photos): the tile also says how many cars are on the auctions now
(«Зараз на торгах: N авто») and, over each country button, that country's count; an «Усі країни» button first; at the
bottom «Знайти авто», which opens the chosen country's page. This replaces the separate counter and search form above
it (ua_search_home), which only repeated them. The counts come from the hourly summary (ua_auction_summary.py,
/video/auctions/summary.json) and are filled in by the tile's script; the tile itself stays a pure function.

Only this: wraps the Korea week (built by ticker.py, unchanged) in a tab panel and adds two more — America (Copart,
IAAI: auctions Monday to Friday, US Eastern dates) and Japan (coming soon). WAI-ARIA tabs pattern
(https://www.w3.org/WAI/ARIA/apg/patterns/tabs/); scoped CSS and a small script. The tile clocks are the ticker's own
(data-kt-tz is updated by the ticker script). Pure function of its inputs: no network, no site access.
"""
from datetime import datetime, timedelta
from html import escape
from zoneinfo import ZoneInfo

DAYS = 7
US_HOUSES = ('Copart', 'IAAI')
US_ZONE = 'America/New_York'
WEEKDAYS = (('Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Нд'), ('Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'),
            ('ორშ', 'სამ', 'ოთხ', 'ხუთ', 'პარ', 'შაბ', 'კვი'))
T = {
    'now': ('● Зараз на торгах:', '● Сейчас на торгах:', '● ახლა ვაჭრობაზეა:'),
    'cars': ('авто', 'авто', 'ავტო'),
    'all': ('🌍 Усі країни', '🌍 Все страны', '🌍 ყველა ქვეყანა'),
    'find': ('🔍 Знайти авто', '🔍 Найти авто', '🔍 ავტომობილის ძიება'),
    'korea': ('🇰🇷 Корея', '🇰🇷 Корея', '🇰🇷 კორეა'),
    'usa': ('🇺🇸 Америка', '🇺🇸 Америка', '🇺🇸 ამერიკა'),
    'japan': ('🇯🇵 Японія', '🇯🇵 Япония', '🇯🇵 იაპონია'),
    'tz_usa': ('США (Нью-Йорк)', 'США (Нью-Йорк)', 'აშშ (ნიუ-იორკი)'),
    'tz_kyiv': ('Київ', 'Киев', 'კიევი'),
    'today': ('Сьогодні, {d}', 'Сегодня, {d}', 'დღეს, {d}'),
    'trade': ('Торги', 'Торги', 'ვაჭრობა'),
    'dayoff': ('Вихідний', 'Выходной', 'დასვენების დღე'),
    'japan_soon': ('Аукціони Японії — незабаром', 'Аукционы Японии — скоро', 'იაპონიის აუქციონები — მალე'),
}


def _span(texts):
    uk, ru, ka = texts
    return '<span data-uk="%s" data-ru="%s" data-ka="%s">%s</span>' % (escape(uk), escape(ru), escape(ka), escape(uk))


def _day(at):
    return tuple('%s, %s' % (names[at.weekday()], at.strftime('%d.%m')) for names in WEEKDAYS)


def us_week(now):
    """[(date, trading)] for today and the next DAYS - 1 days, US Eastern dates; trading Monday to Friday."""
    start = now.astimezone(ZoneInfo(US_ZONE)).date()
    return [(start + timedelta(days=n), (start + timedelta(days=n)).weekday() < 5) for n in range(DAYS)]


def _us_panel(now):
    rows = []
    for n, (date, trading) in enumerate(us_week(now)):
        day = _day(date)
        label = _span(tuple(t.format(d=d) for t, d in zip(T['today'], day))) if n == 0 else _span(day)
        houses = ('<span class="kt-houses">%s</span>' % ''.join('<span>%s</span>' % h for h in US_HOUSES)
                  if trading else '')
        rows.append('<span class="kt-wd kt-wd-%s"><span class="kt-day">%s</span><span class="kt-num">%s</span>%s</span>'
                    % ('cars' if trading else 'dayoff', label, _span(T['trade' if trading else 'dayoff']), houses))
    clocks = '<span class="kt-time">%s <b data-kt-tz="%s">--:--</b> · %s <b data-kt-tz="Europe/Kyiv">--:--</b></span>' % (
        _span(T['tz_usa']), US_ZONE, _span(T['tz_kyiv']))
    return clocks + ''.join(rows)


# HOME-BLOCKS-002: where «Знайти авто» goes for the chosen country (as the former search form: all countries — Korea)
PAGES = {'all': 'korea.html#lots', 'korea': 'korea.html#lots', 'usa': 'usa.html', 'japan': 'japan.html#lots'}
COUNTRIES = ('korea', 'usa', 'japan')
SELECTED = 'korea'


def _count(key):
    """A country's (or all countries') car count, filled in by the script from the hourly summary."""
    return '<b class="kt-cty-n" data-kt-n="%s">&nbsp;</b>' % key


def _all_panel():
    """«Усі країни»: each country with its count and a link to its page."""
    return ''.join('<a class="kt-wd kt-all-row" href="%s"><span class="kt-day">%s</span><span class="kt-num">%s %s</span>'
                   '</a>' % (PAGES[key], _span(T[key]), _count(key), _span(T['cars'])) for key in COUNTRIES)


def wrap(korea, now, japan=None):
    """Korea week tile inner HTML -> the same tile with the cars on the auctions now, the country tabs (all countries,
    Korea selected, America, Japan) with their counts and «Знайти авто». JAPAN-LHD-001: `japan`, the Japan tab's inner
    HTML (ticker.py: the Japan week, left-hand drive only); without it «Аукціони Японії — незабаром»."""
    panels = (('all', _all_panel()), ('korea', korea), ('usa', _us_panel(now)),
              ('japan', japan or '<span class="kt-count">%s</span>' % _span(T['japan_soon'])))
    tabs = ''.join('<button type="button" role="tab" id="kt-tab-%s" aria-controls="kt-panel-%s" aria-selected="%s"'
                   ' tabindex="%s" data-kt-page="%s">%s%s</button>'
                   % (key, key, 'true' if key == SELECTED else 'false', '0' if key == SELECTED else '-1', PAGES[key],
                      _count(key), _span(T[key])) for key, _ in panels)
    bodies = ''.join('<div role="tabpanel" id="kt-panel-%s" aria-labelledby="kt-tab-%s"%s>%s</div>'
                     % (key, key, '' if key == SELECTED else ' hidden', body) for key, body in panels)
    now_line = '<span class="kt-now">%s %s %s</span>' % (_span(T['now']), _count('total'), _span(T['cars']))
    find = '<a class="kt-find" href="%s">%s</a>' % (PAGES[SELECTED], _span(T['find']))
    return ('<style>%s</style>%s<div class="kt-cty" role="tablist">%s</div>%s%s<script>%s</script>'
            % (CSS, now_line, tabs, bodies, find, JS))


CSS = ('.kt-now{display:block;font-size:15px;font-weight:800}'
       '.kt-cty{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin:6px 0}'
       '.kt-cty button{display:flex;flex-direction:column;align-items:center;gap:2px;padding:6px 2px;border-radius:10px;'
       'border:1.5px solid rgba(11,21,36,.35);background:rgba(255,255,255,.25);color:#0B1524;font:800 13px/1.15 inherit;'
       'cursor:pointer}'
       '.kt-cty-n{display:block;min-height:1.15em;font-size:15px}.kt-now .kt-cty-n{display:inline;font-size:inherit}'
       '.kt-all-row{color:inherit;text-decoration:none}'
       '.kt-find{display:block;margin-top:10px;padding:12px;border-radius:12px;text-align:center;font-weight:800;'
       'font-size:17px;color:#1a1000;text-decoration:none;background:linear-gradient(90deg,#ffc83d,#ff9f1a)}'
       '.kt-cty button[aria-selected=true]{background:#0B1524;color:#ffd200;border-color:#0B1524}'
       '.kt-cty button:focus-visible{outline:2px solid #0B1524;outline-offset:2px}')
SUMMARY = '/video/auctions/summary.json'
JS = ("(function(){[].forEach.call(document.querySelectorAll('.korea-ticker .kt-cty'),function(list){"
      "var tabs=[].slice.call(list.querySelectorAll('[role=tab]')),box=list.parentNode,find=box.querySelector('.kt-find');"
      "function pick(t){tabs.forEach(function(x){var on=x===t;x.setAttribute('aria-selected',on);"
      "x.tabIndex=on?0:-1;document.getElementById(x.getAttribute('aria-controls')).hidden=!on;});"
      "if(find)find.href=t.getAttribute('data-kt-page');}"
      # the counts from the hourly summary; thousands with a narrow space (as the rest of the site)
      "fetch('" + SUMMARY + "',{cache:'no-cache'}).then(function(r){return r.ok?r.json():null;}).then(function(d){"
      "if(!d||!d.countries)return;var n={total:d.total||0,all:d.total||0};"
      "Object.keys(d.countries).forEach(function(c){n[c]=d.countries[c].total||0;});"
      "[].forEach.call(box.querySelectorAll('[data-kt-n]'),function(e){var v=n[e.getAttribute('data-kt-n')];"
      "e.textContent=v?String(v).replace(/\\B(?=(\\d{3})+(?!\\d))/g,'\\u00a0'):'\\u2014';});}).catch(function(){});"
      "tabs.forEach(function(t,i){t.addEventListener('click',function(){pick(t);});"
      "t.addEventListener('keydown',function(e){var d=e.key==='ArrowRight'?1:e.key==='ArrowLeft'?-1:0;"
      "if(d){e.preventDefault();var n=tabs[(i+d+tabs.length)%tabs.length];pick(n);n.focus();}});});});})();")

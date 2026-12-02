"""The home page sections (HOME-BLOCKS-002, owner 2026-11-29; replaces HOME-BLOCKS-001).

Owner: split the home page so people see at once what is the auctions and what is the car to order; more space between
the blocks; the photo of our Kia belongs to our cars, so in its place a strip of our cars turning by itself; on a
computer the yellow auction schedule is too big — the photos are what matters. Mockups: cloud/home_blocks_002/mockups
(A3 phone and computer, P3 computer schedule).

apply(html), home page only (the auctions section .ua-kr-auc):
  1. one style block in <head> (instead of HOME-BLOCKS-001's): each section a panel of its own colour (auctions green,
     order gold, our cars blue), 72 px between sections on a phone, 110 px on a computer; on a computer the auction
     week tile is one thin dark row and the strip photos are larger; room kept for the strips so nothing jumps;
  2. a heading over each section, number + title + one line (uk/ru/ka like the rest of the page): «Онлайн-аукціони»,
     «Авто під замовлення» (the page's H1, moved from inside the order panel, without «· Україна та Грузія»),
     «Наші авто в наявності та в дорозі»; the small caps captions that repeated them are hidden;
  3. the photo of our car (UA-HOME-PHOTO-V1, written by ua_korea_home) gives way to the strip of our cars: a slot filled
     from /video/home/own.html (ua_own_strip.py, hourly), as the auction strip slot is filled; no file or an empty
     one — the slot hides itself.
remove(html, before) takes all of it back on a page another writer rewrote since the install, with the parts it moved
from the pre-install copy. Any other page is returned unchanged.
"""
import ua_head_block

MARK = 'UA-HOME-BLOCKS-V2'
OLD_MARK = 'UA-HOME-BLOCKS-V1'
HOME = 'class="ua-kr-auc"'
AUCTIONS = '<section class="ua-kr-auc">'
HERO = '<section class="hero ua-order-first">'
STAGES = '<section id="stages"'
H1_START = '<h1 class="eyebrow"'
PHOTO = '<!--UA-HOME-PHOTO-V1-->'
PHOTO_END = '<!--/UA-HOME-PHOTO-V1-->'
OPEN, CLOSE = '<!--UA-HOME-SECTION-V2-->', '<!--/UA-HOME-SECTION-V2-->'
STRIP_SRC = '/video/home/own.html'


def _t(tag, uk, ru, ka, attrs=''):
    return '<%s%s data-uk="%s" data-ru="%s" data-ka="%s">%s</%s>' % (tag, attrs, uk, ru, ka, uk, tag)


def _head(kind, number, title, line):
    """A section heading; its id is the anchor for the site menu (razdil-<kind>)."""
    return (OPEN + '<div class="hb-head hb-%s" id="razdil-%s"><span class="hb-n" aria-hidden="true">%s</span>%s%s</div>'
            % (kind, kind, number, title, line) + CLOSE)


HEAD_AUC = _head('auc', 1, _t('h2', 'Онлайн-аукціони', 'Онлайн-аукционы', 'ონლაინ აუქციონები'), _t(
    'p', 'Лоти Кореї, Японії та США на торгах щодня — обираєте авто, ми купуємо його для вас.',
    'Лоты Кореи, Японии и США на торгах ежедневно — выбираете авто, мы покупаем его для вас.',
    'კორეის, იაპონიისა და აშშ-ის ლოტები ყოველდღე იყიდება — თქვენ ირჩევთ ავტომობილს, ჩვენ ვყიდულობთ მას თქვენთვის.'))
HEAD_ORD = _head('ord', 2, _t('h1', 'Авто під замовлення', 'Авто под заказ', 'ავტომობილი შეკვეთით'), _t(
    'p', 'Підберемо та привеземо авто з 8 країн під ключ.', 'Подберём и привезём авто из 8 стран под ключ.',
    'შევარჩევთ და ჩამოვიყვანთ ავტომობილს 8 ქვეყნიდან სრული მომსახურებით.'))
HEAD_OWN = _head('own', 3, _t('h2', 'Наші авто в наявності та в дорозі', 'Наши авто в наличии и в пути',
                              'ჩვენი ავტომობილები ადგილზე და გზაში'), _t(
    'p', 'Вже куплені нами — можна оглянути в Києві або забронювати в дорозі.',
    'Уже купленные нами — можно осмотреть в Киеве или забронировать в пути.',
    'უკვე ჩვენ მიერ შეძენილი — შეგიძლიათ ნახოთ კიევში ან დაჯავშნოთ გზაში.'))
# HOME-BLOCKS-002, owner 2026-11-30 (steps 9-13): the lower blocks as sections 4-6 too
FIN = 'id="kredyt-lizynh"'
HOW = '<section class="ua-how section-frame"'
REV = 'id="vidguky"'
CC = '<div class="ua-cc"'
HEAD_FIN = _head('fin', 4, _t('h2', 'Кредит і лізинг', 'Кредит и лизинг', 'კრედიტი და ლიზინგი'), _t(
    'p', 'Купуйте авто в кредит або лізинг — на авто в дорозі та під замовлення.',
    'Покупайте авто в кредит или лизинг — на авто в пути и под заказ.',
    'შეიძინეთ ავტომობილი კრედიტით ან ლიზინგით — გზაში მყოფი და შეკვეთით ავტომობილებისთვის.'))
HEAD_HOW = _head('how', 5, _t('h2', '5 кроків до вашого авто', '5 шагов к вашему авто', '5 ნაბიჯი თქვენი ავტომობილისკენ'), _t(
    'p', 'Оберіть країну — умови, ціна послуги та кроки саме для неї.',
    'Выберите страну — условия, цена услуги и шаги именно для неё.',
    'აირჩიეთ ქვეყანა — პირობები, მომსახურების ფასი და ნაბიჯები სწორედ მისთვის.'))
HEAD_REV = _head('rev', 6, _t('h2', 'Відгуки та історія продажів', 'Отзывы и история продаж',
                              'შეფასებები და გაყიდვების ისტორია'), _t(
    'p', 'Перевірте нас на AUTO.RIA — відгуки покупців і всі продані авто.',
    'Проверьте нас на AUTO.RIA — отзывы покупателей и все проданные авто.',
    'შეგვამოწმეთ AUTO.RIA-ზე — მყიდველების შეფასებები და ყველა გაყიდული ავტომობილი.'))
# Terms by country under the country buttons of «5 кроків» — the figures only from cloud/terms_by_country.md (owner
# 2026-11-30: «fix them and stick to them»); a country without figures there gets no card
RULE = ('авто до 15 000 $; дорожче — +100 $ за кожні наступні 10 000 $',
        'авто до 15 000 $; дороже — +100 $ за каждые следующие 10 000 $',
        'ავტომობილი 15 000 $-მდე; უფრო ძვირი — +100 $ ყოველ მომდევნო 10 000 $-ზე')
TERMS = {
    'korea': (('Так', 'Да', 'დიახ'), ('600 $',) * 3, RULE, ('1 000 $',) * 3, None,
              ('до 4 міс.', 'до 4 мес.', '4 თვემდე'), None),
    'japan': (('Так', 'Да', 'დიახ'), ('1 000 $',) * 3, RULE, ('1 000 $',) * 3, None,
              ('≈ 6 міс.', '≈ 6 мес.', '≈ 6 თვე'),
              ('купівля → відправка 1 міс., пором 2 міс., Грузія 1 міс., до України 3 тиж.',
               'покупка → отправка 1 мес., паром 2 мес., Грузия 1 мес., до Украины 3 нед.',
               'შეძენა → გაგზავნა 1 თვე, ბორანი 2 თვე, საქართველო 1 თვე, უკრაინამდე 3 კვირა')),
}
LABELS = (('📄 Договір', '📄 Договор', '📄 ხელშეკრულება'), ('💼 Послуга супроводу', '💼 Услуга сопровождения',
          '💼 თანხლების მომსახურება'), ('💳 Передоплата', '💳 Предоплата', '💳 წინასწარი გადახდა'),
          ('⏱ Термін доставки', '⏱ Срок доставки', '⏱ მიწოდების ვადა'))


def _cell(label, value, note=None, cls=''):
    """Label, value and note apart by a space: the styles set them as lines, and without the styles (a browser that
    has not applied them, a reader mode, a translator) they still read as words, not glued together."""
    return '<div>%s</div>' % ' '.join([_t('small', *label), _t('b', *value, attrs=cls)]
                                      + ([_t('em', *note)] if note else []))


def _terms(country):
    deal, fee, fee_note, pay, pay_note, term, term_note = TERMS[country]
    return ('<div class="hb-terms" data-hb-terms="%s"%s>%s%s%s%s</div>' % (
        country, '' if country == 'korea' else ' hidden', _cell(LABELS[0], deal, cls=' class="hb-yes"'),
        _cell(LABELS[1], fee, fee_note), _cell(LABELS[2], pay, pay_note), _cell(LABELS[3], term, term_note)))


TERMS_JS = ("<script>document.addEventListener('click',function(e){var b=e.target.closest&&"
            "e.target.closest('.ua-cc [data-ua-country]');if(!b)return;var c=b.getAttribute('data-ua-country');"
            "document.querySelectorAll('[data-hb-terms]').forEach(function(n){n.hidden=n.getAttribute('data-hb-terms')!==c;});"
            "});"
            # owner 2026-12-01: a country chosen in «Онлайн-аукціони» (the week tile tabs, korea_auction/country_tabs)
            # chooses the same country in «5 кроків», so the steps and terms under it are that country's
            "document.addEventListener('click',function(e){var t=e.target.closest&&"
            "e.target.closest('#ua-korea-ticker [role=tab]');if(!t)return;"
            "var b=document.querySelector('.ua-cc [data-ua-country=\"'+(t.id||'').replace('kt-tab-','')+'\"]');"
            "if(b&&b.getAttribute('aria-pressed')!=='true')b.click();});</script>")
TERMS_BLOCK = OPEN + ''.join(_terms(c) for c in TERMS) + TERMS_JS + CLOSE
CTA = '</div><a class="outline-cta"'
STAGE_STEP_MS, STAGE_PAUSE_MS = 4000, 8000  # the stage strip turns slowly; a touch pauses it
STAGE_JS = (
    "<script>(function(){var t=document.querySelector('#stages .stage-list');if(!t)return;var hold=0;"
    "function w(){var c=t.children[0];return c?c.getBoundingClientRect().width+10:300;}"
    "['pointerdown','wheel','touchstart','mouseenter','focusin'].forEach(function(e){t.addEventListener(e,function(){"
    "hold=Date.now()+" + str(STAGE_PAUSE_MS) + ";},{passive:true});});"
    "if(window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches)return;"
    "setInterval(function(){if(document.hidden||Date.now()<hold)return;"
    "if(t.scrollLeft+t.clientWidth>=t.scrollWidth-4){t.scrollTo({left:0,behavior:'smooth'});}"
    "else{t.scrollBy({left:w(),behavior:'smooth'});}}," + str(STAGE_STEP_MS) + ");})();</script>")
STRIP = (OPEN + STAGE_JS + '<div id="ua-own-strip"></div><script>(function(){var s=document.getElementById(\'ua-own-strip\');'
         'fetch(\'' + STRIP_SRC + '\',{cache:\'no-cache\'}).then(function(r){return r.ok?r.text():\'\';})'
         '.then(function(h){if(!h){s.hidden=true;return;}var t=document.createElement(\'template\');t.innerHTML=h;'
         't.content.querySelectorAll(\'script\').forEach(function(o){var n=document.createElement(\'script\');'
         'n.textContent=o.textContent;o.replaceWith(n);});s.appendChild(t.content);})'
         '.catch(function(){s.hidden=true;});})();</script>' + CLOSE)

FRAME = 'border:1px solid %s;border-radius:22px;box-shadow:0 18px 44px rgba(0,0,0,.34)'
GREEN, GOLD, BLUE = 'rgba(61,220,132,.55)', 'rgba(232,200,125,.7)', 'rgba(143,179,255,.55)'
K = '#ua-korea-ticker '
STYLE = (
    '<style id="ua-home-blocks">'
    # section headings: number, title, one line; the gap between sections is the largest gap on the page
    '.hb-head{margin:72px 12px 14px;padding:0 4px 0 14px;border-left:4px solid}'
    '.hb-head.hb-auc{margin-top:22px}'
    '.hb-n{display:inline-flex;width:30px;height:30px;margin-right:10px;border-radius:50%;align-items:center;'
    'justify-content:center;font-weight:700;font-size:15px;line-height:1;vertical-align:middle}'
    '.hb-head h1,.hb-head h2{display:inline;margin:0;font-size:25px;line-height:1.2;font-weight:800;color:#fff;'
    'letter-spacing:0;text-transform:none;vertical-align:middle}'
    '.hb-head p{margin:8px 0 0;font-size:15px;line-height:1.45;color:#b9c6d8}'
    '.hb-auc{border-color:#3ddc84}.hb-auc .hb-n{background:#3ddc84;color:#06210f}'
    '.hb-ord{border-color:#e8c87d}.hb-ord .hb-n{background:#e8c87d;color:#2a1a00}'
    '.hb-own{border-color:#8fb3ff}.hb-own .hb-n{background:#8fb3ff;color:#0a1a3a}'
    # the captions the headings replace
    '#stages .section-kicker{display:none}'
    # panels: auctions (search + its strip), the order, our cars (strip + stages), each in its own colour
    '.ua-kr-auc,.hero.ua-order-first,#stages{position:relative;margin:0 12px}'
    '.ua-kr-auc{' + FRAME % GREEN + ';border-bottom:0;border-radius:22px 22px 0 0;box-shadow:none;'
    'background:linear-gradient(160deg,#06281a,#081a24 55%)}'
    '#ua-korea-ticker{margin:0 12px;' + FRAME % GREEN + ';border-top:0;border-radius:0 0 22px 22px;overflow:hidden}'
    '.hero.ua-order-first{display:block;overflow:visible;' + FRAME % GOLD + ';'
    'background:linear-gradient(160deg,#2a1c05,#0f1828 60%)}.hero.ua-order-first .ua-order-shade{display:none}'
    '.hero.ua-order-first .ua-order-copy{max-width:none;width:auto}'
    '#stages{padding:14px 12px 16px;' + FRAME % BLUE + ';background:linear-gradient(180deg,#0e1f45,#0a1626 60%)}'
    # the owner's stage photos as a strip that turns slowly by itself (a finger moves it faster), owner 2026-11-30
    '#stages .section-heading{display:none}'
    '#stages .stage-list{display:flex;gap:10px;overflow-x:auto;scroll-snap-type:x mandatory;scrollbar-width:none;'
    'grid-template-columns:none;padding:0}#stages .stage-list::-webkit-scrollbar{display:none}'
    '#stages .stage-list .stage-card{flex:0 0 88%;scroll-snap-align:start;margin:0;min-height:136px!important}'
    # under it the strip of our cars: where each car is, large on its photo; the country small on the right
    '#ua-own-strip{margin:12px -12px 0;min-height:calc(80.6vw + 84px)}#ua-own-strip[hidden]{display:none}'
    # the strips turn by themselves and go by a finger: no back/forward arrows (owner 2026-12-02); our cars as tall
    # as the auction cards, the extra height to the photo
    '#ua-korea-ticker .kt-arrow{display:none}'
    '#ua-own-strip .korea-ticker .kt-item img{aspect-ratio:16/15}'
    '#ua-own-strip .korea-ticker{padding:0;background:transparent}#ua-own-strip .kt-own{background:#13233a}'
    '#ua-own-strip .kt-star{display:none}'
    '#ua-own-strip .kt-flag{left:auto;right:14px;padding:2px 8px 2px 6px;font-size:11px}'
    '#ua-own-strip .kt-where{position:absolute;top:14px;left:14px;z-index:2;padding:6px 12px;border-radius:10px;'
    'font-weight:800;font-size:15px;line-height:1.1;color:#fff;box-shadow:0 2px 8px rgba(0,0,0,.4)}'
    '.kt-where-kiev{background:#1f9d55}.kt-where-georgia{background:#c0392b}.kt-where-sea{background:#1e6fd9}'
    '.kt-where-korea{background:#8e44ad}'
    '#stages .outline-cta{margin-top:12px}'
    # the score legend tile (yellow, as large as a car card) goes to the end of the auction strip, small and dark:
    # the cars and their photos come first (owner 2026-11-30); it keeps a card's width on a phone and at least half a
    # card on a computer, so the strip's step (the first child's width) still moves one card on
    + K + '.kt-track>.kt-lead{order:1;background:#13233a;color:#c9d3e0;border:1px solid rgba(255,210,0,.35);'
    'padding:10px 12px;gap:6px}'
    + K + '.kt-track>.kt-end{order:2}'
    + K + '.kt-track>.kt-lead .kt-legend-h{font-size:13px;color:#ffd200}'
    + K + '.kt-track>.kt-lead .kt-legend{font-size:11px;gap:10px}'
    + K + '.kt-track>.kt-lead .kt-legend b{font-size:11.5px;color:#ffd200}'
    # the auction week (yellow, half a phone screen above the first car) as a small dark list: day and car count;
    # the auction names stay on the country pages (owner 2026-11-30: «the plaque must be small, the photos large»)
    + K + '.kt-week{background:#13233a;color:#e9eef6;border:1px solid rgba(255,210,0,.35);padding:8px 12px;gap:4px}'
    + K + '.kt-week .kt-houses{display:none}'
    + K + '.kt-week .kt-now{color:#3ddc84}'
    + K + '.kt-week .kt-cty button{min-height:0;padding:6px 2px;font-size:12px;background:transparent;color:#e9eef6;'
    'border:1px solid rgba(255,210,0,.35)}'
    + K + '.kt-week .kt-cty-n{color:#ffd200}'
    + K + '.kt-week .kt-cty button[aria-selected=true]{background:#ffd200;color:#0B1524}'
    + K + '.kt-week .kt-cty button[aria-selected=true] .kt-cty-n{color:#0B1524}'
    + K + '.kt-week .kt-time{padding-bottom:2px;font-size:12px;color:#c9d3e0}'
    + K + '.kt-week .kt-wd{padding:3px 0;font-size:13px;color:#c9d3e0;border-top:1px solid rgba(255,255,255,.08)}'
    + K + '.kt-week .kt-wd .kt-num b{font-size:15px;color:#ffd200}'
    'html body #ua-korea-ticker,html body #ua-korea-ticker:empty{min-height:calc(64.5vw + 540px)}'
    '@media (min-width:601px){html body #ua-korea-ticker,html body #ua-korea-ticker:empty{min-height:586px}}'
    # sections 4-6 (owner 2026-11-30, steps 9-13): credit purple, steps teal, reviews orange; the captions they replace
    '.hb-fin{border-color:#b18cff}.hb-fin .hb-n{background:#b18cff;color:#1d0b3a}'
    '.hb-how{border-color:#4fd1c5}.hb-how .hb-n{background:#4fd1c5;color:#06201d}'
    '.hb-rev{border-color:#ffb020}.hb-rev .hb-n{background:#ffb020;color:#2a1a00}'
    '#kredyt-lizynh>.section-kicker,#kredyt-lizynh #ua-fin-h,.ua-how>.section-kicker,.ua-how>h2,'
    '#vidguky>.section-kicker,#vidguky>h2{display:none}'
    '#kredyt-lizynh,.ua-how,#vidguky{margin:0 12px;padding:16px 12px}'
    '#kredyt-lizynh{' + FRAME % 'rgba(177,140,255,.6)' + ';background:linear-gradient(160deg,#1d1238,#0f1828 60%)}'
    '#kredyt-lizynh .ua-fin-grid{margin-top:0}'
    '.ua-how{' + FRAME % 'rgba(79,209,197,.6)' + ';background:linear-gradient(160deg,#08282a,#0f1828 60%)}'
    '#vidguky{' + FRAME % 'rgba(255,176,32,.6)' + ';background:linear-gradient(160deg,#2a1d05,#0f1828 60%)}'
    '#vidguky .ua-reviews-lead{margin-top:0}'
    # «5 кроків»: the country buttons as flag tiles (the page's own buttons and switch), the terms card under them
    '.ua-how .ua-cc{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:0 0 12px}'
    '.ua-how .ua-cc button{display:flex;flex-direction:column;align-items:center;gap:4px;padding:8px 2px;margin:0;'
    'border-radius:12px;border:1px solid rgba(79,209,197,.4);background:#0f1b2d;color:#e9eef6;font-size:13px;'
    'font-weight:600;line-height:1.1}'
    '.ua-how .ua-cc button::before{content:"";width:36px;height:24px;border-radius:3px;background:center/cover no-repeat}'
    + ''.join('.ua-how .ua-cc [data-ua-country=%s]::before{background-image:url(/video/order/flags/%s.svg)}' % (c, c)
              for c in ('korea', 'japan', 'usa', 'europe', 'china', 'canada', 'uae', 'georgia')) +
    '.ua-how .ua-cc button[aria-pressed=true]{border-color:#4fd1c5;background:#103c3a;box-shadow:0 0 0 1px #4fd1c5 inset}'
    '.hb-terms{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:0 0 14px}.hb-terms[hidden]{display:none}'
    '.hb-terms>div{padding:10px;border-radius:12px;background:#13233a;border:1px solid rgba(255,255,255,.08)}'
    '.hb-terms small{display:block;color:#9fb0c4;font-size:12px;font-weight:600;line-height:1.2}'
    '.hb-terms b{display:block;margin-top:4px;color:#fff;font-size:17px;font-weight:800;line-height:1.2}'
    '.hb-terms b.hb-yes{color:#3ddc84}'
    '.hb-terms em{display:block;margin-top:4px;color:#ffd200;font-size:12px;font-weight:600;line-height:1.3;'
    'font-style:normal}'
    # the bottom block (owner 2026-11-30): the owner's signature on top, the social buttons with their names, address
    '.site-footer{display:flex;flex-direction:column;align-items:center;gap:14px;margin:72px 12px 24px;'
    'padding:24px 16px;' + FRAME % 'rgba(232,200,125,.55)' + ';background:linear-gradient(160deg,#1f1706,#0b1524 60%);'
    'text-align:center}'
    '.site-footer .signature{order:-2;font-size:24px;margin:4px 0 2px}'
    '.site-footer .ua-social{order:-1;display:grid;grid-template-columns:1fr 1fr;gap:10px;width:100%}'
    '.site-footer .ua-social a{display:flex;align-items:center;justify-content:center;gap:8px;width:auto;height:auto;'
    'padding:12px;border-radius:14px;background:#13233a;border:1px solid rgba(255,255,255,.12);color:#fff;'
    'text-decoration:none;font-size:15px;font-weight:700;line-height:1}'
    '.site-footer .ua-social a::after{content:attr(title)}.site-footer .ua-social svg{width:22px;height:22px}'
    '.site-footer .footer-meta{display:flex;flex-direction:column;gap:4px;color:#9fb0c4;font-size:13px}'
    '@media (min-width:601px){#ua-own-strip{min-height:200px}}'
    '@media (min-width:900px){'
    '.hb-head{margin:110px 40px 18px}.hb-head.hb-auc{margin-top:30px}'
    '.hb-head h1,.hb-head h2{font-size:34px}.hb-head p{font-size:17px}'
    '.ua-kr-auc,.hero.ua-order-first,#stages,' + K.strip() + '{margin:0 40px}'
    '#stages{padding:24px 34px 28px}#stages .stage-card{flex-basis:calc(50% - 5px)}'
    '#kredyt-lizynh,.ua-how,#vidguky{margin:0 40px;padding:24px 34px}'
    '.ua-how .ua-cc{grid-template-columns:repeat(8,1fr)}.hb-terms{grid-template-columns:repeat(4,1fr)}'
    '.site-footer{margin:110px 40px 30px}.site-footer .ua-social{grid-template-columns:repeat(4,1fr);max-width:720px}'
    '#ua-own-strip{margin:16px 0 0;min-height:433px}'
    # the auction week as one thin dark row: country buttons, then seven days with the car count
    'html body #ua-korea-ticker,html body #ua-korea-ticker:empty{min-height:646px}'
    # first row: cars on the auctions now and the four country buttons with counts; then the week; then «Знайти авто»
    + K + '.kt-week{max-width:none;margin:0 56px 16px;padding:10px 14px;display:flex;flex-flow:row wrap;'
    'align-items:center;gap:8px 14px}'
    + K + '.kt-week .kt-time,' + K + '.kt-week .kt-jp-only{display:none}'
    + K + '.kt-week .kt-cty{grid-template-columns:repeat(4,110px);margin:0}'
    + K + '.kt-week>[role=tabpanel]:not([hidden]){flex:1 0 100%;display:flex;align-items:center;min-width:0;'
    'border-top:1px solid rgba(255,255,255,.1);padding-top:6px}'
    + K + '.kt-week .kt-find{flex:1 0 100%;margin:2px 0 0}'
    + K + '.kt-week .kt-wd{display:flex;flex-direction:column;align-items:center;flex:1;border:0;'
    'border-left:1px solid rgba(255,255,255,.12);padding:0 6px;font-size:12px;font-weight:600;line-height:1.2}'
    + K + '.kt-week .kt-wd .kt-num{text-align:center;font-size:11px}'
    # the photos are what matters: larger strip photos on a computer (both strips)
    # cards as on the big car sites: the photo on top, the description under it, three cars in a row, no empty space
    # (owner 2026-11-30); the score tile at the end is a card's width, so the strip still steps one car
    '#ua-korea-ticker .kt-item,#ua-own-strip .kt-item{flex-direction:column;align-items:stretch;width:360px;'
    'padding:8px;box-sizing:border-box}'
    '#ua-korea-ticker .korea-ticker .kt-item img,#ua-own-strip .korea-ticker .kt-item img'
    '{width:100%!important;height:auto!important;aspect-ratio:4/3}#ua-own-strip .korea-ticker .kt-item img{aspect-ratio:16/15}'
    '#ua-korea-ticker .kt-body,#ua-own-strip .kt-body{min-width:0;padding:4px 6px 6px}'
    + K + '.kt-track>.kt-lead{width:360px;box-sizing:border-box}'
    '#ua-korea-ticker .kt-body strong,#ua-own-strip .kt-body strong{font-size:20px}}'
    '</style>')


def _between(html, start, end):
    """(start index, end index after `end`) of the first start...end, or None."""
    at = html.find(start)
    if at < 0:
        return None
    stop = html.find(end, at)
    return None if stop < 0 else (at, stop + len(end))


def _sections(html):
    """Headings, the H1 moved into the order heading, the photo of our car replaced by the strip slot."""
    if OPEN in html or html.count(AUCTIONS) != 1 or html.count(HERO) != 1 or html.count(STAGES) != 1:
        return html
    h1 = _between(html, H1_START, '</h1>')
    if h1 is None or not html.index(HERO) < h1[0] < html.index(STAGES) or html.find(CTA, html.index(STAGES)) < 0:
        return html
    html = html[:h1[0]] + html[h1[1]:]
    photo = _between(html, PHOTO, PHOTO_END)
    if photo is not None:
        html = html[:photo[0]] + html[photo[1]:]
    html = _lower(html)
    at = html.index(STAGES)
    cta = html.find(CTA, at)
    html = html[:cta + len('</div>')] + STRIP + html[cta + len('</div>'):]
    html = html[:at] + HEAD_OWN + html[at:]
    at = html.index(HERO)
    html = html[:at] + HEAD_ORD + html[at:]
    at = html.index(AUCTIONS)
    return html[:at] + HEAD_AUC + html[at:]


def _tag_start(html, mark):
    """Where the tag carrying `mark` (an attribute or a tag start) begins, when it is on the page exactly once."""
    if html.count(mark) != 1:
        return None
    at = html.index(mark)
    return at if mark.startswith('<') else html.rfind('<section', 0, at)


def _lower(html):
    """Sections 4-6 (credit, steps with the terms by country, reviews) get their headings, from the bottom up."""
    for mark, head in ((REV, HEAD_REV), (HOW, HEAD_HOW), (FIN, HEAD_FIN)):
        at = _tag_start(html, mark)
        if at is not None and at >= 0:
            if mark == HOW and html.count(CC) == 1:
                end = html.index('</div>', html.index(CC)) + len('</div>')
                html = html[:end] + TERMS_BLOCK + html[end:]
            html = html[:at] + head + html[at:]
    return html


def _refresh(html):
    """A page this module already built: each inserted block (known by its own id or data attribute) is brought to
    this version in place, so a change of a heading, the terms or a script reaches pages written before it."""
    current = {'id="razdil-auc"': HEAD_AUC, 'id="razdil-ord"': HEAD_ORD, 'id="razdil-own"': HEAD_OWN,
               'id="razdil-fin"': HEAD_FIN, 'id="razdil-how"': HEAD_HOW, 'id="razdil-rev"': HEAD_REV,
               'id="ua-own-strip"': STRIP, 'data-hb-terms=': TERMS_BLOCK}
    out, at = [], 0
    while True:
        start = html.find(OPEN, at)
        if start < 0:
            break
        end = html.index(CLOSE, start) + len(CLOSE)
        block = html[start:end]
        new = next((value for sign, value in current.items() if sign in block), block)
        out.append(html[at:start] + new)
        at = end
    return ''.join(out) + html[at:]


def apply(html):
    if not isinstance(html, str) or HOME not in html:
        return html
    if OPEN in html:
        html = _refresh(html)
    return ua_head_block.put(ua_head_block.take(_sections(html), OLD_MARK), MARK, STYLE)


def _blocks(html):
    """{signature: block} of the blocks this module inserted on a page."""
    signs = ('id="razdil-auc"', 'id="razdil-ord"', 'id="razdil-own"', 'id="razdil-fin"', 'id="razdil-how"',
             'id="razdil-rev"', 'id="ua-own-strip"', 'data-hb-terms=')
    found, at = {}, 0
    while True:
        start = html.find(OPEN, at)
        if start < 0:
            return found
        end = html.index(CLOSE, start) + len(CLOSE)
        block = html[start:end]
        sign = next((x for x in signs if x in block), None)
        if sign:
            found[sign] = block
        at = end


def _back_to(html, before):
    """Rollback of an upgrade: the page gets back the earlier version's blocks and style (from the pre-install copy);
    a block the earlier version did not have goes."""
    old = _blocks(before)
    for sign, block in _blocks(html).items():
        html = html.replace(block, old.get(sign, ''), 1)
    style = _between(before, '<!--%s-->' % MARK, '<!--/%s-->' % MARK)
    if style is not None:
        html = ua_head_block.put(html, MARK, before[style[0] + len('<!--%s-->' % MARK):style[1] - len('<!--/%s-->' % MARK)])
    return html


def remove(html, before):
    """The page without this release (another writer rewrote it since the install): the HOME-BLOCKS-001 style, the H1
    and the photo block come back from the pre-install copy `before`; the headings and the strip slot go."""
    if not isinstance(html, str) or OPEN not in html:
        return ua_head_block.take(html, MARK) if isinstance(html, str) else html
    if OPEN in before:
        return _back_to(html, before)  # the pre-install page was built by an earlier version of this module
    while OPEN in html:
        part = _between(html, OPEN, CLOSE)
        html = html[:part[0]] + html[part[1]:]
    old_h1 = _between(before, H1_START, '</h1>')
    copy = '<div class="ua-order-copy">'
    if old_h1 is not None and HERO in html and copy in html[html.index(HERO):]:
        at = html.index(copy, html.index(HERO)) + len(copy)
        html = html[:at] + before[old_h1[0]:old_h1[1]] + html[at:]
    old_photo = _between(before, PHOTO, PHOTO_END)
    if old_photo is not None and STAGES in html:
        at = html.index(STAGES)
        html = html[:at] + before[old_photo[0]:old_photo[1]] + html[at:]
    html = ua_head_block.take(html, MARK)
    old_style = _between(before, '<!--%s-->' % OLD_MARK, '<!--/%s-->' % OLD_MARK)
    if old_style is not None:
        block = before[old_style[0] + len('<!--%s-->' % OLD_MARK):old_style[1] - len('<!--/%s-->' % OLD_MARK)]
        html = ua_head_block.put(html, OLD_MARK, block)
    return html

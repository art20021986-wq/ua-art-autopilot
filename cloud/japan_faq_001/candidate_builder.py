"""Build the JAPAN-FAQ-TERMS candidate: the Japan page gets the delivery time in a «Часті питання» block, as the Korea
page has it (owner 30.11: «зафиксировать сроки Японии во всю структуру сайта, как у Кореи»; coordinator rule 19).

video/japan.html: one block, the Korea page's FAQ markup (section#faq, uk/ru), right before the «Для автобізнесу» card,
where Korea has it; one question — «Скільки триває доставка до Києва?» with the owner's Japan schedule from
cloud/terms_by_country.md (купівля → відправка 1 місяць, пором 2 місяці, Грузія 1 місяць, Грузія → Україна 3 тижні,
≈ 6 місяців). Every other byte stays; the page without the block is the page as it was.
"""
PAGE = 'video/japan.html'
PAGES = (PAGE,)
ANCHOR = '<section class="kr-sec"><div class="kr-card kr-biz">'
MARK = '<!--UA-JAPAN-FAQ-V1-->'
Q = ('Скільки триває доставка до Києва?', 'Сколько длится доставка до Киева?')
A = ('Близько 6 місяців: купівля → відправка — 1 місяць, пором — 2 місяці, Грузія — 1 місяць, '
     'Грузія → Україна — 3 тижні.',
     'Около 6 месяцев: покупка → отправка — 1 месяц, паром — 2 месяца, Грузия — 1 месяц, '
     'Грузия → Украина — 3 недели.')
BLOCK = (MARK + '<section class="kr-sec" id="faq"><style>#faq h3{color:#f0a63c;font-size:18px;margin:14px 0 4px}'
         '#faq p{margin:0}</style><h2><span data-uk="Часті питання" data-ru="Частые вопросы">Часті питання</span></h2>'
         '<h3><span data-uk="%s" data-ru="%s">%s</span></h3><p><span data-uk="%s" data-ru="%s">%s</span></p>'
         '</section><!--/UA-JAPAN-FAQ-V1-->' % (Q[0], Q[1], Q[0], A[0], A[1], A[0]))
DEPENDENCY_SHA256 = {}


def targets(root):
    """Existing files the candidate replaces."""
    return PAGES


def page(html):
    """The page with the block once, right before the «Для автобізнесу» card."""
    if MARK in html or 'id="faq"' in html:
        raise ValueError('JAPAN_FAQ_ALREADY_APPLIED')
    if html.count(ANCHOR) != 1 or html.count('id="kl-card"') != 1:
        raise ValueError('JAPAN_FAQ_PAGE_SHAPE')
    return html.replace(ANCHOR, BLOCK + ANCHOR)


def unpage(html):
    """The page with the block taken out (the exact page before the install)."""
    return html.replace(BLOCK, '', 1)


def build(source, dependencies):
    """{name: new bytes}."""
    return {PAGE: page(source[PAGE].decode('utf-8')).encode('utf-8')}


def is_page(name):
    return name.endswith('.html')

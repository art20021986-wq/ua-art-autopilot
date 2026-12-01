"""Build the USA-STRIP candidate: remove the US info block the owner called incorrect (owner 2026-12-01 02:08:15Z, event
5aa816e7, via coordinator): the lead paragraph «Выбираете авто на Copart или IAAI…», «Что входит» (the whole list),
«Сколько стоит под ключ» (the calculator) and the «Оставить заявку на авто из США» button. The eyebrow
«🇺🇸 Аукціони США · Copart · IAAI» and the h1 «Авто з аукціонів Америки — під ключ» stay (owner «да, оставить»); the
auction lots, header, menu and flags are untouched. The dead calculator script and the SEO description's calculator
sentence («Порахуйте доставку за хвилину…», all languages) go too, so nothing of the removed block is left in code or
SEO. Every marker must match exactly; the page without the edits is the page as it was.
"""
PAGE = 'video/usa.html'
PAGES = (PAGE,)
H1_END = '</h1>'
LOTS_MARK = '</section><!--UA-USA-LOTS-V1-->'
SCRIPT = '<script src="/video/usa/usa-calc.js?v=usa-calc-1" defer></script>'
CALC_SENTENCES = (' Порахуйте доставку за хвилину: оберіть, де стоїть авто.',
                  ' Посчитайте доставку за минуту: выберите, где стоит авто.',
                  ' დაითვალეთ მიწოდება ერთ წუთში.')
# expected counts on the live page before the edit (guards the exact page)
EXPECT = {H1_END: 1, LOTS_MARK: 1, SCRIPT: 1,
          CALC_SENTENCES[0]: 4, CALC_SENTENCES[1]: 2, CALC_SENTENCES[2]: 2}
DEPENDENCY_SHA256 = {}


def targets(root):
    """Existing files the candidate replaces."""
    return PAGES


def page(html):
    """usa.html with the info block, its script and its SEO calculator sentence gone; the eyebrow, h1 and lots stay."""
    for mark, count in EXPECT.items():
        if html.count(mark) != count:
            raise ValueError('USA_STRIP_PAGE_SHAPE:' + mark[:30])
    a = html.index(H1_END) + len(H1_END)
    b = html.index(LOTS_MARK)
    if not a < b:
        raise ValueError('USA_STRIP_ORDER')
    out = html[:a] + html[b:]            # drop the lead, «Що входить», the calculator and the button
    out = out.replace(SCRIPT, '')        # the calculator's now-dead script
    for sentence in CALC_SENTENCES:
        out = out.replace(sentence, '')  # the calculator promise in the SEO description (all languages)
    if 'Що входить' in out or 'Скільки коштує' in out or 'usa-calc' in out or 'class="ey"' not in out or '<h1' not in out:
        raise ValueError('USA_STRIP_RESULT')
    return out


def build(source, dependencies):
    """{name: new bytes}."""
    return {PAGE: page(source[PAGE].decode('utf-8')).encode('utf-8')}


def restore_text(before):
    return before


def is_page(name):
    return name.endswith('.html')

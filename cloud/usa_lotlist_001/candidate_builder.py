"""Build the USA-LOTLIST candidate (owner: «Лоти по стандарту, по нашому — однакові просмотри на всіх картках»).

Scope: add the standard Korea/Japan lot list to video/usa.html — the same kl-* cards (photo, auction date, car+year,
mileage, price) and the same lot card with a photo gallery, specs and «Зв'язатися з менеджером», fed by
/video/usa/lots.json (IAAI). The list is inserted after the AMC auction-source cards, inside the #lots section; nothing
else on the page changes. Re-apply replaces an older list in place. changed paths: video/usa.html only.
"""
import ua_usa_lots

USA = 'video/usa.html'
PAGES = (USA,)
DEPENDENCY_SHA256 = {}


def targets(root):
    return PAGES


def usa_page(html):
    out = ua_usa_lots.apply(html)
    if out == html or ua_usa_lots.MARK not in out:
        raise ValueError('USL_NOT_APPLIED')
    # the standard list is present and wired to the USA data; nothing but the inserted block changed
    if ('id="kl-grid"' not in out or 'id="kl-card"' not in out or ua_usa_lots.DATA not in out
            or out.count('id="lots"') != 1):
        raise ValueError('USL_RESULT')
    # Reversible = the block is the ONLY change: stripping it from the candidate yields the same base page as
    # stripping any already-installed block from the source. (On an update the live page already carries a block,
    # so compare against remove(html), not html, which also covers the fresh case where remove(html) == html.)
    if ua_usa_lots.remove(out) != ua_usa_lots.remove(html):
        raise ValueError('USL_NOT_REVERSIBLE')
    return out


def build(source, dependencies):
    return {USA: usa_page(source[USA].decode('utf-8')).encode('utf-8')}


def is_page(name):
    return name.endswith('.html')

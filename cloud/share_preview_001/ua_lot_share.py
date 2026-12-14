"""SHARE-PREVIEW-001 — per-lot link preview for Telegram and other social apps.

A shared auction-lot link is `/s/<country>/<id>` (korea | japan | usa). Telegram's link
preview crawler fetches that URL on the server, runs no JavaScript and never sends the
page `#lot-...` hash, so a plain `japan.html#lot-ID` link can only ever show the one static
og:image of the page. This endpoint instead returns a tiny HTML document whose Open Graph
tags carry THIS lot's own photo and title, and then redirects a real person on to
`/video/<country>.html#lot-<id>` (meta refresh + location.replace) so they land on the car.

Reads the same `/home/Carix/video/<country>/lots.json` the page itself uses — one source of
truth, always current. If the lot or its photo is gone (rotated out, momentary read error)
the page falls back to the site's generic brand image; an unknown country or malformed path
returns None so the caller serves the normal 404. No CRM, bot or other page is touched."""
import html
import json
import re
from pathlib import Path

ORIGIN = 'https://www.uaart.com.ua'
BASE = Path('/home/Carix/video')
GENERIC = '/video/brand/ua-art/share-preview-20260928.jpg'
NAMES = {'korea': 'Кореї', 'japan': 'Японії', 'usa': 'США'}
PATH = re.compile(r'^/s/(korea|japan|usa)/([A-Za-z0-9_-]{1,64})$')


def _absolute(url):
    """A site-relative photo path becomes an absolute https URL; Telegram needs absolute."""
    if url.startswith('http://') or url.startswith('https://'):
        return url
    return ORIGIN + ('' if url.startswith('/') else '/') + url


def _find_lot(country, lot_id, base):
    data = json.loads((base / country / 'lots.json').read_text('utf-8'))
    for lot in data.get('lots', []):
        if str(lot.get('id')) == lot_id:
            return lot
    return None


def _document(title, description, image, canonical, redirect):
    """A minimal, valid HTML page: Open Graph for crawlers, a redirect for people."""
    esc = html.escape
    return (
        '<!doctype html><html lang="uk"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>' + esc(title) + '</title>'
        '<meta property="og:type" content="website">'
        '<meta property="og:site_name" content="UA ART COMPANY">'
        '<meta property="og:title" content="' + esc(title) + '">'
        '<meta property="og:description" content="' + esc(description) + '">'
        '<meta property="og:url" content="' + esc(canonical) + '">'
        '<meta property="og:image" content="' + esc(image) + '">'
        '<meta name="twitter:card" content="summary_large_image">'
        '<meta name="twitter:title" content="' + esc(title) + '">'
        '<meta name="twitter:description" content="' + esc(description) + '">'
        '<meta name="twitter:image" content="' + esc(image) + '">'
        '<link rel="canonical" href="' + esc(canonical) + '">'
        '<meta http-equiv="refresh" content="0;url=' + esc(redirect) + '">'
        '</head><body>'
        '<script>location.replace(' + json.dumps(redirect) + ')</script>'
        '<p><a href="' + esc(redirect) + '">UA ART COMPANY</a></p>'
        '</body></html>'
    )


def render(path, base=BASE):
    """HTML for a `/s/<country>/<id>` share link, or None if the path is not one of ours."""
    match = PATH.match(path)
    if not match:
        return None
    country, lot_id = match.group(1), match.group(2)
    canonical = ORIGIN + '/s/' + country + '/' + lot_id
    try:
        lot = _find_lot(country, lot_id, base)
    except (OSError, ValueError):
        lot = None
    photos = (lot or {}).get('photos') or []
    if lot and photos:
        name = str(lot.get('title') or '').strip() or 'Автомобіль'
        year = lot.get('year')
        title = (name + ', ' + str(year) if year else name) + ' — UA ART'
        description = 'Авто з аукціону ' + NAMES[country] + '. Фото, оцінка, пробіг і стартова ціна на UA ART.'
        image = _absolute(photos[0])
        redirect = '/video/' + country + '.html#lot-' + lot_id
    else:
        title = 'Авто з аукціонів — UA ART COMPANY'
        description = 'Авто з аукціонів ' + NAMES[country] + ' онлайн. Фото, оцінка, пробіг і ціна на UA ART.'
        image = _absolute(GENERIC)
        redirect = '/video/' + country + '.html'
    return _document(title, description, image, canonical, redirect)


def respond(path, environ, start_response, application):
    """WSGI: serve the lot preview, or hand `/s/...` paths we do not own to the base app (404)."""
    try:
        page = render(path)
    except Exception:  # never let a preview break the request; fall through to the base app
        page = None
    if page is None:
        return application(environ, start_response)
    data = page.encode('utf-8')
    start_response('200 OK', [('Content-Type', 'text/html; charset=utf-8'),
                              ('Cache-Control', 'public, max-age=300'),
                              ('Content-Length', str(len(data)))])
    return [data]

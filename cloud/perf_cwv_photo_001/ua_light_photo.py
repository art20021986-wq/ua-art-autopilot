"""Light WebP copies of the car photos (PERF-CWV-002, owner «да» 2026-12-09).

The catalogue, the card's main photo and thumbnails, and the home strip of our cars (video/home/own.html) load the full
JPEG files (catalogue and home strip 180-300 KB per photo shown about 340-380 px wide; card main photo 85 KB shown 360 px). Each such <img> gets a srcset of WebP copies (and sizes),
so the browser downloads the light copy; its src stays exactly as it was (the catalogue and card writers read and edit
the src, and a browser without srcset/WebP keeps the JPEG). Copies are written once to video/opt/w/ (next to the existing
video/opt light copies) and renewed when the original changes; the originals are never touched.

Our srcset is marked (data-ua-light) and recomputed from the current src on every page write, so a changed main photo
never keeps an old copy. remove() takes our additions out byte for byte. A copy that cannot be made leaves that <img>
as it was: a page write never fails because of a photo.
"""
from io import BytesIO
import os
from pathlib import Path
import re

VIDEO = Path(__file__).resolve().parent / 'video'
COPY_DIR = 'opt/w/'
QUALITY = 78
MAX_NEW = 40  # copies made during one page write; the rest get theirs on the next write
MARK = ' data-ua-light="1"'
PHOTO = re.compile(r'(?:https://www\.uaart\.com\.ua)?/video/(foto/UA-[0-9]{4,}/(?:[ms]/)?[\w-]+\.(?:jpe?g|png))', re.I)
SRC = re.compile(r'\ssrc="([^"?#]+)"')
OURS = re.compile(r'<img srcset="[^"]*" sizes="[^"]*"' + re.escape(MARK))
# (opening tag before the <img>, widths of the copies, sizes)
KINDS = (
    (r'<a\b[^>]*\bclass="catalog-photo"[^>]*>', (480, 960), '(max-width: 700px) 100vw, 400px'),
    (r'<button\b[^>]*\bclass="um-image-button"[^>]*>', (480, 960), '(max-width: 1000px) 100vw, 1000px'),
    (r'<button\b[^>]*\bclass="um-thumb"[^>]*>', (240,), '80px'),
    # home strip of our cars: the photo follows the card's labels
    (r'<a\b[^>]*\bclass="kt-item kt-own"[^>]*>(?:(?!<img\b|</a>).)*', (480, 960), '(max-width: 700px) 85vw, 340px'),
)
KINDS = tuple((re.compile('(' + opening + r'\s*)(<img\b[^>]*>)', re.S), widths, sizes) for opening, widths, sizes in KINDS)


def copy_name(relative, width):
    stem = os.path.splitext(relative)[0].replace('/', '_')
    return '%s-%d.webp' % (stem, width)


def make(original, target, width):
    """Write the copy; its real width, or None when it would not be lighter."""
    from PIL import Image
    with Image.open(original) as image:
        image = image.convert('RGB')
        if image.width > width:
            image = image.resize((width, max(1, round(image.height * width / image.width))), Image.LANCZOS)
        out = BytesIO()
        image.save(out, 'WEBP', quality=QUALITY, method=6)
        real = image.width
    data = out.getvalue()
    if len(data) >= original.stat().st_size:
        return None
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name('.' + target.name + '.tmp')
    temporary.write_bytes(data)
    os.replace(temporary, target)
    return real


def copy_width(path):
    from PIL import Image
    with Image.open(path) as image:
        return image.width


def ensure(relative, widths, budget):
    """[(copy url, width)] for one photo, writing missing or older copies; [] when none can be used."""
    original = VIDEO / relative
    found = {}
    try:
        if not original.is_file():
            return []
        for width in widths:
            name = copy_name(relative, width)
            target = VIDEO / COPY_DIR / name
            if target.is_file() and target.stat().st_mtime >= original.stat().st_mtime:
                real = copy_width(target)
            elif budget[0] > 0:
                budget[0] -= 1
                real = make(original, target, width)
            else:
                return []  # not all copies ready yet: the next page write finishes them
            if real:
                found.setdefault(real, '/video/' + COPY_DIR + name)
    except Exception:
        return []
    return sorted((url, real) for real, url in found.items())


def remove(html):
    """The page without our srcset (rollback and before recomputing)."""
    return OURS.sub('<img', html) if isinstance(html, str) and MARK in html else html


def apply(html, find=None):
    """Add the copies' srcset to the catalogue, card gallery and home strip photos; find(relative, widths, budget)."""
    if not isinstance(html, str) or not ('catalog-photo' in html or 'um-image-button' in html or 'kt-own' in html):
        return html
    find = find or ensure
    html = remove(html)
    budget = [MAX_NEW]
    for pattern, widths, sizes in KINDS:
        def one(match):
            tag = match.group(2)
            src = SRC.search(tag)
            photo = PHOTO.fullmatch(src.group(1)) if src else None
            if not photo or 'srcset=' in tag:
                return match.group(0)
            copies = find(photo.group(1), widths, budget)
            if not copies:
                return match.group(0)
            srcset = ', '.join('%s %dw' % pair for pair in copies)
            return match.group(1) + '<img srcset="%s" sizes="%s"%s' % (srcset, sizes, MARK) + tag[len('<img'):]
        html = pattern.sub(one, html)
    return html

"""Photos of a Japanese car for its card (JAPAN-SHEET-001, owner 2026-11-29: «обрезать фотографии снизу [полоса
autojap] и повернуть все фотографии в зеркальном отражении… с правым рулём, а мне нужно, чтобы были с левым»).

One job: bytes of a photo -> JPEG bytes with the seller's strip cut off the bottom (its share of the height comes from
ua_sheet_ai) and flipped left-right (MIRROR, owner's decision 2026-11-30, tasks/JAPAN-SHEET-001.md).
Pillow is already on the server (korea_auction uses it); it is imported only when a photo is prepared, as
korea_auction does, so the module loads where Pillow is absent (the autopilot test runner).
"""
import io

MIRROR = True           # owner 2026-11-30 («5, да»): right-hand drive cars shown as left-hand drive
MAX_STRIP = 0.3         # never cut more than this share of the height
QUALITY = 90


def prepare(data, strip=0.0, mirror=None):
    """Photo bytes -> JPEG bytes: bottom strip cut, optionally mirrored, EXIF rotation applied."""
    from PIL import Image, ImageOps
    mirror = MIRROR if mirror is None else mirror
    with Image.open(io.BytesIO(data)) as source:
        image = ImageOps.exif_transpose(source).convert('RGB')
    share = min(max(float(strip or 0), 0.0), MAX_STRIP)
    cut = int(round(image.height * share))
    if cut:
        image = image.crop((0, 0, image.width, image.height - cut))
    if mirror:
        image = ImageOps.mirror(image)
    output = io.BytesIO()
    image.save(output, 'JPEG', quality=QUALITY, optimize=True)
    return output.getvalue()

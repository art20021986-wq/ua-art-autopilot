"""Build the CARD-SWIPE candidate (owner «да» on Картинка 63, 2026-12-23, through the coordinator).

The opened auction lot card (dialog #kl-card on Korea, Japan and USA) on a phone: one big photo swiped by a finger, the
thumbnail rail under it, then the title, price, specs and the button. Until now photo-strip.js turned the card's
gallery into a vertical column of every photo, so the description stood below all of them (49 photos on a Korean lot).

Two exact edits, one per file, nothing else:
- video/order/photo-strip.js: the strip skips galleries inside a dialog (lot cards); a gallery on a page keeps it.
- video/order/lot-card.css: on a phone the card's ‹ › arrows are hidden (owner 2026-11-29: no arrows; swipe instead).
The gallery's own swipe, counter, thumbnails and full-screen view are already in the pages. Computers do not change
(the strip and the phone rules only ever applied to phones). Both files are served no-cache: no page edit is needed.
"""
STRIP, STYLE = 'video/order/photo-strip.js', 'video/order/lot-card.css'
FILES = (STYLE, STRIP)
DEPENDENCY_SHA256 = {}

STRIP_OLD = ("      var dialog = root.closest('dialog');\n"
             "      return !dialog || dialog.open;  // a closed lot card waits until it opens\n")
STRIP_NEW = ("      return !root.closest('dialog');  // CARD-SWIPE-001: a lot card keeps its own gallery (photo, swipe, "
             "thumbnails)\n")
STYLE_OLD = ("  #kl-card .kg-frame img, #kl-card .um-image-button img { width: 100%; height: 100%; object-fit: contain; }\n"
             "}\n")
STYLE_NEW = ("  #kl-card .kg-frame img, #kl-card .um-image-button img { width: 100%; height: 100%; object-fit: contain; }\n"
             "  /* CARD-SWIPE-001 (owner 2026-12-23, Картинка 63): one photo, swiped by a finger, no arrows */\n"
             "  #kl-card .um-stage .um-prev, #kl-card .um-stage .um-next { display: none; }\n"
             "}\n")
EDITS = {STRIP: (STRIP_OLD, STRIP_NEW), STYLE: (STYLE_OLD, STYLE_NEW)}
MARK = 'CARD-SWIPE-001'  # present only once the edit is applied
DELTA = {name: len(new) - len(old) for name, (old, new) in EDITS.items()}


def edit(name, text):
    """One file with its single exact edit; everything else byte-for-byte as it was."""
    old, new = EDITS[name]
    if text.count(old) != 1 or MARK in text:
        raise ValueError('SWIPE_SHAPE:' + name)
    out = text.replace(old, new, 1)
    if out.count(MARK) != 1 or len(out) != len(text) + DELTA[name]:
        raise ValueError('SWIPE_RESULT:' + name)
    return out


def targets(root):
    return FILES


def build(source, dependencies):
    return {name: edit(name, source[name].decode('utf-8')).encode('utf-8') for name in FILES}


def is_page(name):
    return name.endswith('.html')

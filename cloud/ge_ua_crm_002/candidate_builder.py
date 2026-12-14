"""Build the GE-UA-CRM-002 candidate: the way in from «Мій кабінет» to the logistics cabinet.

Three pages, every change reversible:
  video/kabinet.html          one layer before </body> (style + script, id ua-logist-entry-v1): a client sees the
                              «Мультимодальна доставка» tile, notifications and own cars, and «Кабінет логістики ›»
                              by the title (Картинка 54); the owner and managers see «Кабинет владельца ›».
                              Nothing else in the page changes; unkabinet() gives the exact file back.
  video/logistika.html        «📝 Оформити доставку» from «Мій кабінет» opens the order form directly (#order).
  video/logistika_work.html   🔔 notifications on the owner's home (built from the same data, information only).
No module, CRM, database or bot change.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
KABINET = 'video/kabinet.html'
PAGES = {'video/logistika.html': 'logistika.html', 'video/logistika_work.html': 'logistika_work.html'}
TARGETS = (KABINET,) + tuple(PAGES)
NEW = ()
DEPENDENCY_SHA256 = {}

MARKER = 'ua-logist-entry-v1'
ANCHOR = '</body>'


def layer():
    return (HERE/'kabinet_layer.html').read_text(encoding='utf-8')


def targets(root):
    """Existing files the candidate changes in place."""
    return TARGETS


def kabinet(src):
    """kabinet.html with the logistics layer added once, right before </body>."""
    if MARKER in src:
        raise ValueError('LOGIST_ENTRY_ALREADY_APPLIED')
    if src.count(ANCHOR) != 1:
        raise ValueError('LOGIST_ENTRY_SHAPE')
    return src.replace(ANCHOR, layer() + ANCHOR, 1)


def unkabinet(src):
    """kabinet.html with the layer taken out — the exact file before the install."""
    return src.replace(layer() + ANCHOR, ANCHOR, 1)


def build(source, dependencies):
    """{name: new bytes}."""
    files = {KABINET: kabinet(source[KABINET].decode('utf-8')).encode('utf-8')}
    files.update({name: (HERE/local).read_bytes() for name, local in PAGES.items()})
    return files


def is_page(name):
    return name.endswith('.html')

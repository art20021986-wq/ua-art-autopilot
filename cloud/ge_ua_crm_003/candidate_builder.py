"""Build the GE-UA-CRM-003 candidate: corrections the owner asked for after GE-UA-CRM-002 (15.12).

Two pages, every change reversible:
  video/kabinet.html          the installed layer ua-logist-entry-v1 is swapped for ua-logist-entry-v2: the same
                              content in the cabinet's own navy/gold colours (not burgundy), and «👁 Ви дивитеся як»
                              (an admin inside a client's cabinet) always shows the client's view, as for every client.
                              Nothing else in the page changes; unkabinet() gives the exact file back.
  video/logistika_work.html   the top-left button on the owner's home is «‹ Мой кабинет» → /video/kabinet.html.
No module, CRM, database or bot change.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
KABINET = 'video/kabinet.html'
PAGES = {'video/logistika_work.html': 'logistika_work.html'}
TARGETS = (KABINET,) + tuple(PAGES)
NEW = ()
DEPENDENCY_SHA256 = {}

MARKER = 'ua-logist-entry-v2'
OLD_MARKER = 'ua-logist-entry-v1'


def layer(name='kabinet_layer.html'):
    return (HERE/name).read_text(encoding='utf-8')


def targets(root):
    """Existing files the candidate changes in place."""
    return TARGETS


def kabinet(src):
    """kabinet.html with the installed v1 layer replaced by v2, byte for byte everywhere else."""
    if MARKER in src:
        raise ValueError('LOGIST_ENTRY_V2_ALREADY_APPLIED')
    old = layer('kabinet_layer_v1.html')
    if src.count(old) != 1 or src.count(OLD_MARKER) != src.count(old) * old.count(OLD_MARKER):
        raise ValueError('LOGIST_ENTRY_V1_SHAPE')
    return src.replace(old, layer(), 1)


def unkabinet(src):
    """kabinet.html with v1 back — the exact file before the install."""
    return src.replace(layer(), layer('kabinet_layer_v1.html'), 1)


def build(source, dependencies):
    """{name: new bytes}."""
    files = {KABINET: kabinet(source[KABINET].decode('utf-8')).encode('utf-8')}
    files.update({name: (HERE/local).read_bytes() for name, local in PAGES.items()})
    return files


def is_page(name):
    return name.endswith('.html')

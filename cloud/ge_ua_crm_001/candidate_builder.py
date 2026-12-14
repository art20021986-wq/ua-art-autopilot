"""Build the GE-UA-CRM-001 candidate (logistics cabinet Georgia → Ukraine).

Every change is additive and reversible:
  ua_logistics.py               new: the logistics store (own database /home/Carix/logistics/logistics.db,
                                created on first use; crm.db is never opened).
  ua_logistics_web.py           new: /api/logistics/* (client and staff), media behind the login.
  video/logistika.html          new: the client cabinet (Картинка 50).
  video/logistika_work.html     new: the owner/manager cabinet (Картинки 48/49).
  ua_order/host.py              one isolated mount after the Google Ads callback: if the module cannot load,
                                everything else works as before. unhost() gives the exact file back.
No existing page, card, CRM or bot is touched. The «Кабинет логистики ›» button is a separate later step.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOST = 'ua_order/host.py'
STORE = 'ua_logistics.py'
WEB = 'ua_logistics_web.py'
PAGES = {'video/logistika.html': 'logistika.html', 'video/logistika_work.html': 'logistika_work.html'}
NEW = (STORE, WEB) + tuple(PAGES)
TARGETS = (HOST,)
DEPENDENCY_SHA256 = {}

MARKER = 'GE-UA-CRM-001'
ANCHOR = ("        log.error('Google Ads consent callback unavailable (%s)', type(exc).__name__)\n"
          "    loaded = current()\n")
PATCH = ("        log.error('Google Ads consent callback unavailable (%s)', type(exc).__name__)\n"
         "    try:  # GE-UA-CRM-001: logistics cabinet Georgia → Ukraine (/api/logistics/*)\n"
         "        import ua_logistics_web\n"
         "        application = ua_logistics_web.mount(application)\n"
         "    except Exception as exc:\n"
         "        log.error('Logistics cabinet unavailable (%s)', type(exc).__name__)\n"
         "    loaded = current()\n")


def targets(root):
    """Existing files the candidate patches in place."""
    return TARGETS


def host(src):
    """ua_order/host.py with the isolated logistics mount added once."""
    if MARKER in src or 'ua_logistics_web' in src:
        raise ValueError('LOGISTICS_HOST_ALREADY_APPLIED')
    if src.count(ANCHOR) != 1:
        raise ValueError('LOGISTICS_HOST_SHAPE')
    return src.replace(ANCHOR, PATCH, 1)


def unhost(src):
    """host.py with the mount taken out — the exact file before the install."""
    return src.replace(PATCH, ANCHOR, 1)


def build(source, dependencies):
    """{name: new bytes}."""
    files = {STORE: (HERE/STORE).read_bytes(), WEB: (HERE/WEB).read_bytes(),
             HOST: host(source[HOST].decode('utf-8')).encode('utf-8')}
    files.update({name: (HERE/local).read_bytes() for name, local in PAGES.items()})
    return files


def is_page(name):
    return name.endswith('.html')

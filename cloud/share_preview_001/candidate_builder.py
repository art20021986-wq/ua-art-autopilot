"""Build the SHARE-PREVIEW-001 candidate (per-lot Telegram link preview).

Three files, every change additive and reversible:
  ua_lot_share.py          new module: renders /s/<country>/<id> Open Graph HTML from lots.json.
  ua_auction_web.py        one early branch in __call__ for SHARE_PREFIX='/s/' + the constant.
                           The import of ua_lot_share is lazy (inside the branch), so any issue
                           can only affect /s/ — never login, bid or cabinet. Every existing
                           path stays byte-for-byte unchanged (unweb() restores the file exactly).
  video/order/lot-share.js the share link becomes /s/<country>/<id> instead of the page #lot-ID.
No other file, page, card, CRM or bot is touched.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
WEB = 'ua_auction_web.py'
SCRIPT = 'video/order/lot-share.js'
MODULE = 'ua_lot_share.py'
TARGETS = (WEB, SCRIPT)
DEPENDENCY_SHA256 = {}

WEB_MARKER = "SHARE_PREFIX = '/s/'"
JS_MARKER = 'SHARE-PREVIEW-001'

PREFIX_ANCHOR = "PREFIX = '/api/auction/'\n"
PREFIX_PATCH = ("PREFIX = '/api/auction/'\n"
                "SHARE_PREFIX = '/s/'  # SHARE-PREVIEW-001: per-lot link preview\n")

CALL_ANCHOR = ("        if not path.startswith(PREFIX):\n"
               "            return self.application(environ, start_response)\n")
CALL_PATCH = ("        if path.startswith(SHARE_PREFIX):\n"
              "            import ua_lot_share\n"
              "            return ua_lot_share.respond(path, environ, start_response, self.application)\n"
              "        if not path.startswith(PREFIX):\n"
              "            return self.application(environ, start_response)\n")

OLD_LINK = (
    "  function link() {\n"
    "    var m = /^#lot-[\\w-]+$/.exec(location.hash);\n"
    "    return location.origin + location.pathname + (m ? m[0] : '');\n"
    "  }\n"
)
NEW_LINK = (
    "  function link() {\n"
    "    /* SHARE-PREVIEW-001: share a per-lot URL (/s/<country>/<id>) so Telegram previews the car's own photo. */\n"
    "    var m = /^#lot-([\\w-]+)$/.exec(location.hash);\n"
    "    var c = /\\/video\\/(korea|japan|usa)\\.html$/.exec(location.pathname);\n"
    "    if (m && c) return location.origin + '/s/' + c[1] + '/' + m[1];\n"
    "    return location.origin + location.pathname;\n"
    "  }\n"
)


def targets(root):
    """Existing files the candidate patches in place."""
    return TARGETS


def web(src):
    """ua_auction_web.py with the share branch added once."""
    if WEB_MARKER in src:
        raise ValueError('SHARE_PREVIEW_WEB_ALREADY_APPLIED')
    if src.count(PREFIX_ANCHOR) != 1 or src.count(CALL_ANCHOR) != 1:
        raise ValueError('SHARE_PREVIEW_WEB_SHAPE')
    return src.replace(PREFIX_ANCHOR, PREFIX_PATCH, 1).replace(CALL_ANCHOR, CALL_PATCH, 1)


def unweb(src):
    """The web app with the branch taken out — the exact file before the install."""
    return src.replace(CALL_PATCH, CALL_ANCHOR, 1).replace(PREFIX_PATCH, PREFIX_ANCHOR, 1)


def script(src):
    """lot-share.js building the per-lot /s/ URL."""
    if JS_MARKER in src:
        raise ValueError('SHARE_PREVIEW_JS_ALREADY_APPLIED')
    if src.count(OLD_LINK) != 1:
        raise ValueError('SHARE_PREVIEW_JS_SHAPE')
    return src.replace(OLD_LINK, NEW_LINK, 1)


def unscript(src):
    """lot-share.js with the link change taken out."""
    return src.replace(NEW_LINK, OLD_LINK, 1)


def build(source, dependencies):
    """{name: new bytes}."""
    return {
        MODULE: (HERE / 'ua_lot_share.py').read_bytes(),
        WEB: web(source[WEB].decode('utf-8')).encode('utf-8'),
        SCRIPT: script(source[SCRIPT].decode('utf-8')).encode('utf-8'),
    }


def is_page(name):
    return name.endswith('.html')

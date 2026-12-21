"""Build the AUCTION-CLIENT-BIDS candidate from the exact installed sources (owner 2026-12-19, picture 59, variant 1).

Per-client control «клиент может / не может ставить ставки» (separate from the full block) and a per-client daily bid
limit, managed in the CRM bot next to «⛔ Заблокировать»/«💵 Депозит» (мirrored to managers, rule 12.11), enforced on
the server: a bids-blocked client is refused on POST /api/auction/bid (403) and in «🔨 Ставка за клиента».
- ua_auction_clients.py: columns bids_blocked, bid_limit (additive migration); set_bids_blocked / set_bid_limit.
- ua_auction_bids.py: check() refuses a bids-blocked client ('bids_blocked') and a per-client day limit ('client_limit').
- ua_auction_clients_view.py / ua_auction_clients_bot.py: card status «Ставки: …» + «Лимит …» and the buttons
  «🚫 Запретить ставки» ⇄ «✅ Разрешить ставки», «📊 Лимит ставок».
- ua_auction_web.py: one anchored, idempotent insert in AuctionApp.bid() — a bids-blocked client gets 403 before any
  record is written. The rest of the web module is left byte-for-byte unchanged (owner of the file: session 51).
Nothing else changes: no CRM, no HTML pages (korea.html/kabinet.html), no media, no bot identity.
"""
import base64
import hashlib
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
WEB = 'ua_auction_web.py'
# Installed versions this package was written against; any other live version stops the build (INPUT_HASH).
# clients -> invite_phone_001, view/bot -> auction_no_deposit_001, bids -> auction_manager_bids_001 (current live).
SOURCE_SHA256 = {
    'ua_auction_clients.py': 'efbe9b1148e22b9b9f89b33f2c616f1b78cc66be44cb45af69a28bc224f8e034',
    'ua_auction_clients_view.py': 'f3f1f04fc26d8bcdaba8e9e98a35d6572acb4bbfd2faaf76c57b577288cafb0c',
    'ua_auction_clients_bot.py': '363d603e61856bce6729b862562f75463b1d6abd1511ea80b6564c3d7fcb14ce',
    'ua_auction_bids.py': 'e8a612675ff8609daf93dcda750afbf4bc6375e95ddb8a815e3a380fdf3c280f',
}
MODULES = tuple(SOURCE_SHA256)
# ua_auction_web.py is read live and patched by an anchor (its exact bytes differ by SELF-CLIENT-001 and are not pinned).
SOURCE_FILES = MODULES + (WEB,)
DEPENDENCY_SHA256 = {}

# The anchor is the manager-refusal in AuctionApp.bid(); the guard goes right after it (before parsing or recording).
WEB_ANCHOR = (
    "        if client.get('role') == 'manager':  # a site manager does not bid (AUTOSEARCH-003)\n"
    "            return '403 Forbidden', {'error': 'manager'}, []\n"
)
WEB_INSERT = (
    "        record = store.get(client['phone'])  # AUCTION-CLIENT-BIDS-001: ставки клиенту запрещены -> отказ\n"
    "        if record is None or record.get('bids_blocked'):\n"
    "            return '403 Forbidden', {'error': 'bids_blocked'}, []\n"
    "        client = record\n"
)


def patch_web(text):
    """Insert the bids_blocked guard into AuctionApp.bid(); idempotent; raise if the anchor is gone."""
    if "'error': 'bids_blocked'" in text:
        return text  # already patched (idempotent re-run)
    if WEB_ANCHOR not in text:
        raise ValueError('WEB_ANCHOR')
    if text.count(WEB_ANCHOR) != 1:
        raise ValueError('WEB_ANCHOR_AMBIGUOUS')
    if 'import ua_auction_clients as store' not in text:
        raise ValueError('WEB_STORE_IMPORT')
    return text.replace(WEB_ANCHOR, WEB_ANCHOR + WEB_INSERT)


def build(source, dependencies):
    # Fail closed on any baseline drift, and name every mismatch with the live sha so a preview pins it exactly.
    # When a live module is not the pinned one, also carry its exact bytes out on the exception as `.livedump`
    # (name -> zlib+base64) so the untracked live baseline can be captured and the edit rebased onto it — the shadow
    # preview is the only reader of the live source. This rides deployment_remote's value['livedump'] (an untruncated
    # field), never the 180-char value['error']; it writes nothing and does not relax the fail-closed drift check.
    mismatches, dump = [], {}
    for name, digest in SOURCE_SHA256.items():
        live = hashlib.sha256(source[name]).hexdigest()
        if live != digest:
            mismatches.append('%s pinned=%s live=%s' % (name, digest, live))
            dump[name] = base64.b64encode(zlib.compress(source[name], 9)).decode('ascii')
    if mismatches:
        error = ValueError('INPUT_HASH: ' + ' ; '.join(mismatches))
        error.livedump = dump
        raise error
    candidate = {name: (HERE / name).read_bytes() for name in MODULES}
    candidate[WEB] = patch_web(source[WEB].decode('utf-8')).encode('utf-8')
    return candidate

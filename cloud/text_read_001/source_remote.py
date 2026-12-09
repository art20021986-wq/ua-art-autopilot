"""TEXTREAD read-only probe: return VERBATIM only the named client-text constants/functions of the alerts bot.

To author the Ukrainian welcome / "not found yet" feature we must see the EXACT current text the bot sends, but the
text module (ua_lot_alerts_telegram.py) is not in the repo. This probe parses that one module on the server with ast and
returns, VERBATIM, the source of ONLY an allow-list of client-facing text names — the greeting/welcome builders and the
wait/button/url constants — so the current wording is visible to compose "было → станет". Everything else is withheld:
only the allow-listed names' source is returned, plus the bare list of top-level names (identifiers only, no values) so
another text can be requested next if needed. A Telegram token or any run of 4+ digits is masked even inside the returned
text (defence in depth — these are user-facing strings and carry no secret). The module's code is never executed (ast
parse only), nothing is sent or written on the server; no Telegram, CRM, source or bot change. remote_write_count = 0.
"""
import argparse
import ast
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import time

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')
MODULE = 'ua_lot_alerts_telegram.py'

# The client-facing text names whose exact wording is needed to compose the welcome / not-found feature.
ALLOW = ('hello', 'welcome', 'HELLO', 'WELCOME', 'WAIT', 'CHANGE_BUTTON', 'CHANGE_URL')

TOKEN = re.compile(r'\d{5,}:[A-Za-z0-9_-]{30,}')   # a Telegram bot token
LONGNUM = re.compile(r'\d{4,}')                     # chat / channel / admin ids, phone numbers


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def mask(segment):
    """Keep the text verbatim but strip any Telegram token or 4+ digit run (defence in depth)."""
    segment = TOKEN.sub('<token>', segment)
    segment = LONGNUM.sub('<num>', segment)
    return segment


def analyse(text):
    """Return VERBATIM source of allow-listed top-level names, plus the bare list of all top-level names."""
    tree = ast.parse(text)
    names, extracted = [], {}
    for node in tree.body:
        targets = []
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            targets = [node.name]
        elif isinstance(node, ast.Assign):
            targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            targets = [node.target.id]
        for name in targets:
            if name not in names:
                names.append(name)
        for name in targets:
            if name in ALLOW and name not in extracted:
                segment = ast.get_source_segment(text, node)
                if segment is not None:
                    extracted[name] = mask(segment)
    return {'names': names, 'extracted': extracted, 'allow': list(ALLOW)}


def report(home=HOME):
    path = Path(home) / MODULE
    value = {'status': 'PASS', 'now': stamp(time.time()), 'module': MODULE}
    if not path.is_file():
        value.update(present=False)
        return value
    raw = path.read_bytes()
    value.update(present=True, sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
    value.update(analyse(raw.decode('utf-8', errors='replace')))
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.run):
        raise SystemExit('RUN_ID')
    resource.setrlimit(resource.RLIMIT_CPU, (60, 70))
    work = HERE / 'runs' / args.run
    work.mkdir(parents=True, exist_ok=True, mode=0o700)
    receipt = work / 'receipt-probe.json'
    if receipt.exists():
        return 0
    try:
        value = report()
    except Exception as error:
        value = {'status': 'FAIL', 'error': type(error).__name__ + ':' + str(error)[:80]}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=0)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

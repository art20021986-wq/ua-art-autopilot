"""BOTSRC3 read-only probe: report the STRUCTURE of the bot-assembly files, never their source.

GROUP-LINK-FIX-001 (fixed -10000) and -002 (min(handlers)-1) both lose to the storefront /start in the LIVE bot
(GROUPDIAG-20261208 / -R2: the bot answers the group code with the storefront, never links), yet the bare
build_application() measured by BOTRT had start_link winning. So the live assembly (run_all.py / ua_order/host.py)
differs from build_application() and must be read to find why start_link does not win.

To find that WITHOUT publishing the bot's code into this public repo, this probe parses the files on the server and
returns, per file: present, sha256, bytes, the imported module names, build counts (build_application /
Application.builder / run_polling / runpy.run_module ...), and an ORDERED list of handler-registration signals — each
with its kind, handler group (as an int when literal), chat-type filter, callback / registering object, and a short
SNIPPET of just that one line with Telegram tokens and any run of 4+ digits masked. The full source is never returned:
hard-coded chat/channel/admin ids and phone numbers (long digit runs) are masked, and only structural lines are shown.
Nothing is sent or written on the server; no Telegram, CRM, source or bot change. remote_write_count is always 0.
"""
import argparse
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

# The bot-assembly files that register /start handlers; their STRUCTURE (not source) is needed to author Variant B.
FILES = ('lead_bot.py', 'ua_lot_alerts_bot.py', 'ua_lead_desk.py', 'ua_order/host.py', 'client_ui.py',
         'ua_full_access.py')

TOKEN = re.compile(r'\d{5,}:[A-Za-z0-9_-]{30,}')      # a Telegram bot token
LONGNUM = re.compile(r'\d{4,}')                        # chat / channel / admin ids, phone numbers
GROUP = re.compile(r'group\s*=\s*(-?\d+)')             # a literal handler group number (structural, kept as int)
CHAT_TYPE = re.compile(r'ChatType\.([A-Z_]+)')
START_CB = re.compile(r'''CommandHandler\(\s*['"]start['"]\s*,\s*([A-Za-z_][\w.]*)''')
REGISTER_OBJ = re.compile(r'([A-Za-z_][\w.]*)\.register\s*\(')
IMPORT = re.compile(r'^\s*(?:from\s+([A-Za-z_][\w.]*)\s+import|import\s+([A-Za-z_][\w.]*))')
# A line anchors a structural signal (shown masked, with its continuation) only if it matches one of these.
ANCHOR = re.compile(r'add_handler|\.register\s*\(|^\s*register\s*\(|CommandHandler|MessageHandler|'
                    r'CallbackQueryHandler|ConversationHandler|TypeHandler|ApplicationHandlerStop|'
                    r'build_application|Application\.builder|ApplicationBuilder|run_polling|run_webhook|'
                    r'run_module|runpy')
BUILD_SIGNALS = {'build_application': re.compile(r'build_application'),
                 'application_builder': re.compile(r'Application\.builder|ApplicationBuilder'),
                 'run_polling': re.compile(r'run_polling'),
                 'run_webhook': re.compile(r'run_webhook'),
                 'run_module': re.compile(r'run_module|runpy'),
                 'token_literals': TOKEN}


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def mask(line):
    """One structural line, safe to publish: tokens, 4+ digit runs AND every string literal's contents removed."""
    line = TOKEN.sub('<token>', line)
    line = LONGNUM.sub('<num>', line)
    line = re.sub(r'"[^"\n]*"', '"<str>"', line)      # no raw quoted contents (a hard-coded url/key without digits)
    line = re.sub(r"'[^'\n]*'", "'<str>'", line)
    return line.strip()[:160]


def classify(line):
    if 'ApplicationHandlerStop' in line:
        return 'handler_stop'
    if re.search(r'''CommandHandler\(\s*['"]start['"]''', line):
        return 'command_start'
    if 'CommandHandler' in line:
        return 'command_handler'
    if re.search(r'\.register\s*\(', line) or re.match(r'\s*register\s*\(', line):
        return 'register_call'
    if 'add_handler' in line:
        return 'add_handler'
    if 'build_application' in line:
        return 'build_application'
    if re.search(r'Application\.builder|ApplicationBuilder', line):
        return 'app_builder'
    if re.search(r'run_polling|run_webhook', line):
        return 'run'
    if re.search(r'run_module|runpy', line):
        return 'run_module'
    return 'handler'


def blocks(lines):
    """Yield (line_number, joined_text) per anchor, taking its continuation lines up to balanced parens (max 5)."""
    i, total = 0, len(lines)
    while i < total:
        raw = lines[i]
        if ANCHOR.search(raw) and not IMPORT.match(raw):
            depth = raw.count('(') - raw.count(')')
            window, j = [raw], i + 1
            while depth > 0 and j < total and (j - i) < 5:
                window.append(lines[j])
                depth += lines[j].count('(') - lines[j].count(')')
                j += 1
            yield i + 1, ' '.join(part.strip() for part in window)
            i = j
        else:
            i += 1


def analyse(text):
    """Structure only: imports, build counts and an ordered list of masked handler-registration signals."""
    lines = text.splitlines()
    imports = set()
    builds = {name: 0 for name in BUILD_SIGNALS}
    for raw in lines:
        found = IMPORT.match(raw)
        if found:
            imports.add(found.group(1) or found.group(2))
        for name, pattern in BUILD_SIGNALS.items():
            builds[name] += len(pattern.findall(raw))
    signals, redactions = [], 0
    for number, joined in blocks(lines):
        signal = {'line': number, 'kind': classify(joined)}
        group = GROUP.search(joined)
        if group:
            signal['group'] = int(group.group(1))
        chats = CHAT_TYPE.findall(joined)
        if chats:
            signal['chat_type'] = chats
        start_cb = START_CB.search(joined)
        if start_cb:
            signal['callback'] = start_cb.group(1)
        reg_obj = REGISTER_OBJ.search(joined)
        if reg_obj:
            signal['registers'] = reg_obj.group(1)
        # group expression (structural): the raw RHS of group=..., only when safe-shaped and quote-free.
        gm = re.search(r'group\s*=\s*(.+)$', joined)
        if gm:
            expr = gm.group(1).strip()
            while expr.endswith(')') and expr.count(')') > expr.count('('):
                expr = expr[:-1].rstrip()
            if re.fullmatch(r'[A-Za-z0-9_.,()+\-= ]{1,40}', expr) and '"' not in expr and "'" not in expr:
                signal['group_expr'] = expr
        # command name (public, not a secret): the first CommandHandler string arg, only if command-name shaped.
        cm = re.search(r'''CommandHandler\(\s*['"]([^'"]*)['"]''', joined)
        if cm and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,31}', cm.group(1)):
            signal['command'] = cm.group(1)
        redactions += len(TOKEN.findall(joined)) + len(LONGNUM.findall(joined))
        signal['snippet'] = mask(joined)
        signals.append(signal)
    return {'imports': sorted(imports), 'builds': builds, 'signals': signals, 'redactions': redactions}


def report(home=HOME):
    value = {'status': 'PASS', 'now': stamp(time.time()), 'files': {}}
    for name in FILES:
        path = Path(home) / name
        try:
            if not path.is_file():
                value['files'][name] = {'present': False}
                continue
            raw = path.read_bytes()
            text = raw.decode('utf-8', errors='replace')
            entry = {'present': True, 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}
            entry.update(analyse(text))
            value['files'][name] = entry
        except Exception as error:
            value['files'][name] = {'present': True, 'error': type(error).__name__}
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

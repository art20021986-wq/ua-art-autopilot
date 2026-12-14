"""BOTRT runtime probe (read-only): assemble the live client bot exactly as the launcher does and report who handles /start.

GROUP-LINK-FIX-001 (fixed -10000) and -002 (min(handlers)-1) both failed live: the bot answers the group code with the
storefront and never links (GROUPDIAG-20261208 / -R2). The static order suggested start_link should win, so either
start_link is not registered at runtime at all (ua_lot_alerts_bot.register throwing in lead_bot's try/except), or the
storefront /start sits in a lower handler group than start_link. This probe calls lead_bot.build_application() — which
builds the Application and registers every handler but does NOT connect or poll (post_init runs only at app start) — and
reports, per handler group, every handler that matches /start (direct CommandHandler and ConversationHandler entry
points), plus whether start_link is registered and in which group. Group numbers only, no tokens, no chat content;
nothing is sent or written. remote_write_count is always 0.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import sys
import time

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _callback_name(handler):
    return getattr(getattr(handler, 'callback', None), '__name__', None)


def _is_start_command(handler):
    return type(handler).__name__ == 'CommandHandler' and 'start' in (getattr(handler, 'commands', None) or ())


def _conv_start_entries(handler):
    """Callback names of /start entry points inside a ConversationHandler, if any."""
    if type(handler).__name__ != 'ConversationHandler':
        return []
    names = []
    for entry in (getattr(handler, 'entry_points', None) or ()):
        if _is_start_command(entry):
            names.append(getattr(getattr(entry, 'callback', None), '__name__', '?'))
    return names


def report(build=None):
    if str(HOME) not in sys.path:
        sys.path.insert(0, str(HOME))
    if build is None:
        import lead_bot
        build = lead_bot.build_application
    value = {'status': 'PASS', 'now': stamp(time.time())}
    app = build()
    if app is None:
        value.update(status='FAIL', error='BUILD_RETURNED_NONE')
        return value
    handlers = getattr(app, 'handlers', {})
    value['groups'] = sorted(int(g) for g in handlers)
    slash = []           # every handler that would match /start, with its group
    start_link_group = None
    for group in sorted(handlers, key=int):
        for handler in handlers[group]:
            name = _callback_name(handler)
            if name == 'start_link':
                start_link_group = int(group)
            if _is_start_command(handler):
                slash.append({'group': int(group), 'kind': 'cmd', 'callback': name})
            else:
                entries = _conv_start_entries(handler)
                if entries:
                    slash.append({'group': int(group), 'kind': 'conv', 'callback': ','.join(entries)})
    slash.sort(key=lambda row: row['group'])
    value['slash_start'] = slash
    value['start_link_registered'] = start_link_group is not None
    value['start_link_group'] = start_link_group
    value['first_slash_group'] = slash[0]['group'] if slash else None
    value['start_link_wins'] = bool(slash) and start_link_group is not None and start_link_group == slash[0]['group'] \
        and slash[0].get('callback') == 'start_link'
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.run):
        raise SystemExit('RUN_ID')
    resource.setrlimit(resource.RLIMIT_CPU, (90, 100))
    work = HERE / 'runs' / args.run
    work.mkdir(parents=True, exist_ok=True, mode=0o700)
    receipt = work / 'receipt-probe.json'
    if receipt.exists():
        return 0
    try:
        value = report()
    except Exception as error:
        value = {'status': 'FAIL', 'error': type(error).__name__ + ':' + str(error)[:120]}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=0)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

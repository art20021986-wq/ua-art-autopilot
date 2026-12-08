"""BOTRT2 runtime probe (read-only): does the LIVE bot process run the installed fix, or stale code?

BOTRT-001 proved a FRESH lead_bot.build_application() registers start_link at group -4 and it wins — so the on-disk code
is correct. Yet the live bot still answers a group /start with the storefront (GROUPDIAG). Two hypotheses:
  H1 the long-running bot process (always-on 266084) was not restarted after the fix was installed, so it runs old code;
  H2 the launcher (run_all.py) assembles the app differently from build_application().
This probe distinguishes them WITHOUT reading any source: it compares the bot process start time to the mtime of the
installed fix files, and re-confirms the fresh build. If the process started BEFORE the newest fix file, it is stale
(H1) and the fix is a restart — no code change. Only timestamps / sha256 / handler groups are reported; no tokens, no
chat content, no source. Nothing is sent or written. remote_write_count is always 0.
"""
import argparse
import datetime
import glob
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
TOKEN = re.compile(r'\d{5,}:[A-Za-z0-9_-]{30,}')
# Files whose mtime tells us when the fix was installed (relative to the bot process start).
FIX_FILES = ('ua_lot_alerts_bot.py', 'run_all.py', 'ua_order/host.py', 'lead_bot.py', 'start_safe.py')


def stamp(seconds):
    if seconds is None:
        return None
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _callback_name(handler):
    return getattr(getattr(handler, 'callback', None), '__name__', None)


def _is_start_command(handler):
    return type(handler).__name__ == 'CommandHandler' and 'start' in (getattr(handler, 'commands', None) or ())


def _conv_start_entries(handler):
    if type(handler).__name__ != 'ConversationHandler':
        return []
    names = []
    for entry in (getattr(handler, 'entry_points', None) or ()):
        if _is_start_command(entry):
            names.append(getattr(getattr(entry, 'callback', None), '__name__', '?'))
    return names


def _proc_start_epoch(pid):
    """Absolute start time (epoch seconds) of a process, from /proc/<pid>/stat field 22 and /proc/stat btime."""
    try:
        clk = os.sysconf('SC_CLK_TCK')
        with open('/proc/%s/stat' % pid) as handle:
            after_comm = handle.read().rsplit(')', 1)[1].split()
        starttime_ticks = int(after_comm[19])      # field 22 overall; indices 0.. start at field 3 after "(comm)"
        btime = None
        with open('/proc/stat') as handle:
            for line in handle:
                if line.startswith('btime'):
                    btime = int(line.split()[1])
                    break
        if btime is None:
            return None
        return btime + starttime_ticks / clk
    except Exception:
        return None


def _bot_processes(own_pid):
    """Every live process that is the bot launcher (start_safe.py / run_all.py), not this probe."""
    out = []
    for pid_dir in glob.glob('/proc/[0-9]*'):
        pid = pid_dir.rsplit('/', 1)[-1]
        if pid == str(own_pid):
            continue
        try:
            with open(pid_dir + '/cmdline', 'rb') as handle:
                cmd = handle.read().replace(b'\x00', b' ').decode('utf-8', 'replace').strip()
        except Exception:
            continue
        if 'start_safe.py' in cmd or 'run_all.py' in cmd:
            start = _proc_start_epoch(pid)
            out.append({'pid': int(pid), 'cmdline': TOKEN.sub('<token>', cmd)[:200],
                        'start': stamp(start), 'start_epoch': start})
    out.sort(key=lambda row: (row['start_epoch'] is None, row['start_epoch'] or 0))
    return out


def _file_info(home):
    out = {}
    for name in FIX_FILES:
        path = Path(home) / name
        try:
            if not path.is_file():
                out[name] = {'present': False}
                continue
            raw = path.read_bytes()
            out[name] = {'present': True, 'mtime': stamp(path.stat().st_mtime),
                         'mtime_epoch': path.stat().st_mtime, 'sha256': hashlib.sha256(raw).hexdigest(),
                         'bytes': len(raw)}
        except Exception as error:
            out[name] = {'present': True, 'error': type(error).__name__}
    return out


def report(build=None):
    if str(HOME) not in sys.path:
        sys.path.insert(0, str(HOME))
    value = {'status': 'PASS', 'now': stamp(time.time())}

    # (1) H1 — live process age vs installed fix mtime (no source read).
    files = _file_info(HOME)
    value['files'] = files
    procs = _bot_processes(os.getpid())
    value['bot_processes'] = procs
    fix_mtimes = [files[name]['mtime_epoch'] for name in ('ua_lot_alerts_bot.py', 'run_all.py', 'ua_order/host.py')
                  if files.get(name, {}).get('mtime_epoch')]
    newest_fix = max(fix_mtimes) if fix_mtimes else None
    value['newest_fix_mtime'] = stamp(newest_fix)
    launchers = [p for p in procs if 'start_safe.py' in p['cmdline'] and p['start_epoch']]
    proc_start = min((p['start_epoch'] for p in launchers), default=None)
    value['bot_process_start'] = stamp(proc_start)
    if proc_start is not None and newest_fix is not None:
        value['process_older_than_fix'] = proc_start < newest_fix          # True => stale process => H1 true
        value['fix_minus_start_seconds'] = round(newest_fix - proc_start, 1)
    else:
        value['process_older_than_fix'] = None

    # (2) Re-confirm the FRESH build still has the fix (on-disk state), like BOTRT-001.
    try:
        if build is None:
            import lead_bot
            build = lead_bot.build_application
        app = build()
        handlers = getattr(app, 'handlers', {}) if app is not None else {}
        slash, start_link_group = [], None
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
        value['fresh_build'] = {
            'groups': sorted(int(g) for g in handlers), 'slash_start': slash,
            'start_link_group': start_link_group, 'start_link_registered': start_link_group is not None,
            'start_link_wins': bool(slash) and start_link_group is not None
            and start_link_group == slash[0]['group'] and slash[0].get('callback') == 'start_link'}
    except Exception as error:
        value['fresh_build'] = {'error': type(error).__name__ + ':' + str(error)[:120]}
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

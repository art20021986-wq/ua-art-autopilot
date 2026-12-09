"""BOTHDUMP read-only probe: build the LIVE bot Application in-process and dump app.handlers groups.

Why: GROUP-LINK-FIX-001 (fixed group -10000) and -002 (min(handlers)-1) both lose to the storefront /start in the
LIVE bot, yet a bare build_application() had start_link winning. The live process is `python3.10 start_safe.py`, whose
real assembly (start_safe -> run_all -> ...) differs from build_application(). Static reading (BOTSCHED3) showed the
storefront (client_ui.start_screen, no chat filter) registers in lead_bot BEFORE ua_lot_alerts_bot.start_link, but
the live order is unknown. This probe measures the TRUTH: it runs the real entrypoint far enough to assemble the
telegram Application, then reads Application.handlers = {group: [handler, ...]} and reports, per group, each handler's
type, callback (module.qualname), command name(s) and chat-type filter. From that we see which handler group holds
start_link vs start_screen vs _zaglushka and who is lowest (runs first).

SAFETY — this never runs the bot, never sends Telegram, never touches the network, never spawns a process, never
writes the site/CRM:
  * subprocess.Popen, os.system/popen, os.fork*/exec*/posix_spawn* are replaced with functions that raise _Blocked,
    so a supervisor-style start_safe that would re-launch the bot is stopped, not executed.
  * socket.connect/connect_ex raise _Blocked, so no outbound connection can be made.
  * telegram Application.run_polling/run_webhook/initialize/start (and Updater.start_polling/initialize) are replaced
    with functions that capture the assembled Application and raise _Captured, so the event loop never starts and the
    bot never goes online. Handlers are registered BEFORE any of those, so the capture sees the full handler set.
The entrypoint is executed with runpy under those guards; we catch _Captured (success), _Blocked (the entry spawns a
child — we then try the child module in-process instead), SystemExit and any error. Tokens, 4+ digit runs and string
literal contents are masked in every snippet/repr. The report carries only structure: ints, booleans, names, and
masked reprs. remote_write_count is always 0.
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

# Candidate live entrypoints, in the order start_safe -> run_all. Both are read for structure; the runtime dump picks
# the one that assembles the app in-process (a supervisor that spawns is detected and its child is used instead).
ENTRY_FILES = ('start_safe.py', 'run_all.py')
# Names we specifically locate in the handler dump.
WATCH = ('start_link', 'start_screen', '_zaglushka')

TOKEN = re.compile(r'\d{5,}:[A-Za-z0-9_-]{30,}')
LONGNUM = re.compile(r'\d{4,}')
CHAT_TYPE = re.compile(r'(?:ChatType\.)?(GROUPS|SUPERGROUP|CHANNEL|PRIVATE|GROUP)')
SPAWN = re.compile(r'subprocess|os\.system|os\.popen|os\.exec|os\.fork|os\.posix_spawn|multiprocessing|'
                   r'runpy|run_module|popen|Popen')
BUILD = re.compile(r'run_polling|run_webhook|ApplicationBuilder|Application\.builder|build_application|add_handler')
IMPORT = re.compile(r'^\s*(?:from\s+([A-Za-z_][\w.]*)\s+import|import\s+([A-Za-z_][\w.]*))')
DEF = re.compile(r'^\s*(?:async\s+)?def\s+([A-Za-z_]\w*)')


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def mask(text):
    text = TOKEN.sub('<token>', str(text))
    text = LONGNUM.sub('<num>', text)
    text = re.sub(r'"[^"\n]*"', '"<str>"', text)
    text = re.sub(r"'[^'\n]*'", "'<str>'", text)
    return text.strip()[:200]


def read_entry_structure(home):
    """Structure only of the live entrypoint files: sha, bytes, imports, defs, and whether each line spawns or builds.
    Lets us see whether start_safe assembles in-process or supervises a child, and which module does the building."""
    out = {}
    for name in ENTRY_FILES:
        path = Path(home) / name
        if not path.is_file():
            out[name] = {'present': False}
            continue
        raw = path.read_bytes()
        text = raw.decode('utf-8', errors='replace')
        imports, defs, spawn_lines, build_lines = set(), [], [], []
        for number, line in enumerate(text.splitlines(), 1):
            found = IMPORT.match(line)
            if found:
                imports.add(found.group(1) or found.group(2))
            d = DEF.match(line)
            if d:
                defs.append(d.group(1))
            if SPAWN.search(line) and not IMPORT.match(line):
                spawn_lines.append({'line': number, 'snippet': mask(line)})
            if BUILD.search(line) and not IMPORT.match(line):
                build_lines.append({'line': number, 'snippet': mask(line)})
        out[name] = {'present': True, 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw),
                     'imports': sorted(imports), 'defs': defs,
                     'spawns': spawn_lines, 'builds': build_lines,
                     'spawns_child': bool(spawn_lines), 'builds_inprocess': bool(build_lines)}
    return out


class _Blocked(Exception):
    pass


class _Captured(Exception):
    def __init__(self, app):
        self.app = app


def _install_guards(holder):
    """Block every path to a subprocess, the network, and the bot going online; capture the assembled Application."""
    import socket
    import subprocess

    def blocker(label):
        def guard(*a, **k):
            raise _Blocked(label)
        return guard

    os.system = blocker('os.system')
    if hasattr(os, 'popen'):
        os.popen = blocker('os.popen')
    for name in ('fork', 'forkpty', 'execv', 'execve', 'execvp', 'execvpe', 'execl', 'execle', 'execlp',
                 'posix_spawn', 'posix_spawnp'):
        if hasattr(os, name):
            setattr(os, name, blocker('os.' + name))
    subprocess.Popen = blocker('subprocess.Popen')

    def no_connect(self, *a, **k):
        raise _Blocked('socket.connect')
    socket.socket.connect = no_connect
    socket.socket.connect_ex = no_connect

    from telegram.ext import Application

    def capture_sync(self, *a, **k):
        holder['app'] = self
        raise _Captured(self)

    async def capture_async(self, *a, **k):
        holder['app'] = self
        raise _Captured(self)

    Application.run_polling = capture_sync
    Application.run_webhook = capture_sync
    Application.initialize = capture_async
    Application.start = capture_async
    try:
        from telegram.ext import Updater

        async def capture_updater(self, *a, **k):
            app = getattr(self, '_app', None) or getattr(self, 'application', None)
            if app is not None:
                holder['app'] = app
            raise _Captured(app)
        Updater.start_polling = capture_updater
        Updater.initialize = capture_updater
    except Exception:
        pass


def dump_handlers(app):
    """Application.handlers -> ordered groups with each handler's type, callback, command(s) and chat-type filter."""
    groups = []
    watch_groups = {name: [] for name in WATCH}
    start_command_groups = []
    for group in sorted(app.handlers):
        entries = []
        for handler in app.handlers[group]:
            info = {'type': type(handler).__name__}
            callback = getattr(handler, 'callback', None)
            if callback is not None:
                module = getattr(callback, '__module__', '?')
                qualname = getattr(callback, '__qualname__', getattr(callback, '__name__', '?'))
                info['callback'] = '%s.%s' % (module, qualname)
                for name in WATCH:
                    if qualname.split('.')[-1] == name or qualname == name:
                        watch_groups[name].append(group)
            commands = getattr(handler, 'commands', None)
            if commands:
                info['commands'] = sorted(str(c) for c in commands)
                if 'start' in info['commands']:
                    start_command_groups.append(group)
            filt = getattr(handler, 'filters', None)
            if filt is not None:
                name = getattr(filt, 'name', None)
                info['filters'] = mask(name if name else repr(filt))
                info['chat_types'] = sorted(set(CHAT_TYPE.findall(repr(filt) + ' ' + str(name))))
            entries.append(info)
        groups.append({'group': group, 'count': len(entries), 'handlers': entries})
    return {'group_keys': sorted(app.handlers), 'groups': groups,
            'watch_groups': watch_groups, 'start_command_groups': sorted(set(start_command_groups))}


def runtime_dump(home, structure):
    """Run the real entrypoint under the guards until the Application is assembled, then dump its handlers."""
    import runpy
    import sys

    # Pick entry order: a start_safe that only spawns a child (no in-process build) -> try the child (run_all) first.
    order = list(ENTRY_FILES)
    ss = structure.get('start_safe.py', {})
    if ss.get('present') and ss.get('spawns_child') and not ss.get('builds_inprocess') \
            and structure.get('run_all.py', {}).get('present'):
        order = ['run_all.py', 'start_safe.py']

    os.chdir(str(home))
    if str(home) not in sys.path:
        sys.path.insert(0, str(home))

    attempts = []
    holder = {}
    _install_guards(holder)
    for name in order:
        path = Path(home) / name
        if not path.is_file():
            attempts.append({'entry': name, 'result': 'ABSENT'})
            continue
        holder.clear()
        outcome = {'entry': name}
        try:
            runpy.run_path(str(path), run_name='__main__')
            outcome['result'] = 'NO_CAPTURE'  # entry returned without ever calling run/initialize
        except _Captured:
            outcome['result'] = 'CAPTURED'
        except _Blocked as blocked:
            outcome['result'] = 'BLOCKED'
            outcome['blocked_on'] = str(blocked)
        except SystemExit as exit_code:
            outcome['result'] = 'SYSTEM_EXIT'
            outcome['code'] = str(exit_code.code)[:60]
        except Exception as error:
            outcome['result'] = 'ERROR'
            outcome['error'] = type(error).__name__ + ':' + mask(str(error))
        if holder.get('app') is not None:
            try:
                outcome['dump'] = dump_handlers(holder['app'])
            except Exception as error:
                outcome['dump_error'] = type(error).__name__ + ':' + mask(str(error))
            attempts.append(outcome)
            return attempts
        attempts.append(outcome)
    return attempts


def report(home=HOME):
    value = {'status': 'PASS', 'now': stamp(time.time())}
    value['entry_structure'] = read_entry_structure(home)
    try:
        value['runtime'] = runtime_dump(home, value['entry_structure'])
    except Exception as error:
        value['runtime_error'] = type(error).__name__ + ':' + mask(str(error))
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.run):
        raise SystemExit('RUN_ID')
    resource.setrlimit(resource.RLIMIT_CPU, (180, 200))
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

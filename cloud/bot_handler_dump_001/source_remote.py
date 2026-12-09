"""BOTHDUMP read-only probe: build the LIVE bot Application in-process and dump app.handlers groups.

Why: GROUP-LINK-FIX-001 (fixed group -10000) and -002 (min(handlers)-1) both lose to the storefront /start in the
LIVE bot, yet a bare build_application() had start_link winning. The live process is `python3.10 start_safe.py`, which
applies monkeypatches and then runpy-runs the real target (run_all.py -> lead_bot.build_application()). R1 captured the
run_all-DIRECT client app (start_link at -4, storefront start_screen at -1, _zaglushka at 0) but could not capture the
start_safe-PATCHED client app. R2 adds: masked bodies of start_safe's patch/main functions (to see whether
patch_register_hook re-orders handlers), and a client-app-targeted capture that survives start_safe's startup by
treating network as a soft outage.

SAFETY — never runs the bot online, never sends Telegram, never touches the network, never spawns a process, never
writes the site/CRM:
  * subprocess.Popen, os.system/popen, os.fork*/exec*/posix_spawn* raise _Blocked (a supervisor that would re-launch
    is stopped). start_safe hands off via runpy (in-process), so blocking real subprocesses does not hurt it.
  * socket.connect/connect_ex and urllib.request.urlopen raise ORDINARY connection errors (ConnectionError/URLError),
    so the bot's own try/except treats them as a transient outage and keeps assembling, while no real socket opens.
  * telegram Application.initialize captures the CLIENT app (handlers already registered) and raises before any loop;
    start/stop/shutdown and Updater.* become async no-ops; run_polling/run_webhook capture the client app too. A
    non-client app (start_safe's emergency bot / the team bot) is a no-op so execution proceeds to the client app; a
    small cap stops any restart loop. A wall-clock watchdog aborts a hung strategy so a receipt is always written.
Tokens, 4+ digit runs and string-literal contents are masked in every snippet/body/repr. remote_write_count is 0.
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

ENTRY_FILES = ('start_safe.py', 'run_all.py')
WATCH = ('start_link', 'start_screen', '_zaglushka')
CLIENT_MODULES = ('client_ui', 'ua_lot_alerts_bot')

TOKEN = re.compile(r'\d{5,}:[A-Za-z0-9_-]{30,}')
LONGNUM = re.compile(r'\d{4,}')
CHAT_TYPE = re.compile(r'(?:ChatType\.)?(GROUPS|SUPERGROUP|CHANNEL|PRIVATE|GROUP)')
SPAWN = re.compile(r'subprocess|os\.system|os\.popen|os\.exec|os\.fork|os\.posix_spawn|multiprocessing|'
                   r'runpy|run_module|popen|Popen')
BUILD = re.compile(r'run_polling|run_webhook|ApplicationBuilder|Application\.builder|build_application|add_handler')
IMPORT = re.compile(r'^\s*(?:from\s+([A-Za-z_][\w.]*)\s+import|import\s+([A-Za-z_][\w.]*))')
DEF = re.compile(r'^\s*(?:async\s+)?def\s+([A-Za-z_]\w*)')
TARGET_RE = re.compile(r'^\s*TARGET\s*=\s*(.+)$')

# R3 found the group's bot replies to /start are all the SAME 97-char no-button message (salted sha8 below), which is
# NOT bad_code / welcome / any client_ui constant. Scan loaded modules' string constants to name its source.
REPLY_SALT = 'binddiag2|'
REPLY_TARGET_SHA8 = 'ae8945c9'
REPLY_SCAN_MODULES = ('client_ui', 'ua_order.telegram', 'ua_order', 'lead_bot', 'ua_lot_alerts_telegram',
                      'ua_lot_alerts_bot', 'team_bot', 'start_safe', 'ua_lead_desk', 'ua_bid_chat')

# Masked bodies of the functions that decide the live assembly, so we can see whether start_safe re-registers or
# re-orders handlers (patch_register_hook) rather than guessing. Source is masked line-by-line; never raw.
BODY_FUNCS = {
    'start_safe.py': ('main', 'apply_all', 'patch_register_hook', 'register_pokaz', 'register_token',
                      'patch_bot_methods', 'patch_error_handlers', 'patch_request_timeouts', 'avariynyy_rezhim',
                      'pri_starte'),
    'run_all.py': ('run_bots',),
}
# Functions the initialize-hook may call AFTER build; we wrap them to record if they run for the CLIENT app and what
# handler groups they add (delta of app.handlers), to confirm/deny that they intercept the group /start.
HOOK_FUNCS = ('register_pokaz', 'register_token')

GLOBAL_PATCHERS = ('apply_all', 'patch_request_timeouts', 'patch_bot_methods', 'patch_error_handlers',
                   'patch_card_html_budget', 'patch_download_cache', 'patch_register_hook')


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def mask(text):
    text = TOKEN.sub('<token>', str(text))
    text = LONGNUM.sub('<num>', text)
    text = re.sub(r'"[^"\n]*"', '"<str>"', text)
    text = re.sub(r"'[^'\n]*'", "'<str>'", text)
    return text.strip()[:200]


def function_bodies(text, names):
    """Return {name: [masked source lines]} for each top-level def in names (body ends at the next same/less indent)."""
    lines = text.splitlines()
    want = set(names)
    out = {}
    i = 0
    while i < len(lines):
        found = DEF.match(lines[i])
        if found and found.group(1) in want and found.group(1) not in out:
            indent = len(lines[i]) - len(lines[i].lstrip())
            body = [mask(lines[i])]
            j = i + 1
            while j < len(lines) and len(body) < 90:
                current = lines[j]
                if current.strip() and (len(current) - len(current.lstrip())) <= indent:
                    break
                body.append(mask(current))
                j += 1
            out[found.group(1)] = body
            i = j
        else:
            i += 1
    return out


def read_entry_structure(home):
    """Structure only of the live entrypoint files: sha, bytes, imports, defs, spawn/build lines, and masked bodies."""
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
        entry = {'present': True, 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw),
                 'imports': sorted(imports), 'defs': defs,
                 'spawns': spawn_lines, 'builds': build_lines,
                 'spawns_child': bool(spawn_lines), 'builds_inprocess': bool(build_lines),
                 'bodies': function_bodies(text, BODY_FUNCS.get(name, ()))}
        if name == 'start_safe.py':
            for line in text.splitlines():
                found = TARGET_RE.match(line)
                if found:
                    entry['target_assignment'] = mask(line)
                    break
        out[name] = entry
    return out


class _Blocked(Exception):
    pass


class _Captured(Exception):
    def __init__(self, app):
        self.app = app


class _Timeout(Exception):
    pass


def _on_timeout(signum, frame):
    raise _Timeout()


def _is_client_app(app):
    """True if this Application holds the client bot's handlers (storefront / autosearch), not the team/emergency bot."""
    try:
        for group in app.handlers:
            for handler in app.handlers[group]:
                callback = getattr(handler, 'callback', None)
                if callback is not None and getattr(callback, '__module__', '') in CLIENT_MODULES:
                    return True
    except Exception:
        pass
    return False


def _install_guards(holder):
    """Make the bot never reach the network, a subprocess, or online polling; capture the CLIENT Application."""
    import socket
    import subprocess

    holder.setdefault('net_attempts', 0)
    holder.setdefault('noop_polls', 0)
    holder.setdefault('other_apps', 0)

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
        holder['net_attempts'] += 1
        raise ConnectionError('probe-no-network')
    socket.socket.connect = no_connect
    socket.socket.connect_ex = no_connect
    try:
        import urllib.error
        import urllib.request

        def no_urlopen(*a, **k):
            holder['net_attempts'] += 1
            raise urllib.error.URLError('probe-no-network')
        urllib.request.urlopen = no_urlopen
    except Exception:
        pass

    from telegram.ext import Application

    async def noop_async(self, *a, **k):
        return None

    # Track every Application built, so we can resolve the one about to poll from its updater.
    holder.setdefault('all_apps', [])
    _orig_init = Application.__init__

    def tracking_init(self, *a, **k):
        _orig_init(self, *a, **k)
        try:
            holder['all_apps'].append(self)
        except Exception:
            pass
    Application.__init__ = tracking_init

    def _grab(app):
        holder['app'] = app
        raise _Captured(app)

    def _noop_count():
        holder['other_apps'] += 1
        holder['noop_polls'] += 1
        if holder['noop_polls'] > 8:
            raise _Captured(holder.get('app'))

    # Capture at the LATEST point before the bot goes online (run_polling / Updater.start_polling), so any handler
    # changes run_bots makes AFTER initialize are included. initialize/start are no-ops (offline). For the async
    # updater path (PTB v20, where Updater has no back-ref to its Application) we resolve the app via app.updater.
    def capture_sync(self, *a, **k):
        if _is_client_app(self):
            _grab(self)
        _noop_count()
        return None

    async def capture_updater(self, *a, **k):
        owner = None
        for app in holder.get('all_apps', []):
            if getattr(app, 'updater', None) is self:
                owner = app
                break
        if owner is not None and _is_client_app(owner):
            _grab(owner)
        _noop_count()
        return None

    Application.run_polling = capture_sync
    Application.run_webhook = capture_sync
    for name in ('initialize', 'start', 'stop', 'shutdown'):
        if hasattr(Application, name):
            setattr(Application, name, noop_async)
    try:
        from telegram.ext import Updater
        Updater.start_polling = capture_updater
        for name in ('initialize', 'start', 'stop', 'shutdown'):
            if hasattr(Updater, name):
                setattr(Updater, name, noop_async)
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


def scan_reply_source():
    """Find which loaded-module string constant equals the 97-char reply (by salted sha8), to name its handler source.
    Returns matches [{module, attr}] and the count scanned. PII-safe: names only, never the text."""
    import sys
    matches = []
    scanned = 0
    for modname in REPLY_SCAN_MODULES:
        module = sys.modules.get(modname)
        if module is None:
            continue
        for attr in dir(module):
            try:
                val = getattr(module, attr)
            except Exception:
                continue
            candidates = []
            if isinstance(val, str):
                candidates.append((attr, val))
            elif isinstance(val, dict):
                for key, item in val.items():
                    if isinstance(item, str):
                        candidates.append(('%s[%s]' % (attr, key), item))
            for name, text in candidates:
                scanned += 1
                if hashlib.sha256((REPLY_SALT + text).encode()).hexdigest()[:8] == REPLY_TARGET_SHA8:
                    matches.append({'module': modname, 'attr': name, 'len': len(text)})
    return {'matches': matches, 'scanned': scanned}


def _run_entry(holder, action, label):
    """Run one assembly strategy under the guards; return an outcome dict and (if captured) the client-app dump."""
    import signal
    holder['noop_polls'] = 0
    holder['other_apps'] = 0
    holder['net_attempts'] = 0
    holder.pop('app', None)
    outcome = {'strategy': label}
    try:
        signal.signal(signal.SIGALRM, _on_timeout)
        signal.setitimer(signal.ITIMER_REAL, 45)
    except Exception:
        pass
    try:
        action()
        outcome['result'] = 'NO_CAPTURE'
    except _Captured:
        outcome['result'] = 'CAPTURED'
    except _Timeout:
        outcome['result'] = 'TIMEOUT'
    except _Blocked as blocked:
        outcome['result'] = 'BLOCKED'
        outcome['blocked_on'] = str(blocked)
    except SystemExit as exit_code:
        outcome['result'] = 'SYSTEM_EXIT'
        outcome['code'] = str(exit_code.code)[:60]
    except Exception as error:
        outcome['result'] = 'ERROR'
        outcome['error'] = type(error).__name__ + ':' + mask(str(error))
    finally:
        try:
            signal.setitimer(signal.ITIMER_REAL, 0)
        except Exception:
            pass
    outcome['net_attempts'] = holder.get('net_attempts', 0)
    outcome['other_apps'] = holder.get('other_apps', 0)
    if holder.get('app') is not None and _is_client_app(holder['app']):
        try:
            outcome['dump'] = dump_handlers(holder['app'])
            outcome['client_app'] = True
        except Exception as error:
            outcome['dump_error'] = type(error).__name__ + ':' + mask(str(error))
    return outcome


def runtime_dump(home, structure):
    """Capture the CLIENT Application three ways and return the first that yields its handler layout.

    1) start_safe_main  - run start_safe.py as __main__ (the exact live path: patches + runpy of the target).
    2) patched_run_all  - import start_safe as a module, apply its zero-arg global monkeypatches, then run run_all.py.
    3) run_all_direct   - run run_all.py as __main__ (client app as built by lead_bot.build_application()).
    """
    import importlib
    import runpy
    import sys

    os.chdir(str(home))
    if str(home) not in sys.path:
        sys.path.insert(0, str(home))

    holder = {}
    _install_guards(holder)
    attempts = []

    start_safe = Path(home) / 'start_safe.py'
    run_all = Path(home) / 'run_all.py'

    def strat_start_safe_main():
        runpy.run_path(str(start_safe), run_name='__main__')

    def strat_patched_run_all():
        module = importlib.import_module('start_safe')
        applied = []
        for name in GLOBAL_PATCHERS:
            func = getattr(module, name, None)
            if callable(func):
                try:
                    func()
                    applied.append(name)
                except Exception:
                    pass
        holder['patchers_applied_no_arg'] = applied
        runpy.run_path(str(run_all), run_name='__main__')

    def strat_run_all_direct():
        runpy.run_path(str(run_all), run_name='__main__')

    def _instrument_hook_funcs(module):
        """Wrap register_pokaz/register_token to record whether they run for the CLIENT app and what they add."""
        holder['hook_calls'] = []

        def wrap(name, orig):
            def wrapped(app, *a, **k):
                before = {g: len(app.handlers[g]) for g in app.handlers} if hasattr(app, 'handlers') else {}
                try:
                    result = orig(app, *a, **k)
                    err = None
                except Exception as error:
                    result = None
                    err = type(error).__name__ + ':' + mask(str(error))
                after = {g: len(app.handlers[g]) for g in app.handlers} if hasattr(app, 'handlers') else {}
                added = sorted(set(after) - set(before)) + sorted(g for g in before if after.get(g, 0) > before[g])
                holder['hook_calls'].append({'fn': name, 'is_client': _is_client_app(app) if hasattr(app, 'handlers')
                                             else None, 'groups_added_or_grown': added, 'error': err})
                if err:
                    raise Exception(err)
                return result
            return wrapped
        for name in HOOK_FUNCS:
            orig = getattr(module, name, None)
            if callable(orig):
                setattr(module, name, wrap(name, orig))

    def strat_apply_all_target():
        # The faithful live path minus the singleton lock: apply_all() orchestrator, then runpy the REAL TARGET.
        module = importlib.import_module('start_safe')
        _instrument_hook_funcs(module)
        if hasattr(module, 'apply_all') and callable(module.apply_all):
            try:
                module.apply_all()
                holder['apply_all_called'] = True
            except Exception as error:
                holder['apply_all_error'] = type(error).__name__
        target = getattr(module, 'TARGET', None)
        holder['target_value'] = str(target)
        if not target or not Path(str(target)).is_file():
            raise _Blocked('TARGET_MISSING')
        runpy.run_path(str(target), run_name='__main__')

    plan = []
    if start_safe.is_file():
        plan.append(('apply_all_target', strat_apply_all_target))
        plan.append(('start_safe_main', strat_start_safe_main))
        if run_all.is_file():
            plan.append(('patched_run_all', strat_patched_run_all))
    if run_all.is_file():
        plan.append(('run_all_direct', strat_run_all_direct))

    captured = None
    for label, action in plan:
        outcome = _run_entry(holder, action, label)
        for key in ('patchers_applied_no_arg', 'target_value', 'apply_all_called', 'apply_all_error', 'hook_calls'):
            if key in holder:
                outcome[key] = holder.pop(key)
        attempts.append(outcome)
        if outcome.get('client_app'):
            captured = label
            break

    result = {'captured_strategy': captured, 'attempts': attempts}
    try:
        result['reply_source'] = scan_reply_source()
    except Exception as error:
        result['reply_source_error'] = type(error).__name__
    return result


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
    import signal
    try:  # a CPU-soft-limit hit raises instead of killing us, so we still write a receipt
        signal.signal(signal.SIGXCPU, _on_timeout)
    except Exception:
        pass
    resource.setrlimit(resource.RLIMIT_CPU, (150, 200))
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

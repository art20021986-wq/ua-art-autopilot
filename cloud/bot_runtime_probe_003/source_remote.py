"""BOTRT3 runtime probe (read-only): introspect the app the LIVE launcher (run_all.py) actually builds.

BOTRT-001/002 measured lead_bot.build_application() in isolation (start_link wins at group -4) and proved the live bot
was restarted on the installed fix (GROUPLINK2-INSTALL restart=running, live_verify PASS). Yet the live bot still answers
a group /start with the storefront. So the app that run_all.py assembles must differ from build_application(). This probe
imports run_all with every network start neutralised (run_polling / run_webhook / Updater.start_* / asyncio.run → no-op)
BEFORE the import, captures the Application that run_all builds (via a patched ApplicationBuilder.build, or an exposed
builder function — never by running main()), and reports its /start handler order next to a fresh build_application().
Only handler groups, callback names and booleans are reported — no source, no tokens, no chat content. remote_write_count
is always 0. If run_all builds the app only inside main() (not reachable without starting the bot), it STOPS and says so.
"""
import argparse
import datetime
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
    if type(handler).__name__ != 'ConversationHandler':
        return []
    names = []
    for entry in (getattr(handler, 'entry_points', None) or ()):
        if _is_start_command(entry):
            names.append(getattr(getattr(entry, 'callback', None), '__name__', '?'))
    return names


def introspect(app):
    """The /start picture of one Application: groups, every /start handler with its group, and who wins."""
    handlers = getattr(app, 'handlers', {}) or {}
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
    return {'groups': sorted(int(g) for g in handlers), 'slash_start': slash,
            'start_link_group': start_link_group, 'start_link_registered': start_link_group is not None,
            'first_slash_group': slash[0]['group'] if slash else None,
            'first_slash_callback': slash[0]['callback'] if slash else None,
            'start_link_wins': bool(slash) and start_link_group is not None
            and start_link_group == slash[0]['group'] and slash[0].get('callback') == 'start_link'}


def _neutralise():
    """Make every bot start a no-op BEFORE run_all is imported, so the import cannot poll or open a second session."""
    import asyncio
    import telegram.ext as te

    def _noop(*a, **k):
        return None

    async def _anoop(*a, **k):
        return None

    for cls, attr, fn in (('Application', 'run_polling', _noop), ('Application', 'run_webhook', _noop),
                          ('Application', 'initialize', _anoop), ('Application', 'start', _anoop),
                          ('Updater', 'start_polling', _anoop), ('Updater', 'start_webhook', _anoop)):
        target = getattr(te, cls, None)
        if target is not None and hasattr(target, attr):
            setattr(target, attr, fn)
    asyncio.run = _noop  # a module-level asyncio.run(main()) becomes a no-op


def _capture_builder():
    """Patch ApplicationBuilder.build to record every Application built during the import; return the record list."""
    import telegram.ext as te
    built = []
    builder = getattr(te, 'ApplicationBuilder', None)
    if builder is not None and hasattr(builder, 'build'):
        original = builder.build

        def _recording(self, *a, **k):
            app = original(self, *a, **k)
            built.append(app)
            return app
        builder.build = _recording
    return built


def report():
    if str(HOME) not in sys.path:
        sys.path.insert(0, str(HOME))
    value = {'status': 'PASS', 'now': stamp(time.time())}

    # Fresh build for comparison (same as BOTRT-001/002).
    try:
        import lead_bot
        value['fresh_build'] = introspect(lead_bot.build_application())
    except Exception as error:
        value['fresh_build'] = {'error': type(error).__name__ + ':' + str(error)[:120]}

    # Neutralise network starts, then import run_all and capture whatever Application it builds.
    _neutralise()
    built = _capture_builder()
    stage = 'import'
    try:
        import importlib
        run_all = importlib.import_module('run_all')
        app = built[-1] if built else None
        source = 'module_import' if app is not None else None
        # If nothing was built at import, try an exposed, plain (non-coroutine) builder — never main().
        if app is None:
            import inspect
            for attr in ('build_application', 'build', 'make_app', 'create_app', 'application', 'app'):
                candidate = getattr(run_all, attr, None)
                if candidate is None:
                    continue
                if hasattr(candidate, 'handlers'):           # already an Application instance
                    app, source = candidate, 'module_attr:' + attr
                    break
                if callable(candidate) and not inspect.iscoroutinefunction(candidate):
                    stage = 'call:' + attr
                    candidate()
                    if built:
                        app, source = built[-1], 'builder:' + attr
                        break
        value['run_all_builders_seen'] = len(built)
        value['run_all_app_source'] = source
        if app is None:
            value.update(status='STOP', stop='RUN_ALL_APP_ONLY_IN_MAIN',
                         note='run_all builds no Application at import and exposes no plain builder; not reachable without starting the bot')
            return value
        value['live_build'] = introspect(app)
    except Exception as error:
        value.update(status='STOP', stop='RUN_ALL_IMPORT_FAILED',
                     stage=stage, error=type(error).__name__ + ':' + str(error)[:160])
        return value

    fresh, live = value.get('fresh_build', {}), value['live_build']
    value['matches_fresh'] = (isinstance(fresh, dict) and fresh.get('slash_start') == live.get('slash_start'))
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

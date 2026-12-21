"""DELIVPROBE read-only probe: why do auto-search cars reach NOBODY?

Root hypothesis (from source of the live client bot): ua_lot_alerts_bot.register(app) only schedules the two delivery
jobs (ua-lot-alerts-004 every 600s, ua-lot-alerts-fresh-001 every 60s) when app.job_queue is not None; otherwise it logs
'нет job_queue — авто в группы не отправляются' and returns, so NO client ever receives cars. These are in-process PTB
JobQueue jobs, not PythonAnywhere scheduled tasks, so they cannot be read from the PA task list — only by reproducing the
build. This probe, in a bounded TEMPORARY task (removed after its receipt), reproduces the live assembly with
lead_bot.build_application() in THIS temp process and reports, read-only:
  (1) app.job_queue is None?
  (2) are ua-lot-alerts-004 / ua-lot-alerts-fresh-001 scheduled on that app's job_queue?
  (3) telegram version + whether telegram.ext.JobQueue and apscheduler import (the [job-queue] extra);
  (4) is the LIVE bot process (start_safe.py / run_all.py) alive, and when did it start;
  (5) counts of the two warning strings in any /home/Carix log file (no log line is emitted — counts only);
  (6) per linked group: chat_id, number of requests, total cars posted (posted_counts) — counts only.
It NEVER touches, restarts or connects the live bot: it only constructs a fresh Application object and reads attributes.
Nothing is sent or written. remote_write_count is always 0. Only versions / booleans / counts / ids / exception-type
names are reported — no tokens, no names, no phones, no chat content, no source.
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
LAUNCHERS = ('start_safe.py', 'run_all.py')
DELIVERY_JOBS = ('ua-lot-alerts-004', 'ua-lot-alerts-fresh-001')
WARN_NO_JQ = 'нет job_queue — авто в группы не отправляются'
WARN_NOT_CONNECTED = 'ua_lot_alerts_bot не подключён'
LOG_GLOBS = ('*.log', '*.log.*', 'logs/*.log', '*.out', '*_log.txt', 'log/*.log')


def stamp(seconds):
    if seconds is None:
        return None
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _proc_start_epoch(pid):
    """Absolute start time (epoch seconds) of a process, from /proc/<pid>/stat field 22 and /proc/stat btime."""
    try:
        clk = os.sysconf('SC_CLK_TCK')
        with open('/proc/%s/stat' % pid) as handle:
            after_comm = handle.read().rsplit(')', 1)[1].split()
        starttime_ticks = int(after_comm[19])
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
        if any(name in cmd for name in LAUNCHERS):
            start = _proc_start_epoch(pid)
            out.append({'pid': int(pid), 'cmdline': TOKEN.sub('<token>', cmd)[:200],
                        'start': stamp(start), 'start_epoch': start})
    out.sort(key=lambda row: (row['start_epoch'] is None, row['start_epoch'] or 0))
    return out


def _ptb_extra():
    out = {}
    try:
        import telegram
        out['telegram_version'] = getattr(telegram, '__version__', None)
    except Exception as error:
        out['telegram_import_error'] = type(error).__name__
    try:
        from telegram.ext import JobQueue  # noqa: F401
        out['jobqueue_importable'] = True
    except Exception as error:
        out['jobqueue_importable'] = False
        out['jobqueue_import_error'] = type(error).__name__
    try:
        import apscheduler
        out['apscheduler_present'] = True
        out['apscheduler_version'] = getattr(apscheduler, '__version__', None)
    except Exception as error:
        out['apscheduler_present'] = False
        out['apscheduler_import_error'] = type(error).__name__
    return out


def _delivery_build(build):
    """Reproduce the live assembly and read whether delivery jobs are scheduled — no start, no connect."""
    info = {}
    try:
        if build is None:
            import lead_bot
            build = lead_bot.build_application
        app = build()
        queue = getattr(app, 'job_queue', None)
        info['build_ok'] = True
        info['job_queue_is_none'] = queue is None
        if queue is not None:
            for name in DELIVERY_JOBS:
                try:
                    info['job__' + name] = bool(queue.get_jobs_by_name(name))
                except Exception as error:
                    info['job__' + name] = 'ERR:' + type(error).__name__
            try:
                info['scheduled_job_names'] = sorted({getattr(j, 'name', '?') for j in queue.jobs()})
            except Exception as error:
                info['scheduled_job_names_error'] = type(error).__name__
    except Exception as error:
        info['build_ok'] = False
        info['build_error'] = type(error).__name__ + ':' + str(error)[:160]
    return info


def _log_scan():
    """Count the two warning strings in home log files. Emits counts only — never a log line (PII-safe)."""
    seen = set()
    files = []
    for pattern in LOG_GLOBS:
        for path in glob.glob(str(HOME / pattern)):
            if path not in seen:
                seen.add(path)
                files.append(path)
    files = sorted(files)[:60]
    results = []
    for path in files:
        try:
            handle_path = Path(path)
            if handle_path.is_symlink() or not handle_path.is_file():
                continue
            size = handle_path.stat().st_size
            with open(path, 'rb') as handle:
                if size > 400 * 1024:
                    handle.seek(size - 400 * 1024)
                data = handle.read(400 * 1024 + 1)
            text = data.decode('utf-8', 'replace')
            results.append({'file': handle_path.name, 'bytes': size, 'tail_scanned': len(data),
                            'count_no_job_queue': text.count(WARN_NO_JQ),
                            'count_not_connected': text.count(WARN_NOT_CONNECTED)})
        except Exception as error:
            results.append({'file': Path(path).name, 'error': type(error).__name__})
    if not results:
        return {'status': 'log_not_located', 'searched': list(LOG_GLOBS)}
    return {'status': 'scanned', 'files': results}


def _group_posted():
    """Per linked group: chat_id (an id, not PII), request count, total cars posted. Read-only CRM query."""
    try:
        import ua_lot_alerts as alerts
        counts = alerts.posted_counts()
        groups = []
        for contact in alerts.linked():
            try:
                rids = [r['id'] for r in alerts.requests(contact_id=contact['id'])]
                groups.append({'chat_id': contact.get('chat_id'), 'requests': len(rids),
                               'posted_total': sum(int(counts.get(rid, 0)) for rid in rids)})
            except Exception as error:
                groups.append({'chat_id': contact.get('chat_id'), 'error': type(error).__name__})
        groups.sort(key=lambda row: str(row.get('chat_id')))
        return {'status': 'ok', 'linked_groups': len(groups), 'groups': groups}
    except Exception as error:
        return {'status': 'error', 'error': type(error).__name__ + ':' + str(error)[:120]}


def report(build=None):
    if str(HOME) not in sys.path:
        sys.path.insert(0, str(HOME))
    value = {'status': 'PASS', 'now': stamp(time.time())}
    value['ptb'] = _ptb_extra()                         # (3)
    value['delivery_build'] = _delivery_build(build)    # (1) (2)
    procs = _bot_processes(os.getpid())                 # (4)
    value['bot_processes'] = procs
    value['bot_running'] = any(any(name in p['cmdline'] for name in LAUNCHERS) for p in procs)
    value['log_scan'] = _log_scan()                     # (5)
    value['groups'] = _group_posted()                   # (6)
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
        value = {'status': 'FAIL', 'error': type(error).__name__ + ':' + str(error)[:160]}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=0)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

"""DELIVPROBE read-only probe: why do auto-search cars reach NOBODY?

The first run (20261221) DISPROVED the job_queue hypothesis: a fresh lead_bot.build_application() on PA has a job_queue
and both delivery jobs; PTB has the [job-queue] extra; neither warning string appears in any log. This extended run keeps
those checks and adds, still strictly read-only, the three reads that separate the two surviving hypotheses:
  H-STALE  the live long-running bot process runs OLD code / a different assembly, so the jobs are not really firing;
  H-NOMATCH the jobs fire but find no matching lots to post.
Added reads:
  (a) count and tail the bot's own 'автопоиск:' log lines (activity, 'отправлено сообщений', 'проверка не прошла',
      'новые поиски не отправлены', 'группа подключена к клиенту') — recent activity means the live job IS firing;
  (b) mtime + sha256 of ua_lot_alerts_bot.py / run_all.py / start_safe.py / lead_bot.py (H-STALE: a process older than
      the newest of these is stale) — the live task's start/expiry is read by the controller from the PA API;
  (c) a match audit: for every linked group and request, how many published lots match now (found) and how many are not
      yet posted (unposted) — unposted>0 with 0 delivered points away from H-NOMATCH.
It NEVER touches, restarts or connects the live bot: it only constructs a fresh Application object and reads attributes
and CRM/lots read-only. Nothing is sent or written. remote_write_count is always 0. Only versions / booleans / counts /
ids / mtimes / sha256 / exception-type names, and redacted 'автопоиск:' log lines (which by code carry no name or phone),
are reported — no tokens, no phones, no names, no chat content, no source.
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
CODE_FILES = ('ua_lot_alerts_bot.py', 'run_all.py', 'start_safe.py', 'lead_bot.py')
ALWAYSON_LOG = HOME / 'files/var/log/alwayson-log-266084.log'  # the live client-bot (266084) stdout/stderr log
OWNER_CONTACT_ID = 2  # CRM row id of the owner's contact (an id, not PII) — audited even if his group is not linked
ALWAYSON_MARKERS = {
    'autopoisk': 'автопоиск:', 'scheduler_started': 'Scheduler started', 'application_started': 'Application started',
    'no_job_queue': WARN_NO_JQ, 'not_connected': WARN_NOT_CONNECTED, 'check_fail': 'проверка не прошла',
    'sent': 'отправлено сообщений', 'bound': 'группа подключена к клиенту'}
AUTO = 'автопоиск:'
AUTO_MARKERS = {'sent': 'отправлено сообщений', 'check_fail': 'проверка не прошла',
                'fresh_fail': 'новые поиски не отправлены', 'bound': 'группа подключена к клиенту',
                'no_job_queue': WARN_NO_JQ, 'photo': 'фото лота'}
_REDACT = (TOKEN, re.compile(r'\+?\d{9,}'), re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]+'))


def stamp(seconds):
    if seconds is None:
        return None
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _redact(line):
    text = line
    for pattern in _REDACT:
        text = pattern.sub('<x>', text)
    return text.strip()[:220]


def _proc_start_epoch(pid):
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
    """Count warning + 'автопоиск:' activity in home log files, and tail recent 'автопоиск:' lines (redacted)."""
    seen, files = set(), []
    for pattern in LOG_GLOBS:
        for path in glob.glob(str(HOME / pattern)):
            if path not in seen:
                seen.add(path)
                files.append(path)
    files = sorted(files)[:60]
    results, tails = [], []
    for path in files:
        try:
            handle_path = Path(path)
            if handle_path.is_symlink() or not handle_path.is_file():
                continue
            size = handle_path.stat().st_size
            with open(path, 'rb') as handle:
                if size > 800 * 1024:
                    handle.seek(size - 800 * 1024)
                data = handle.read(800 * 1024 + 1)
            text = data.decode('utf-8', 'replace')
            entry = {'file': handle_path.name, 'bytes': size, 'tail_scanned': len(data),
                     'count_no_job_queue': text.count(WARN_NO_JQ),
                     'count_not_connected': text.count(WARN_NOT_CONNECTED),
                     'count_autopoisk': text.count(AUTO)}
            for key, needle in AUTO_MARKERS.items():
                entry['auto_' + key] = text.count(needle)
            results.append(entry)
            if AUTO in text:
                auto_lines = [ln for ln in text.splitlines() if AUTO in ln]
                for ln in auto_lines[-3:]:
                    tails.append({'file': handle_path.name, 'line': _redact(ln)})
        except Exception as error:
            results.append({'file': Path(path).name, 'error': type(error).__name__})
    if not results:
        return {'status': 'log_not_located', 'searched': list(LOG_GLOBS)}
    return {'status': 'scanned', 'files': results, 'autopoisk_tail': tails[-16:]}


def _alwayson_log():
    """Read the live bot's always-on logfile (shared home FS): marker counts + last matching line per marker (redacted).

    'Scheduler started' / 'Application started' timestamps = the live bot's last (re)start → H-STALE verdict vs code mtime.
    'автопоиск:' presence/recency = whether the delivery job has been firing. Only redacted framework/autopoisk lines are
    emitted (no arbitrary log content), so no tokens / phones / names leak.
    """
    path = ALWAYSON_LOG
    try:
        if path.is_symlink() or not path.is_file():
            return {'status': 'not_found', 'path': path.name}
        size = path.stat().st_size
        with open(path, 'rb') as handle:
            if size > 1200 * 1024:
                handle.seek(size - 1200 * 1024)
            data = handle.read(1200 * 1024 + 1)
        text = data.decode('utf-8', 'replace')
        lines = text.splitlines()
        out = {'status': 'read', 'file': path.name, 'bytes': size, 'tail_scanned': len(data),
               'mtime': stamp(path.stat().st_mtime), 'markers': {}}
        for key, needle in ALWAYSON_MARKERS.items():
            hits = [ln for ln in lines if needle in ln]
            info = {'count': len(hits)}
            if hits:
                info['last'] = _redact(hits[-1])
            out['markers'][key] = info
        out['last_line'] = _redact(lines[-1]) if lines else None
        return out
    except Exception as error:
        return {'status': 'error', 'path': path.name, 'error': type(error).__name__}


def _code_state():
    """mtime + sha256 + bytes of the live launcher/bot code files (H-STALE: process older than newest mtime is stale)."""
    out = {}
    for name in CODE_FILES:
        path = HOME / name
        try:
            if not path.is_file():
                out[name] = {'present': False}
                continue
            raw = path.read_bytes()
            out[name] = {'present': True, 'mtime': stamp(path.stat().st_mtime), 'mtime_epoch': path.stat().st_mtime,
                         'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}
        except Exception as error:
            out[name] = {'present': True, 'error': type(error).__name__}
    mtimes = [v['mtime_epoch'] for v in out.values() if isinstance(v, dict) and v.get('mtime_epoch')]
    out['newest_code_mtime'] = stamp(max(mtimes)) if mtimes else None
    return out


def _match_audit():
    """Per linked group/request: matching published lots (found) and not-yet-posted (unposted). Counts only."""
    try:
        import ua_lot_alerts as alerts
        import ua_lot_sources as sources
        try:
            import ua_bid_chat as bids
        except Exception:
            bids = None
        lots = sources.lots()
        targets = {}
        for client in alerts.linked():
            targets[client['id']] = client
        try:
            owner = alerts.contact(OWNER_CONTACT_ID)      # the owner's contact, audited even if his group is not linked
            if owner:
                targets.setdefault(owner['id'], owner)
        except Exception:
            pass
        out = []
        for _cid, client in sorted(targets.items()):
            purchase = alerts.is_purchase(client)
            rows = []
            for index, request in enumerate(alerts.requests(contact_id=client['id'])):
                rule = request['criteria']
                try:
                    found = [lot for lot in lots if alerts.matches(rule, lot)
                             and (not purchase or (bids is not None and bids.eligible(rule, lot)))]
                    unposted = alerts.unposted(request['id'], [lot['key'] for lot in found])
                    rows.append({'request_index': index, 'welcomed': bool(request.get('welcomed')),
                                 'found': len(found), 'unposted': len(unposted)})
                except Exception as error:
                    rows.append({'request_index': index, 'error': type(error).__name__})
            out.append({'contact_id': _cid, 'chat_id': client.get('chat_id'),
                        'has_group': client.get('chat_id') is not None, 'is_purchase': purchase, 'requests': rows})
        out.sort(key=lambda row: row.get('contact_id'))
        linked = sum(1 for row in out if row['has_group'])
        return {'status': 'ok', 'published_lots': len(lots), 'linked_groups': linked, 'audited': len(out), 'groups': out}
    except Exception as error:
        return {'status': 'error', 'error': type(error).__name__ + ':' + str(error)[:120]}


def report(build=None):
    if str(HOME) not in sys.path:
        sys.path.insert(0, str(HOME))
    value = {'status': 'PASS', 'now': stamp(time.time())}
    value['ptb'] = _ptb_extra()                         # (3)
    value['delivery_build'] = _delivery_build(build)    # (1) (2)
    procs = _bot_processes(os.getpid())                 # (4) inconclusive here (PA always-on containers are isolated)
    value['bot_processes'] = procs
    value['bot_running'] = any(any(name in p['cmdline'] for name in LAUNCHERS) for p in procs)
    value['bot_processes_note'] = 'PA always-on tasks are isolated containers; this /proc view cannot see the live bot'
    value['log_scan'] = _log_scan()                     # (5) home-dir logs (bot runtime log is the always-on logfile)
    value['alwayson_log'] = _alwayson_log()             # (a) live bot log: job activity + last restart (H-STALE)
    value['code_state'] = _code_state()                 # (b)
    value['match_audit'] = _match_audit()               # (c) (6) linked groups + owner contact
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.run):
        raise SystemExit('RUN_ID')
    resource.setrlimit(resource.RLIMIT_CPU, (120, 140))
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

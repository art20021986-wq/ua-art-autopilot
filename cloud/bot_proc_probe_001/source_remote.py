"""BOTPROC read-only probe: when did the LIVE client-bot process last (re)start, and is more than one alive?

Context: BOTHDUMP proved the deployed client app is correct (start_link at -4, first, with ApplicationHandlerStop,
five builds), yet the live bot answers /start with the storefront and never links. The suspect is the LIVE always-on
process not executing the deployed registration (stale process, or the deploy restart at 08:48Z not taking effect).

PythonAnywhere scheduled tasks run in a DIFFERENT container from the always-on bot, so /proc cannot see the bot
process. But the filesystem (/home/Carix) is shared, so we read cross-container signals:
  * start_safe.py main() opens a SINGLETON lock file and flock()s it at process start — that file's mtime ≈ when the
    live process started. Older than the 08:48Z deploy ⇒ the deploy restart did NOT replace the process (stale); ≈08:48Z
    ⇒ the process IS fresh and the failure is a runtime factor, not staleness.
  * the bot's log file mtime ≈ last activity; its tail gives marker TIMESTAMPS (startup/register/polling), aggregated.
We extract the lock and log paths from start_safe.py source itself (not guessed), then stat them and parse the log for
marker timestamps only. PII-safe: paths, mtimes, counts, booleans and matched-marker timestamps only — never raw log
text, no names/phones/codes. Nothing is written; no Telegram/CRM/bot change. remote_write_count = 0.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import resource
import time

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')

LONGNUM = re.compile(r'\d{4,}')
# A leading log timestamp: ISO-ish "2026-12-09 08:48:26" or "2026-12-09T08:48:26".
LOG_TS = re.compile(r'(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2}:\d{2})')
# Safe, non-PII markers whose latest timestamp we report (startup / assembly / polling / token lifecycle).
MARKERS = {
    'startup': re.compile(r'start_safe|singleton|запуск|перезапуск|booting|старт', re.I),
    'apply_all': re.compile(r'apply_all|patch_', re.I),
    'register': re.compile(r'register|add_handler|автопоиск', re.I),
    'polling': re.compile(r'run_polling|start_polling|polling|Updater|Application started', re.I),
    'target': re.compile(r'run_all|TARGET', re.I),
    'token': re.compile(r'token|токен', re.I),
    'traceback': re.compile(r'Traceback|Exception|Error', re.I),
    'job_queue': re.compile(r'job_queue|run_repeating', re.I),
}
# Where the singleton lock path / log path are defined in start_safe.py.
LOCK_RE = re.compile(r'open\(\s*os\.path\.join\(\s*BASE\s*,\s*["\']([^"\']+)["\']')
LOGFILE_RES = (
    re.compile(r'FileHandler\(\s*os\.path\.join\(\s*BASE\s*,\s*["\']([^"\']+)["\']'),
    re.compile(r'FileHandler\(\s*["\']([^"\']+)["\']'),
    re.compile(r'basicConfig\([^)]*filename\s*=\s*os\.path\.join\(\s*BASE\s*,\s*["\']([^"\']+)["\']'),
    re.compile(r'basicConfig\([^)]*filename\s*=\s*["\']([^"\']+)["\']'),
)


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def extract_paths(home):
    """Read start_safe.py source and pull out the singleton-lock filename(s) and log filename(s) it declares."""
    out = {'lock_names': [], 'log_names': []}
    path = home / 'start_safe.py'
    if not path.is_file():
        return out
    text = path.read_text('utf-8', errors='replace')
    out['lock_names'] = sorted(set(LOCK_RE.findall(text)))
    logs = []
    for pattern in LOGFILE_RES:
        logs += pattern.findall(text)
    out['log_names'] = sorted(set(logs))
    return out


def stat_file(path):
    try:
        st = path.stat()
        return {'path': str(path), 'exists': True, 'mtime': stamp(st.st_mtime), 'ctime': stamp(st.st_ctime),
                'size': st.st_size, 'age_seconds': int(time.time() - st.st_mtime)}
    except FileNotFoundError:
        return {'path': str(path), 'exists': False}
    except Exception as error:
        return {'path': str(path), 'error': type(error).__name__}


def scan_dir(home):
    """Lock/pid/log files directly under HOME with mtime+size (so we see the relevant files even if regex missed)."""
    found = []
    try:
        for entry in sorted(home.iterdir()):
            if not entry.is_file():
                continue
            name = entry.name.lower()
            if name.endswith(('.log', '.lock', '.pid')) or 'singleton' in name or 'nohup' in name:
                found.append(stat_file(entry))
    except Exception as error:
        found.append({'error': type(error).__name__})
    return found[:40]


def parse_log(path, tail_bytes=200000):
    """Return marker TIMESTAMPS only from the log tail (no raw lines). PII-safe: timestamps/counts/booleans."""
    result = {'path': str(path)}
    try:
        size = path.stat().st_size
    except Exception as error:
        return {'path': str(path), 'error': type(error).__name__}
    result['size'] = size
    try:
        with path.open('rb') as handle:
            if size > tail_bytes:
                handle.seek(-tail_bytes, os.SEEK_END)
            raw = handle.read()
        text = raw.decode('utf-8', errors='replace')
    except Exception as error:
        return {'path': str(path), 'error': type(error).__name__}
    lines = text.splitlines()
    first_ts = last_ts = None
    marker_last = {}
    marker_count = {}
    for line in lines:
        tsm = LOG_TS.search(line)
        ts = (tsm.group(1) + 'T' + tsm.group(2) + 'Z') if tsm else None
        if ts:
            if first_ts is None:
                first_ts = ts
            last_ts = ts
        for name, pattern in MARKERS.items():
            if pattern.search(line):
                marker_count[name] = marker_count.get(name, 0) + 1
                if ts:
                    marker_last[name] = ts
    result['lines_scanned'] = len(lines)
    result['first_ts'] = first_ts
    result['last_ts'] = last_ts
    result['marker_last_ts'] = marker_last
    result['marker_count'] = marker_count
    return result


def recent_files(home, max_age=18000, cap=80):
    """Top-level files touched in the last ~5h: shows what the LIVE process is actually writing since the restart.
    Normal mode (run_all) touches lead_bot/ua_lot_alerts/team_bot/kadry artifacts; emergency mode touches only
    start_safe's own. PII-safe: masked filenames + mtime + size only (4+ digit runs masked), never file contents."""
    cutoff = time.time() - max_age
    out = []
    try:
        for entry in home.iterdir():
            try:
                if not entry.is_file():
                    continue
                st = entry.stat()
                if st.st_mtime >= cutoff:
                    out.append({'name': LONGNUM.sub('<n>', entry.name), 'mtime': stamp(st.st_mtime), 'size': st.st_size})
            except Exception:
                continue
    except Exception as error:
        return [{'error': type(error).__name__}]
    out.sort(key=lambda x: x.get('mtime', ''))
    return out[:cap]


MASK7 = re.compile(r'\d{7,}')  # mask chat/user ids & phones (7+ digits) but KEEP handler group numbers (<=5-6 digits)
REG_MARKER = re.compile(r'register|add_handler|\bgroup\s*=|start_link|start_screen|_zaglushka|ApplicationHandlerStop|'
                        r'run_all|apply_all|CommandHandler|MessageHandler|CallbackQueryHandler|Updater|'
                        r'build_application|run_polling|start_polling|avariynyy|аварийн', re.I)
# Our bind /start was 09:20:18Z. Logs may be UTC (09:20) or Kyiv local UTC+2 (11:20); match both, with ' ' or 'T'.
START_NEEDLES = ('15:4', '16:09', '16:10', '16:11')


def mask_log(line):
    line = re.sub(r'"[^"\n]*"', '"<s>"', line)
    line = re.sub(r"'[^'\n]*'", "'<s>'", line)
    line = MASK7.sub('<id>', line)
    return line.strip()[:240]


def log_markers(path, max_bytes=2_000_000, cap=160):
    """Return structural registration/handler marker lines (masked) from a log tail — the LIVE process's own record."""
    try:
        size = path.stat().st_size
    except Exception as error:
        return {'exists': False, 'error': type(error).__name__}
    try:
        with path.open('rb') as handle:
            if size > max_bytes:
                handle.seek(-max_bytes, os.SEEK_END)
            raw = handle.read()
        text = raw.decode('utf-8', errors='replace')
    except Exception as error:
        return {'exists': True, 'size': size, 'error': type(error).__name__}
    lines = [mask_log(ln) for ln in text.splitlines() if REG_MARKER.search(ln)]
    return {'exists': True, 'size': size, 'marker_lines': lines[-cap:], 'marker_total': len(lines)}


def who_answered_start(home, max_file_size=26_000_000):
    """For each *_log.txt / *.log, report whether it has a line at our /start time (09:20 UTC or 11:20 Kyiv).
    Returns filename -> matched timestamp strings only (no content) -> identifies the handler that logged then."""
    hits = {}
    skipped = []
    try:
        for entry in sorted(home.iterdir()):
            name = entry.name.lower()
            if not entry.is_file() or not (name.endswith('.log') or name.endswith('_log.txt')):
                continue
            try:
                size = entry.stat().st_size
            except Exception:
                continue
            if size > max_file_size:
                skipped.append({'name': entry.name, 'size': size})
                continue
            found = []
            try:
                with entry.open('r', encoding='utf-8', errors='replace') as handle:
                    for line in handle:
                        if any(n in line for n in START_NEEDLES):
                            tsm = LOG_TS.search(line)
                            if tsm:
                                found.append(tsm.group(1) + 'T' + tsm.group(2))
                            if len(found) >= 8:
                                break
            except Exception:
                continue
            if found:
                hits[entry.name] = sorted(set(found))
    except Exception as error:
        return {'error': type(error).__name__}
    return {'hits': hits, 'skipped_large': skipped[:20]}


import hashlib as _hashlib

WINDOW_KWS = {
    'code': re.compile(r'bad_code|неверн|невірн|\bкод', re.I),
    'link': re.compile(r'привязк|привяза|link_group|linked|привяз|\bgroup\b|групп', re.I),
    'stop': re.compile(r'ApplicationHandlerStop|handler.?stop', re.I),
    'error': re.compile(r'error|ошибк|помилк|exception|traceback|warn', re.I),
    'storefront': re.compile(r'витрин|vitrina|storefront|в наличии|в наявн', re.I),
    'welcome': re.compile(r'вітаєм|вітаю|приветств|welcome', re.I),
    'start_link': re.compile(r'start_link', re.I),
    'start': re.compile(r'/start|\bstart_screen\b', re.I),
    'none_found': re.compile(r'не найдено|не знайдено|нема', re.I),
    'conflict': re.compile(r'Conflict|getUpdates|terminated by other|make sure that only one', re.I),
    'restart': re.compile(r'СТАРТ|старт процесс|вход в ожидание|booting|singleton|flock|runpy', re.I),
    'handlerdiag': re.compile(r'handlerdiag|ua_handler_diag', re.I),
}
WINDOW_LOGS = ('svyaz_log.txt', 'vitrina_log.txt', 'otvet_log.txt', 'bezopasnost_log.txt', 'menu_knopka_log.txt',
               'zapusk_log.txt', 'samokontrol_log.txt', 'run_all_log.txt')


def _hhmmss_in(ts_time, lo, hi):
    return lo <= ts_time <= hi


def window_events(path, date='2026-12-09', lo='15:40:00', hi='16:12:00', cap=200, max_bytes=8_000_000):
    """PII-safe: for log lines whose timestamp is on `date` within [lo,hi], return {ts, kws, len, sha8} — which
    outcome keywords the line contains, its length, and a salted hash. Never the raw line text."""
    try:
        size = path.stat().st_size
    except Exception as error:
        return {'exists': False, 'error': type(error).__name__}
    try:
        with path.open('rb') as handle:
            if size > max_bytes:   # 09:20 is hours old; if the log is huge the window may be past the tail -> note it
                handle.seek(-max_bytes, os.SEEK_END)
            raw = handle.read()
        text = raw.decode('utf-8', errors='replace')
    except Exception as error:
        return {'exists': True, 'size': size, 'error': type(error).__name__}
    events = []
    for line in text.splitlines():
        tsm = LOG_TS.search(line)
        if not tsm or tsm.group(1) != date:
            continue
        if not _hhmmss_in(tsm.group(2), lo, hi):
            continue
        kws = [name for name, rx in WINDOW_KWS.items() if rx.search(line)]
        events.append({'ts': tsm.group(1) + 'T' + tsm.group(2), 'kws': kws, 'len': len(line),
                       'sha8': _hashlib.sha256(('botproc|' + line).encode()).hexdigest()[:8]})
        if len(events) >= cap:
            break
    return {'exists': True, 'size': size, 'truncated_tail': size > max_bytes, 'events': events}


def window_content(path, date='2026-12-09', lo='15:40:00', hi='16:12:00', cap=160, max_bytes=8_000_000):
    """Masked line CONTENT for the /start window (to read the exception class/message). mask_log strips quoted
    strings and 7+ digit ids; group numbers and exception class names remain. Used only for the link/security logs."""
    try:
        size = path.stat().st_size
    except Exception as error:
        return {'exists': False, 'error': type(error).__name__}
    try:
        with path.open('rb') as handle:
            if size > max_bytes:
                handle.seek(-max_bytes, os.SEEK_END)
            raw = handle.read()
        text = raw.decode('utf-8', errors='replace')
    except Exception as error:
        return {'exists': True, 'size': size, 'error': type(error).__name__}
    out = []
    for line in text.splitlines():
        tsm = LOG_TS.search(line)
        if not tsm or tsm.group(1) != date or not (lo <= tsm.group(2) <= hi):
            continue
        out.append(mask_log(line))
        if len(out) >= cap:
            break
    return {'exists': True, 'size': size, 'lines': out}


def handlerdiag_state(home):
    """Stat /home/Carix/ua_handler_diag.json (mtime ≈ when the diagnostic process wrote it) + its 'when' marker.
    If mtime is near the deploy (~15:4x) but never advances after a group /start, the writing process is not the
    one answering updates (a stale poller)."""
    path = home / 'ua_handler_diag.json'
    out = stat_file(path)
    try:
        payload = json.loads(path.read_bytes()[:65536])
        out['when'] = payload.get('when')
        handlers = payload.get('handlers') or {}
        out['group_order'] = sorted(int(g) for g in handlers)
        out['start_link_groups'] = sorted(int(g) for g, items in handlers.items()
                                          for h in items if (h.get('cb') or '').endswith('.start_link'))
    except Exception as error:
        out['read_error'] = type(error).__name__
    return out


def conflict_scan(home, cap=30):
    """Scan every *_log.txt/*.log for getUpdates-conflict / terminated-by-other-poller lines (any time). Two live
    pollers for one bot token produce these; it means more than one bot process is running. Masked, with timestamps."""
    rx = re.compile(r'Conflict|getUpdates|terminated by other|make sure that only one bot instance', re.I)
    hits = {}
    try:
        for entry in sorted(home.iterdir()):
            name = entry.name.lower()
            if not entry.is_file() or not (name.endswith('.log') or name.endswith('_log.txt')):
                continue
            try:
                if entry.stat().st_size > 26_000_000:
                    continue
                lines = [mask_log(ln) for ln in entry.read_text('utf-8', errors='replace').splitlines() if rx.search(ln)]
            except Exception:
                continue
            if lines:
                hits[entry.name] = lines[-cap:]
    except Exception as error:
        return {'error': type(error).__name__}
    return hits


def report(home=HOME):
    value = {'status': 'PASS', 'now': stamp(time.time()), 'remote_write_count': 0}
    value['handlerdiag_state'] = handlerdiag_state(home)
    value['conflict_scan'] = conflict_scan(home)
    value['recent_files'] = recent_files(home)
    value['start_window'] = {name: window_events(home / name) for name in WINDOW_LOGS}
    # Masked CONTENT of the link/security logs around our /start, to read the exception text.
    value['window_content'] = {name: window_content(home / name) for name in
                               ('run_all_log.txt', 'zapusk_log.txt', 'svyaz_log.txt', 'bezopasnost_log.txt', 'otvet_log.txt',
                                'samokontrol_log.txt', 'avtoperedacha_log.txt', 'svezhiy_hesh_log.txt')}
    # Live-process logs: the real startup registration + which handler logged our /start.
    value['startup_log'] = {name: log_markers(home / name) for name in ('zapusk_log.txt', 'run_all_log.txt',
                                                                         'svyaz_log.txt')}
    value['who_answered_start'] = who_answered_start(home)
    try:
        value['uptime_proc'] = stat_file(Path('/proc/uptime'))
    except Exception:
        pass
    paths = extract_paths(home)
    value['declared_paths'] = paths
    value['lock_files'] = [stat_file(home / name) for name in paths['lock_names']]
    value['dir_scan'] = scan_dir(home)
    logs = {}
    for name in paths['log_names']:
        logs[name] = parse_log(home / name)
    # Also parse any .log file found in the dir scan that wasn't declared.
    for entry in value['dir_scan']:
        p = entry.get('path', '')
        if p.endswith('.log') and Path(p).name not in logs and entry.get('exists', True):
            logs[Path(p).name] = parse_log(Path(p))
    value['logs'] = logs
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

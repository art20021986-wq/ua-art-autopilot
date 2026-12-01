"""Read-only probe on the server for SEO-TOP10 «під ключ» edits (owner «Да» 01.12: title, description, price section).

Reads only: the sanitized full source of ua_seo_landings.py, ua_seo_index.py, ua_seo_sitemap.py, ua_seo_catalog.py,
ua_seo_order_models.py and every server .py that names the «під ключ» hub page or its texts, the .py files changed
since 2026-11-26 (size, time, hash) and marker line numbers. No CRM read, nothing written outside this run's own receipt.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import resource

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')
MAX_SOURCE = 2 * 1024 * 1024
MAX_TOTAL = 7 * 1024 * 1024
SINCE = datetime.datetime(2026, 11, 26, tzinfo=datetime.timezone.utc).timestamp()
ALWAYS = ('ua_seo_landings.py', 'ua_seo_index.py', 'ua_seo_sitemap.py', 'ua_seo_catalog.py', 'ua_seo_order_models.py')
MARKERS = ('hub_title', 'hub_desc', 'includes', 'avto-z-korei-do-kyieva-pid-kluch', 'seo/gu', 'hreflang', 'ua_seo_landings')
FULL_MARKERS = ('hub_title', 'avto-z-korei-do-kyieva-pid-kluch', 'У ціну входить')
SKIP_DIRS = {'backups', 'backup', 'autopilot_inbox', 'node_modules', 'staroe', '__pycache__', 'opt', 'foto', 'archive',
             'sandbox', 'video', 'site'}
SECRET = re.compile(r'(?i)(token|password|passwd|secret|api_key|api_hash|authorization|private_key)\w*\s*[\'"]?\s*[:=]'
                    r'|\b\d{6,12}:[A-Za-z0-9_-]{25,}\b|-----BEGIN')
LONG_NUMBER = re.compile(r'(?<!\d)\+?\d[\d\s()-]{8,}\d(?!\d)')
EMAIL = re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]+')
URL = re.compile(r'https?://[^\s\'"<>)]+')
PUBLIC_HOSTS = re.compile(r'https?://(?:www\.)?(?:uaart\.com\.ua|schema\.org)(?:[/\'"\s]|$)')
DATE_IN_NUMBER = re.compile(r'\s*20\d\d-\d\d-\d\d(?:[ T]\d\d)?\s*')
def sanitized_line(line):
    if SECRET.search(line):
        return '[REDACTED]'
    line = URL.sub(lambda m: m.group(0) if PUBLIC_HOSTS.match(m.group(0) + ' ') else '[URL]', line)
    line = EMAIL.sub('[EMAIL]', line)
    return LONG_NUMBER.sub(lambda m: m.group(0) if DATE_IN_NUMBER.fullmatch(m.group(0)) else '[N]', line)


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def text_of(path):
    if not path.is_file() or path.is_symlink() or path.stat().st_size > MAX_SOURCE:
        return None
    return path.read_bytes().decode('utf-8', 'replace')


def python_files():
    paths = list(HOME.glob('*.py')) + list(HOME.glob('*/*.py')) + list(HOME.glob('*/*/*.py'))
    for path in sorted(set(paths)):
        relative = path.relative_to(HOME)
        if any(part.startswith('.') or part in SKIP_DIRS or part.startswith('spec_') for part in relative.parts[:-1]):
            continue
        yield str(relative), path


def scan():
    files, sources, total = {}, {}, 0
    for name, path in python_files():
        text = text_of(path)
        if text is None:
            continue
        lines = text.splitlines()
        hits = {m: [n + 1 for n, line in enumerate(lines) if m in line][:60] for m in MARKERS if m in text}
        changed = path.stat().st_mtime >= SINCE
        wanted = name in ALWAYS or any(m in text for m in FULL_MARKERS)
        if not changed and not wanted:
            continue
        files[name] = {'bytes': path.stat().st_size, 'mtime': stamp(path.stat().st_mtime), 'changed_since_26_11': changed,
                       'sha256': hashlib.sha256(text.encode()).hexdigest(), 'hits': hits}
        if wanted:
            source = '\n'.join(sanitized_line(x) for x in lines)
            if total + len(source.encode()) <= MAX_TOTAL:
                total += len(source.encode())
                sources[name] = source
    return files, sources


def report():
    value = {'status': 'PASS', 'now': stamp(datetime.datetime.now(datetime.timezone.utc).timestamp())}
    for key, call in (('scan', scan),):
        try:
            value[key] = call()
        except Exception as error:
            value[key] = {'error': type(error).__name__ + ':' + LONG_NUMBER.sub('[N]', str(error))[:160]}
    if isinstance(value['scan'], tuple):
        value['files'], value['full_sources'] = value.pop('scan')
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.run):
        raise SystemExit('RUN_ID')
    resource.setrlimit(resource.RLIMIT_CPU, (120, 130))
    work = HERE / 'runs' / args.run
    work.mkdir(parents=True, exist_ok=True, mode=0o700)
    receipt = work / 'receipt-probe.json'
    if receipt.exists():
        return 0
    try:
        value = report()
    except Exception as error:
        value = {'status': 'FAIL', 'error': type(error).__name__ + ':' + LONG_NUMBER.sub('[N]', str(error))[:160]}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=0)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

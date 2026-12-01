"""Read-only probe on the server: is the work Telegram account connected (coordinator 01.12, owner connected it).

Reads only: flags of auction_clients/work_telegram.json (session present, pending code, file mode), the format of
telegram_api.txt, the Telethon vendor folder, and get_me with the stored session (authorized, is bot). The report never
holds the session, phone, name, api_id or api_hash. Nothing is written outside this run's own receipt.
"""
import argparse
import asyncio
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
TIMEOUT = 40


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def store():
    path = HOME / 'auction_clients' / 'work_telegram.json'
    if not path.is_file():
        return {'exists': False}, ''
    value = json.loads(path.read_text(encoding='utf-8'))
    value = value if isinstance(value, dict) else {}
    pending = value.get('pending') or {}
    info = {'exists': True, 'mode': oct(path.stat().st_mode & 0o777), 'mtime': stamp(path.stat().st_mtime),
            'session_present': bool(value.get('session')), 'name_present': bool(value.get('name')),
            'keys': sorted(value), 'pending': bool(pending),
            'pending_valid': bool(pending) and pending.get('until', 0) > time.time()}
    return info, str(value.get('session') or '')


def api():
    path = HOME / 'telegram_api.txt'
    try:
        lines = [x.strip() for x in path.read_text(encoding='utf-8').splitlines() if x.strip()]
    except OSError:
        return {'present': False}, None
    ok = len(lines) == 2 and lines[0].isdigit() and bool(re.fullmatch(r'[0-9a-f]{32}', lines[1]))
    return {'present': True, 'format_ok': ok}, ((int(lines[0]), lines[1]) if ok else None)


def me(session, keys):
    vendor = HOME / 'vendor' / 'telethon'
    if not vendor.is_dir():
        return {'vendor': False}
    sys.path.insert(0, str(vendor))
    from telethon import TelegramClient
    from telethon.sessions import StringSession

    async def work():
        client = TelegramClient(StringSession(session), keys[0], keys[1], receive_updates=False)
        await client.connect()
        try:
            if not await client.is_user_authorized():
                return {'vendor': True, 'authorized': False}
            user = await client.get_me()
            return {'vendor': True, 'authorized': True, 'bot': bool(user.bot), 'username_set': bool(user.username)}
        finally:
            await client.disconnect()

    async def bounded():
        return await asyncio.wait_for(work(), TIMEOUT)
    return asyncio.run(bounded())


def report():
    value = {'status': 'PASS', 'now': stamp(time.time())}
    try:
        value['store'], session = store()
        value['api'], keys = api()
        if session and keys:
            value['telegram'] = me(session, keys)
        else:
            value['telegram'] = {'skipped': 'no session' if not session else 'no api'}
    except Exception as error:
        value['error'] = type(error).__name__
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
        value = {'status': 'FAIL', 'error': type(error).__name__}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=0)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

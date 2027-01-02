"""LEAD-DESK-ERR read-only probe: why the client bot desk (ua_lead_desk) fails on «Индивидуальный заказ» (owner 02.01).

The desk screen calls Desk._snapshot(): Sources.all() -> from_enquiry() for every order enquiry, Store.all(),
OrderBook.all(), view.stats(). One bad enquiry breaks the whole screen. This probe builds the same live objects
in-process (the way ua_lead_desk.register does, without initialize() and without Telegram) and runs each step
separately, then every enquiry row on its own, and reports which step / which row fails and the traceback.

SAFETY: no Telegram, no network, no site/CRM write (tables are only SELECTed through the live read methods;
initialize() is never called). No client data leaves the server: for a failing row only its id, number, creation
time, channel, schema_version and the NAMES of its data fields are returned; traceback texts have quoted strings
longer than 24 characters, e-mails and 4+ digit runs masked.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import resource
import sys
import traceback

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')
MAX_PAGES = 25


def mask(text):
    text = re.sub(r'[\w.+-]+@[\w-]+\.[\w.]+', '<email>', str(text))
    text = re.sub(r"'([^'\n]{25,})'", "'<text>'", text)
    text = re.sub(r'"([^"\n]{25,})"', '"<text>"', text)
    return re.sub(r'\d{4,}', '<n>', text)


def failure(error):
    return {'error': mask(type(error).__name__ + ': ' + str(error))[:300],
            'traceback': mask(''.join(traceback.format_exception(type(error), error, error.__traceback__)))[-4000:]}


def step(name, result, func):
    try:
        value = func()
        result['steps'][name] = {'ok': True, 'count': len(value) if hasattr(value, '__len__') else None}
        return value
    except Exception as error:
        result['steps'][name] = {'ok': False, **failure(error)}
        return None


def row_shape(row):
    data = row.get('data') if isinstance(row, dict) else None
    data = data if isinstance(data, dict) else {}
    created = row.get('created_at') if isinstance(row, dict) else None
    try:
        when = datetime.datetime.fromtimestamp(int(created), datetime.timezone.utc).isoformat()
    except (TypeError, ValueError):
        when = None
    return {'id': row.get('id'), 'number': row.get('number'), 'created_at': when, 'channel': row.get('channel'),
            'schema_version': data.get('schema_version'), 'data_fields': sorted(data),
            'contact_fields': sorted(data.get('contact') or {}) if isinstance(data.get('contact'), dict) else None}


def report():
    os.chdir(HOME)
    sys.path.insert(0, str(HOME))
    result = {'status': 'PASS', 'steps': {}, 'bad_rows': [], 'rows_checked': 0}
    from ua_order import host
    loaded = host.current()
    if loaded is None or loaded is host.UNAVAILABLE:
        result['steps']['host'] = {'ok': False, 'error': 'order package unavailable: %r' % (loaded,)}
        return result
    from ua_order.crm import detail_view
    import db
    import visits
    import ua_lead_desk_view as view
    from ua_lead_desk_store import Store
    from ua_lead_sources import Sources, from_enquiry
    from ua_order_book import OrderBook
    repository, catalog = loaded.service.repository, loaded.service.catalog
    sources = Sources(repository, catalog, detail_view, visits.all_leads, datetime.timezone.utc)
    store, book = Store(db.connect), OrderBook(db.connect)
    leads = step('sources_all', result, sources.all)
    states = step('store_all', result, store.all)
    step('book_all', result, book.all)
    track = step('track_from', result, lambda: [store.track_from()])
    if leads is not None and states is not None and track is not None:
        step('stats', result, lambda: [view.stats(leads, states, __import__('time').time(), track[0], 0)])
    before = None
    for _ in range(MAX_PAGES):
        try:
            rows, before = repository.list_requests(before=before)
        except Exception as error:
            result['steps']['list_requests'] = {'ok': False, **failure(error)}
            break
        for row in rows:
            result['rows_checked'] += 1
            try:
                from_enquiry(row, catalog, detail_view)
            except Exception as error:
                result['bad_rows'].append({**row_shape(row), **failure(error)})
        if not before:
            break
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.run):
        raise SystemExit('RUN_ID')
    resource.setrlimit(resource.RLIMIT_CPU, (120, 130))
    work = HERE/'runs'/args.run
    work.mkdir(parents=True, exist_ok=True, mode=0o700)
    receipt = work/'receipt-probe.json'
    if receipt.exists():
        return 0
    try:
        value = report()
    except Exception as error:
        value = {'status': 'FAIL', **failure(error)}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=0)
    temporary = work/'.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True, default=str), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

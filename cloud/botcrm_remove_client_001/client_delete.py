"""BOTCRM-REMOVE-CLIENT: remove exactly one auction-client card (phone +380992222002,
«Боровинський Артём») from clients.db. The owner re-registers himself on the site by
invitation; his MANAGER record lives in a separate managers.db and is never touched.

Pure, testable core (no server, no bot): callers pass the db paths. A read-only preview
reports the current client list (PII-safe); apply backs up clients.db, deletes the one row
under guards (exact phone, name match, rowcount == 1), then verifies the rest is unchanged.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import shutil
import sqlite3

TARGET_PHONE = '+380992222002'
NAME_MARKERS = ('боровин',)   # the stored surname must contain this (lower-case); else abort as the wrong row


class RemoveError(RuntimeError):
    """A precondition the operation refuses to proceed on (the message is the reason)."""


def _connect_ro(db):
    con = sqlite3.connect('file:%s?mode=ro' % Path(db).as_posix(), uri=True)
    con.row_factory = sqlite3.Row
    return con


def _clients(db):
    with _connect_ro(db) as con:
        rows = con.execute('SELECT phone, surname, name, created_at FROM clients ORDER BY created_at DESC').fetchall()
    return [dict(r) for r in rows]


def _file_sha256(db):
    return hashlib.sha256(Path(db).read_bytes()).hexdigest()


def _fingerprint(phones):
    """Order-independent proof of the set of remaining phones (no raw numbers in the digest)."""
    return hashlib.sha256('\n'.join(sorted(phones)).encode('utf-8')).hexdigest()


def _mask(row):
    """PII-safe view of one client: initials + last 4 digits only."""
    initials = ((row['surname'][:1] + row['name'][:1]).upper()) or '??'
    return {'initials': initials, 'phone_last4': row['phone'][-4:], 'created_at': row['created_at']}


def _target_rows(rows):
    return [r for r in rows if r['phone'] == TARGET_PHONE]


def _manager_present(managers_db):
    try:
        with _connect_ro(managers_db) as con:
            row = con.execute('SELECT phone FROM clients WHERE phone = ?', (TARGET_PHONE,)).fetchone()
        return row is not None
    except sqlite3.OperationalError:
        return False


def orphan_bid_count(bids_db):
    """Best-effort read-only count of the target's bids. These are NOT deleted (owner 2026-12-10:
    only the client card was asked for) — reported so the state is visible. None if unreadable."""
    try:
        with _connect_ro(bids_db) as con:
            row = con.execute('SELECT COUNT(*) AS n FROM bids WHERE phone = ?', (TARGET_PHONE,)).fetchone()
        return int(row['n'])
    except (sqlite3.OperationalError, FileNotFoundError):
        return None


def preview(clients_db, managers_db, bids_db):
    """Read-only «before»: counts, a masked list, the target card and that the manager record is separate."""
    rows = _clients(clients_db)
    targets = _target_rows(rows)
    others = [r for r in rows if r['phone'] != TARGET_PHONE]
    report = {
        'status': 'PASS',
        'clients_total': len(rows),
        'target_phone': TARGET_PHONE,
        'target_present': len(targets) == 1,
        'target_name_ok': bool(targets) and any(m in targets[0]['surname'].lower() for m in NAME_MARKERS),
        'target_masked': _mask(targets[0]) if targets else None,
        'others_count': len(others),
        'others_fingerprint': _fingerprint([r['phone'] for r in others]),
        'client_list_masked': [_mask(r) for r in rows],
        'manager_record_present_separate_db': _manager_present(managers_db),
        'managers_db_sha256': _file_sha256(managers_db),
        'orphan_bids_target': orphan_bid_count(bids_db),
        'orphan_bids_policy': 'left untouched (owner 2026-12-10: only the client card)',
        'remote_write_count': 0,
    }
    if len(targets) != 1 or not report['target_name_ok']:
        report['status'] = 'FAIL'
        report['error'] = 'TARGET_NOT_UNIQUELY_MATCHED'
    return report


def apply_delete(clients_db, managers_db, bids_db, backup_path):
    """Back up clients.db, delete the one target row under guards, verify the rest is unchanged."""
    before = _clients(clients_db)
    targets = _target_rows(before)
    if len(targets) != 1:
        raise RemoveError('TARGET_COUNT:%d' % len(targets))
    if not any(m in targets[0]['surname'].lower() for m in NAME_MARKERS):
        raise RemoveError('TARGET_NAME_MISMATCH')
    before_phones = [r['phone'] for r in before]
    others_fp_before = _fingerprint([p for p in before_phones if p != TARGET_PHONE])
    managers_sha_before = _file_sha256(managers_db)

    Path(backup_path).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(clients_db, backup_path)
    backup_sha = _file_sha256(backup_path)

    con = sqlite3.connect(clients_db)
    try:
        changed = con.execute('DELETE FROM clients WHERE phone = ?', (TARGET_PHONE,)).rowcount
        if changed != 1:
            con.rollback()
            raise RemoveError('ROWCOUNT:%d' % changed)
        con.commit()
    finally:
        con.close()

    after = _clients(clients_db)
    after_phones = [r['phone'] for r in after]
    managers_sha_after = _file_sha256(managers_db)

    if set(after_phones) != set(before_phones) - {TARGET_PHONE}:
        raise RemoveError('UNEXPECTED_CLIENT_SET_CHANGE')
    if _fingerprint([p for p in after_phones if p != TARGET_PHONE]) != others_fp_before:
        raise RemoveError('OTHERS_FINGERPRINT_CHANGED')
    if TARGET_PHONE in after_phones:
        raise RemoveError('TARGET_STILL_PRESENT')
    if managers_sha_after != managers_sha_before:
        raise RemoveError('MANAGERS_DB_TOUCHED')

    return {
        'status': 'PASS',
        'target_phone': TARGET_PHONE,
        'deleted': True,
        'remote_write_count': 1,
        'orphan_bids_target': orphan_bid_count(bids_db),
        'orphan_bids_policy': 'left untouched (owner 2026-12-10: only the client card)',
        'clients_before': len(before),
        'clients_after': len(after),
        'others_fingerprint_before': others_fp_before,
        'others_fingerprint_after': _fingerprint([p for p in after_phones if p != TARGET_PHONE]),
        'others_unchanged': True,
        'before_list_masked': [_mask(r) for r in before],
        'after_list_masked': [_mask(r) for r in after],
        'backup_path': str(backup_path),
        'backup_sha256': backup_sha,
        'managers_db_sha256_before': managers_sha_before,
        'managers_db_sha256_after': managers_sha_after,
        'managers_db_untouched': True,
    }

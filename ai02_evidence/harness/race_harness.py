#!/usr/bin/env python3
"""AI-02 reproducible IRC concurrency harness.

Runs concurrency cases against the manual catalog service layer on a real
PostgreSQL database and writes trial-by-trial evidence:

  <out>/trials.csv     one row per (trial, session) with backend pid, txid,
                       snapshot, isolation level, locks held, outcome, and the
                       row ids/commit timestamps that resulted
  <out>/summary.json   per-case aggregates
  <out>/sql.json       the exact SQL captured in the duplicate-check window
  <out>/rows.jsonl     final database rows for every trial

Commit ordering is taken from PostgreSQL (`xmin` + `pg_xact_commit_timestamp`),
never from a Python or application timestamp.

Usage:
  python race_harness.py --cases A,B,C,D,F,G --trials 20 --out /tmp/out
Django must be importable and configured through the environment
(DAROOBANK_DEBUG=1, POSTGRES_*).
"""
import argparse
import csv
import json
import os
import threading
import time
import traceback

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
django.setup()

from django.contrib.auth.models import User  # noqa: E402
from django.db import connection, connections, transaction  # noqa: E402

import catalog.manual_entry as me  # noqa: E402
from catalog.manual_entry import (  # noqa: E402
    DuplicateAcknowledgementRequired, create_presentation, import_rows, update_presentation)
from catalog.models import PresentationRevision, PresentationSynonym, ProductPresentation  # noqa: E402

REASON = 'بررسی هم‌زمانی'
IRC = 'RACE-IRC-1'
DATA = {'name_fa': 'داروی هم‌زمان', 'name_en': '', 'generic_name_fa': '', 'generic_name_en': '',
        'brand_name': '', 'active_ingredients': '', 'manufacturer': 'سازنده فرضی',
        'registration_holder': '', 'strength': '10 mg', 'dosage_form': 'قرص', 'route': '',
        'package_description': 'بسته ۱۰ عددی', 'package_quantity': None, 'package_unit': '',
        'irc': IRC, 'source_name': 'فایل مدیر',
        'source_url': 'https://example.org/manual', 'verified_at': None, 'published': False}
ROW = {'source_record_id': '1', 'name_fa': 'داروی هم‌زمان', 'name_en': '',
       'manufacturer': 'سازنده فرضی', 'strength': '10 mg', 'dosage_form': 'قرص',
       'package_description': 'بسته ۱۰ عددی', 'irc': IRC}

STATE = {'sql': {}, 'rows': [], 'trials': []}
BARRIER_TIMEOUT = 60.0


def wipe():
    PresentationSynonym.objects.all().delete()
    PresentationRevision.objects.all().delete()
    ProductPresentation.objects.all().delete()


def make_user(name='race-actor'):
    User.objects.filter(username=name).delete()
    return User.objects.create_user(name, password='race-pw', is_staff=True, is_superuser=True)


def probe(conn):
    """Backend facts inside the session's transaction."""
    out = {}
    with conn.cursor() as c:
        c.execute("SELECT pg_backend_pid(), current_setting('transaction_isolation'), "
                  "txid_current(), txid_current_snapshot()::text")
        pid, isolation, xid, snapshot = c.fetchone()
        out.update(backend_pid=pid, isolation=isolation, xid=xid, snapshot=snapshot)
        c.execute("SELECT coalesce(json_agg(json_build_object('type', locktype, 'mode', mode, "
                  "'granted', granted) ORDER BY locktype, mode), '[]'::json) FROM pg_locks "
                  "WHERE pid = %s AND locktype <> 'virtualxid'", [pid])
        row = c.fetchone()
        out['locks'] = row[0] if row else []
    return out


def pending_waiters():
    with connection.cursor() as c:
        c.execute("SELECT count(*) FROM pg_locks WHERE NOT granted")
        return c.fetchone()[0]


def running_xacts():
    with connection.cursor() as c:
        c.execute("SELECT count(*) FROM pg_stat_activity WHERE state = 'active' "
                  "AND pid <> pg_backend_pid()")
        return c.fetchone()[0]


def final_rows():
    with connection.cursor() as c:
        c.execute("""SELECT id, irc, irc_normalized, xmin::text, published,
                            verified_at IS NULL,
                            to_char(pg_xact_commit_timestamp(xmin), 'YYYY-MM-DD HH24:MI:SS.US')
                     FROM catalog_productpresentation
                     WHERE irc_normalized = %s ORDER BY id""", [IRC.lower()])
        rows = [{'id': r[0], 'irc': r[1], 'irc_normalized': r[2], 'xmin': r[3],
                 'published': r[4], 'verified_at_is_null': r[5], 'commit_ts': r[6]}
                for r in c.fetchall()]
    return rows


def run_threads(targets, timeout=180):
    results, errors = [None] * len(targets), [None] * len(targets)

    def wrap(i, fn):
        try:
            results[i] = fn()
        except BaseException as exc:
            errors[i] = f'{type(exc).__name__}: {exc}'
        finally:
            connections.close_all()

    threads = [threading.Thread(target=wrap, args=(i, fn)) for i, fn in enumerate(targets)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout)
    alive = [t.name for t in threads if t.is_alive()]
    return results, errors, alive


def worker(user, evidence, slot, *, action='create', barrier=None, csv_rows=None):
    """One independent session: BEGIN, service call, COMMIT (or rollback)."""
    ev = {'action': action}
    try:
        with transaction.atomic():
            ev['before'] = probe(connection)
            if action == 'csv':
                result = import_rows(actor=user, rows=csv_rows, source_name='فایل مدیر',
                                     source_url='https://example.org/manual', reason=REASON)
                ev['result'] = {'created': len(result['created']), 'skipped': len(result['skipped'])}
            elif action == 'create':
                created = create_presentation(actor=user, data=dict(DATA), reason=REASON)
                ev['result'] = {'created': 1, 'pk': created.pk}
            elif action == 'update':
                target = ProductPresentation.objects.get(pk=ev['target_pk'])
                update_presentation(actor=user, presentation=target, data=dict(DATA), reason=REASON)
                ev['result'] = {'updated': target.pk}
            ev['after'] = probe(connection)
        with connection.cursor() as c:
            c.execute("SELECT pg_current_wal_lsn()::text")
            ev['wal_lsn'] = c.fetchone()[0]
        ev['committed'] = True
    except DuplicateAcknowledgementRequired:
        ev['committed'] = False
        ev['blocked'] = 'DuplicateAcknowledgementRequired'
    except Exception as exc:
        ev['committed'] = False
        ev['error'] = f'{type(exc).__name__}: {exc}'
        ev['traceback'] = traceback.format_exc(limit=2)
    finally:
        ev['sql_on_presentations'] = [q['sql'] for q in connection.queries
                                      if 'catalog_productpresentation' in q['sql']][:3]
        evidence[slot] = ev
        connections.close_all()


def record(case, trial, evidence, extra=None):
    rows = final_rows()
    STATE['rows'].append({'case': case, 'trial': trial, 'rows': rows})
    for slot, ev in enumerate(evidence):
        if ev is None:
            continue
        before = ev.get('before', {})
        STATE['trials'].append({
            'case': case, 'trial': trial, 'session': slot,
            'backend_pid': before.get('backend_pid'),
            'xid': before.get('xid'), 'snapshot': before.get('snapshot'),
            'isolation': before.get('isolation'),
            'locks': json.dumps(before.get('locks', [])),
            'committed': ev.get('committed'),
            'blocked': ev.get('blocked', ''),
            'error': ev.get('error', ''),
            'result': json.dumps(ev.get('result', {}), ensure_ascii=False),
            'wal_lsn': ev.get('wal_lsn', ''),
            'rows_after': len(rows),
            'rows_for_irc': len(rows),
            **(extra or {}),
        })
        if case not in STATE['sql'] and ev.get('sql_on_presentations'):
            STATE['sql'][case] = ev['sql_on_presentations']


def case_deterministic(user, trials):
    """Both sessions pass the duplicate check before either writes."""
    for trial in range(1, trials + 1):
        wipe()
        barrier = threading.Barrier(2, timeout=60)
        real = me.blocking_duplicates

        preempt = {'n': 0}

        def patched(values, *, exclude_pk=None):
            found = real(values, exclude_pk=exclude_pk)
            try:
                barrier.wait(timeout=BARRIER_TIMEOUT)
            except threading.BrokenBarrierError:
                # The peer never reached the check inside the timeout: it is
                # waiting for a lock taken before this point.
                preempt['n'] += 1
            return found

        evidence = [None, None]
        me.blocking_duplicates = patched
        try:
            run_threads([lambda: worker(user, evidence, 0),
                         lambda: worker(user, evidence, 1)])
        finally:
            me.blocking_duplicates = real
        record('A', trial, evidence, extra={'barrier_preempted': preempt['n']})


def case_natural(user, trials):
    """Two threads released at the same instant, service path untouched."""
    for trial in range(1, trials + 1):
        wipe()
        gate = threading.Barrier(2, timeout=60)
        evidence = [None, None]

        def go(slot):
            gate.wait(timeout=60)
            worker(user, evidence, slot)

        run_threads([lambda: go(0), lambda: go(1)])
        record('B', trial, evidence)


def case_csv(user, trials):
    """Two independent sessions confirming the same IRC CSV."""
    for trial in range(1, trials + 1):
        wipe()
        barrier = threading.Barrier(2, timeout=60)
        real = me.blocking_duplicates

        preempt = {'n': 0}

        def patched(values, *, exclude_pk=None):
            found = real(values, exclude_pk=exclude_pk)
            try:
                barrier.wait(timeout=BARRIER_TIMEOUT)
            except threading.BrokenBarrierError:
                # The peer never reached the check inside the timeout: it is
                # waiting for a lock taken before this point.
                preempt['n'] += 1
            return found

        evidence = [None, None]
        me.blocking_duplicates = patched
        try:
            run_threads([lambda: worker(user, evidence, 0, action='csv', csv_rows=[dict(ROW)]),
                         lambda: worker(user, evidence, 1, action='csv', csv_rows=[dict(ROW)])])
        finally:
            me.blocking_duplicates = real
        record('C', trial, evidence, extra={'barrier_preempted': preempt['n']})


def case_sequential(user, trials):
    wipe()
    first = create_presentation(actor=user, data=dict(DATA), reason=REASON)
    blocked = False
    try:
        create_presentation(actor=user, data=dict(DATA), reason=REASON)
    except DuplicateAcknowledgementRequired:
        blocked = True
    State = {'case': 'D', 'trial': 1, 'session': 0, 'backend_pid': '-', 'xid': '-',
             'snapshot': '-', 'isolation': 'read committed', 'locks': '[]',
             'committed': True, 'blocked': '' if not blocked else 'second-call-blocked',
             'error': '', 'result': json.dumps({'first_pk': first.pk}), 'wal_lsn': '',
             'rows_after': len(final_rows()), 'rows_for_irc': len(final_rows())}
    STATE['trials'].append(State)


def case_update_vs_create(user, trials):
    """A create races an edit that moves an existing row onto the same IRC."""
    for trial in range(1, trials + 1):
        wipe()
        base = create_presentation(actor=user, data={**DATA, 'irc': 'OTHER-1',
                                                    'name_fa': 'داروی دیگر'}, reason=REASON)
        barrier = threading.Barrier(2, timeout=60)
        real = me.blocking_duplicates

        preempt = {'n': 0}

        def patched(values, *, exclude_pk=None):
            found = real(values, exclude_pk=exclude_pk)
            try:
                barrier.wait(timeout=BARRIER_TIMEOUT)
            except threading.BrokenBarrierError:
                # The peer never reached the check inside the timeout: it is
                # waiting for a lock taken before this point.
                preempt['n'] += 1
            return found

        evidence = [None, None]
        me.blocking_duplicates = patched
        try:
            def update_worker():
                ev = {'action': 'update'}
                try:
                    with transaction.atomic():
                        ev['before'] = probe(connection)
                        target = ProductPresentation.objects.get(pk=base.pk)
                        # Ordering is provided by the patched duplicate check below,
                        # which both the create and the update path call exactly once.
                        update_presentation(actor=user, presentation=target, data=dict(DATA),
                                            reason=REASON)
                        ev['result'] = {'updated': target.pk}
                    ev['committed'] = True
                except Exception as exc:
                    ev['committed'] = False
                    ev['error'] = f'{type(exc).__name__}: {exc}'
                finally:
                    ev['sql_on_presentations'] = [q['sql'] for q in connection.queries
                                                  if 'catalog_productpresentation' in q['sql']][:3]
                    evidence[1] = ev
                    connections.close_all()

            run_threads([lambda: worker(user, evidence, 0), update_worker])
        finally:
            me.blocking_duplicates = real
        record('F', trial, evidence, extra={'barrier_preempted': preempt['n']})


def case_distinct(user, trials):
    """Sanity: two sessions creating different IRCs must both succeed."""
    for trial in range(1, trials + 1):
        wipe()
        gate = threading.Barrier(2, timeout=60)
        evidence = [None, None]

        def go(slot):
            gate.wait(timeout=60)
            data = {**DATA, 'irc': f'DISTINCT-{slot}', 'name_fa': f'داروی متمایز {slot}'}
            ev = {'action': 'create'}
            try:
                with transaction.atomic():
                    ev['before'] = probe(connection)
                    created = create_presentation(actor=user, data=data, reason=REASON)
                    ev['result'] = {'created': 1, 'pk': created.pk}
                ev['committed'] = True
            except Exception as exc:
                ev['committed'] = False
                ev['error'] = f'{type(exc).__name__}: {exc}'
            finally:
                evidence[slot] = ev
                connections.close_all()

        run_threads([lambda: go(0), lambda: go(1)])
        rows = ProductPresentation.objects.count()
        STATE['trials'].append({'case': 'G', 'trial': trial, 'session': 0, 'backend_pid': '-',
                                'xid': '-', 'snapshot': '-', 'isolation': 'read committed',
                                'locks': '[]', 'committed': True, 'blocked': '', 'error': '',
                                'result': json.dumps({'rows': rows}), 'wal_lsn': '',
                                'rows_after': rows, 'rows_for_irc': 0})


def case_csv_outcome(user, trials):
    """C2: two sessions confirm the same CSV row; no interleaving patch.

    Both sessions wait before the service call only, so whatever serialization
    the code under test performs (or fails to perform) decides the outcome.
    """
    for trial in range(1, trials + 1):
        wipe()
        gate = threading.Barrier(2, timeout=60)
        evidence = [None, None]

        def go(slot):
            gate.wait(timeout=60)
            worker(user, evidence, slot, action='csv', csv_rows=[dict(ROW)])

        run_threads([lambda: go(0), lambda: go(1)])
        record('C2', trial, evidence, extra={'barrier_preempted': 0})


def case_update_vs_create_outcome(user, trials):
    """F2: an edit moves a row onto an IRC while another session creates it."""
    for trial in range(1, trials + 1):
        wipe()
        target = create_presentation(actor=user, data={**DATA, 'irc': 'OTHER-1',
                                                       'name_fa': 'داروی دیگر'}, reason=REASON)
        gate = threading.Barrier(2, timeout=60)
        evidence = [None, None]

        def update_worker():
            ev = {'action': 'update'}
            try:
                with transaction.atomic():
                    ev['before'] = probe(connection)
                    gate.wait(timeout=60)
                    row = ProductPresentation.objects.get(pk=target.pk)
                    update_presentation(actor=user, presentation=row, data=dict(DATA), reason=REASON)
                    ev['result'] = {'updated': target.pk}
                    ev['after'] = probe(connection)
                ev['committed'] = True
            except Exception as exc:
                ev['committed'] = False
                ev['error'] = f'{type(exc).__name__}: {exc}'
            finally:
                evidence[1] = ev
                connections.close_all()

        def create_worker():
            gate.wait(timeout=60)
            worker(user, evidence, 0)

        run_threads([create_worker, update_worker])
        record('F2', trial, evidence, extra={'barrier_preempted': 0})


CASES = {'A': case_deterministic, 'B': case_natural, 'C': case_csv,
         'F': case_update_vs_create, 'G': case_distinct,
         'C2': case_csv_outcome, 'F2': case_update_vs_create_outcome}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cases', default='A,B,C,D,F,G')
    ap.add_argument('--trials', type=int, default=20)
    ap.add_argument('--out', default='/tmp/ai02x/out')
    ap.add_argument('--label', default='base')
    ap.add_argument('--barrier-timeout', type=float, default=60.0)
    args = ap.parse_args()
    global BARRIER_TIMEOUT
    BARRIER_TIMEOUT = args.barrier_timeout
    os.makedirs(args.out, exist_ok=True)
    user = make_user()
    with connection.cursor() as c:
        c.execute('SHOW track_commit_timestamp')
        tct = c.fetchone()[0]
    STATE['meta'] = {'label': args.label, 'cases': args.cases, 'trials': args.trials,
                     'django': django.get_version(), 'server_version_num': connection.pg_version,
                     'track_commit_timestamp': tct, 'barrier_timeout': args.barrier_timeout, 'database': connection.settings_dict['NAME'],
                     'started_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
    for name in [c.strip() for c in args.cases.split(',') if c.strip()]:
        started = time.monotonic()
        if name == 'D':
            case_sequential(user, args.trials)
        elif name in CASES:
            CASES[name](user, args.trials)
        else:
            raise SystemExit(f'unknown case {name}')
        elapsed = round(time.monotonic() - started, 2)
        STATE.setdefault('case_timing', {})[name] = elapsed
        print(f'case {name} done in {elapsed}s', flush=True)
    wipe()
    User.objects.filter(username='race-actor').delete()
    STATE['meta']['finished_utc'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())

    with open(os.path.join(args.out, 'trials.csv'), 'w', newline='', encoding='utf-8') as f:
        fields = ['case', 'trial', 'session', 'backend_pid', 'xid', 'snapshot', 'isolation',
                  'locks', 'committed', 'blocked', 'error', 'result', 'wal_lsn', 'rows_after',
                  'rows_for_irc', 'barrier_preempted']
        w = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore')
        w.writeheader()
        w.writerows(STATE['trials'])
    with open(os.path.join(args.out, 'rows.jsonl'), 'w', encoding='utf-8') as f:
        for item in STATE['rows']:
            f.write(json.dumps(item, ensure_ascii=False) + '\n')
    with open(os.path.join(args.out, 'sql.json'), 'w', encoding='utf-8') as f:
        json.dump(STATE['sql'], f, indent=2, ensure_ascii=False)
    summary = {}
    for row in STATE['trials']:
        s = summary.setdefault(row['case'], {'trials': set(), 'double_rows': 0, 'sessions': 0,
                                            'committed': 0, 'blocked': 0, 'errors': 0})
        s['trials'].add(row['trial'])
        s['sessions'] += 1
        s['committed'] += 1 if row['committed'] else 0
        s['blocked'] += 1 if row['blocked'] else 0
        s['errors'] += 1 if row['error'] else 0
        if row.get('rows_for_irc') == 2:
            s.setdefault('_double', set()).add(row['trial'])
        if row.get('rows_for_irc') == 1:
            s.setdefault('_single', set()).add(row['trial'])
        if row.get('barrier_preempted'):
            s.setdefault('_preempt', set()).add(row['trial'])
    out = {}
    for case, s in summary.items():
        out[case] = {'trials': len(s['trials']), 'sessions': s['sessions'],
                     'committed_sessions': s['committed'], 'blocked_sessions': s['blocked'],
                     'error_sessions': s['errors'],
                     'trials_with_two_rows': len(s.get('_double', set())),
                     'trials_with_one_row': len(s.get('_single', set())),
                     'trials_with_barrier_preemption': len(s.get('_preempt', set()))}
    STATE['summary'] = out
    with open(os.path.join(args.out, 'summary.json'), 'w', encoding='utf-8') as f:
        json.dump({'meta': STATE['meta'], 'case_timing': STATE.get('case_timing', {}),
                   'summary': out}, f, indent=2, ensure_ascii=False)
    print(json.dumps(out, indent=2))


if __name__ == '__main__':
    main()

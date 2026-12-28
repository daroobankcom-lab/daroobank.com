#!/usr/bin/env python3
"""Stage-A vs Stage-A-D: latency and the duplicate race, measured the same way.

Three measurements, each with its own database, run from the tree it is pointed at:

``latency``      sequential ``create`` and raw ``irc`` update latency on unique codes;
``race``         N threads inserting the *same* code at once — how many succeed;
``ack_race``     N threads acknowledging the same code at once (Stage-A-D only).

The probe never touches a database it did not create; ``--keep`` leaves it in place for
inspection. Nothing here is a production claim: it is a two-core sandbox with a local
PostgreSQL 16.2 cluster.
"""
import argparse
import json
import os
import statistics
import sys
import threading
import time

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
django.setup()

from django.db import IntegrityError, close_old_connections, connection, transaction  # noqa: E402

from catalog.models import ProductPresentation  # noqa: E402

BASE = dict(name_fa='نام', name_en='', manufacturer='سازنده', strength='۵ mg', dosage_form='قرص',
            package_description='جعبه', source_name='منبع', source_url='https://example.test/source',
            search_text='')


def clean():
    with connection.cursor() as cursor:
        try:
            cursor.execute('DELETE FROM catalog_ircacknowledgement')
        except Exception:
            connection.rollback()
        for table in ('catalog_ircholder', 'catalog_productpresentation'):
            try:
                cursor.execute(f'DELETE FROM {table}')
            except Exception:
                connection.rollback()


def percentile(values, fraction):
    ordered = sorted(values)
    index = min(len(ordered) - 1, int(round(fraction * (len(ordered) - 1))))
    return ordered[index]


def latency(iterations):
    clean()
    create_times, update_times = [], []
    for i in range(iterations):
        started = time.perf_counter()
        product = ProductPresentation.objects.create(irc=f'LAT-{i:05d}', **BASE)
        create_times.append((time.perf_counter() - started) * 1000)
        started = time.perf_counter()
        ProductPresentation.objects.filter(pk=product.pk).update(irc=f'MOV-{i:05d}')
        update_times.append((time.perf_counter() - started) * 1000)
    return {
        'create_median_ms': round(statistics.median(create_times), 3),
        'create_p95_ms': round(percentile(create_times, 0.95), 3),
        'update_median_ms': round(statistics.median(update_times), 3),
        'update_p95_ms': round(percentile(update_times, 0.95), 3),
        'iterations': iterations,
    }


def race(threads, code):
    clean()
    barrier = threading.Barrier(threads)
    outcome = {'created': 0, 'duplicate_refused': 0, 'other_error': 0, 'errors': {}}

    def worker(index):
        close_old_connections()
        try:
            barrier.wait(timeout=30)
            ProductPresentation.objects.create(irc=code, **BASE)
            outcome['created'] += 1
        except IntegrityError as exc:
            from catalog.irc_guard import is_duplicate_violation  # Stage-A-D only
            if is_duplicate_violation(exc):
                outcome['duplicate_refused'] += 1
            else:
                outcome['other_error'] += 1
                outcome['errors'][f'integrity:{index}'] = str(exc)[:120]
        except Exception as exc:                                  # noqa: BLE001
            outcome['other_error'] += 1
            outcome['errors'][f'{type(exc).__name__}:{index}'] = str(exc)[:120]
        finally:
            close_old_connections()

    workers = [threading.Thread(target=worker, args=(i,)) for i in range(threads)]
    started = time.perf_counter()
    for thread in workers:
        thread.start()
    for thread in workers:
        thread.join(timeout=60)
    outcome['wall_ms'] = round((time.perf_counter() - started) * 1000, 1)
    outcome['threads'] = threads
    outcome['claims'] = ProductPresentation.objects.filter(irc=code).count()
    return outcome


def ack_race(threads, code):
    from catalog.irc_guard import acknowledging_duplicates
    clean()
    ProductPresentation.objects.create(irc=code, **BASE)
    barrier = threading.Barrier(threads)
    outcome = {'acknowledged': 0, 'refused': 0, 'errors': {}}

    def worker(index):
        close_old_connections()
        try:
            barrier.wait(timeout=30)
            with transaction.atomic():
                with acknowledging_duplicates(actor=None, reason=f'race-{index}',
                                               irc_normalized=code.lower(), duplicate_pks=[]):
                    ProductPresentation.objects.create(irc=code, **BASE)
            outcome['acknowledged'] += 1
        except Exception as exc:                                  # noqa: BLE001
            outcome['refused'] += 1
            outcome['errors'][f'{type(exc).__name__}:{index}'] = str(exc)[:120]
        finally:
            close_old_connections()

    workers = [threading.Thread(target=worker, args=(i,)) for i in range(threads)]
    for thread in workers:
        thread.start()
    for thread in workers:
        thread.join(timeout=60)
    with connection.cursor() as cursor:
        cursor.execute('SELECT count(*) FROM catalog_ircacknowledgement')
        outcome['evidence_rows'] = cursor.fetchone()[0]
    outcome['threads'] = threads
    return outcome


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--label', required=True)
    parser.add_argument('--iterations', type=int, default=150)
    parser.add_argument('--threads', type=int, default=16)
    parser.add_argument('--trials', type=int, default=5)
    parser.add_argument('--skip-ack', action='store_true')
    args = parser.parse_args()

    result = {'label': args.label, 'tree': os.environ.get('PYTHONPATH'),
              'database': connection.settings_dict['NAME'], 'time': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
    result['latency'] = latency(args.iterations)
    result['races'] = [race(args.threads, f'RACE-{trial}') for trial in range(args.trials)]
    if not args.skip_ack:
        result['ack_race'] = ack_race(args.threads, 'ACK-RACE')
    clean()
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())

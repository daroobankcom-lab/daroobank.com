#!/usr/bin/env python3
"""Race probe: what each tree actually does when two real sessions collide.

Works on any tree that exposes the manual-entry service (baseline, B+ index
trees, the D guard tree, the C single-writer tree), so the same file produces
comparable numbers for every candidate.

Scenarios (``--trials N`` each, default 31)

  create_create          two sessions create the same IRC through the service
  create_create_free     the same, without the barrier (uninstrumented)
  update_update          two existing rows are updated into the same IRC
                         (counted as rows *holding* the target IRC: 1 = correct)
  model_model            two direct ``ProductPresentation.save()`` calls
  bulk_bulk              two ``bulk_create`` calls carrying the projection
  unrelated_latency      one session races, another creates an unrelated record;
                         the unrelated latency is measured (single-writer cost)
  hold_lock_latency      a slow writer holds its transaction for 250 ms; how long
                         does an unrelated create wait behind it?

Every worker uses its own database connection (threads + ``connections.close_all``),
so "session" here means a real PostgreSQL backend, not a coroutine.
"""
import json
import os
import statistics
import threading
import time

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
django.setup()

from django.contrib.auth.models import User  # noqa: E402
from django.db import IntegrityError, connections, transaction  # noqa: E402

from catalog import manual_entry  # noqa: E402
from catalog.models import PresentationRevision, PresentationSynonym, ProductPresentation  # noqa: E402

try:  # trees without the D registry
    from catalog.models import IrcAcknowledgement, IrcHolder  # noqa: E402,F401
except ImportError:  # pragma: no cover
    IrcAcknowledgement = IrcHolder = None
from catalog.normalization import normalize_search  # noqa: E402

REASON = 'بررسی مسابقهٔ نوشتن'
TARGET = 'RACE-IRC-1'


def data(*, name, irc=TARGET, manufacturer='سازنده مسابقه', strength='5 mg'):
    return {'name_fa': name, 'name_en': '', 'generic_name_fa': '', 'generic_name_en': '',
            'brand_name': '', 'active_ingredients': '', 'manufacturer': manufacturer,
            'registration_holder': '', 'strength': strength, 'dosage_form': 'قرص', 'route': '',
            'package_description': 'بسته', 'package_quantity': None, 'package_unit': '',
            'irc': irc, 'source_name': 'فایل مسابقه', 'source_url': 'https://example.org/manual',
            'verified_at': None, 'published': False}


def wipe():
    PresentationSynonym.objects.all().delete()
    PresentationRevision.objects.all().delete()
    if IrcHolder is not None:
        IrcAcknowledgement.objects.all().delete()
        IrcHolder.objects.all().delete()
    ProductPresentation.objects.all().delete()


def classify(exc):
    name = type(exc).__name__
    text = str(exc).lower()
    if 'deadlock detected' in text:
        return 'deadlock'
    if 'duplicate key' in text or 'already held' in text or 'unique' in text:
        return f'{name}:duplicate'
    if name in ('DuplicateAcknowledgementRequired',):
        return 'product_refusal'
    if name in ('IntegrityError',):
        return 'integrity_error'
    if name in ('ManualEntryError',):
        return 'manual_error'
    if name in ('OperationalError',):
        return 'operational_error'
    return name


def two_sessions(worker, *, barrier=True, barrier_timeout=5.0):
    """Run ``worker(tag)`` in two threads, each with its own connection."""
    outcome, latencies = {}, {}
    gate = threading.Barrier(2, timeout=barrier_timeout) if barrier else None
    release = threading.Event()

    def real(tag):
        if gate is not None:
            try:
                gate.wait(barrier_timeout)
            except Exception as exc:  # noqa: BLE001
                outcome[tag] = {'result': f'barrier_timeout:{type(exc).__name__}'}
                connections.close_all()
                return
        else:
            release.wait(5)
        begin = time.perf_counter()
        try:
            worker(tag)
            outcome[tag] = {'result': 'committed'}
        except Exception as exc:  # noqa: BLE001
            outcome[tag] = {'result': classify(exc), 'error': str(exc)[:140]}
        finally:
            latencies[tag] = round(time.perf_counter() - begin, 3)
            connections.close_all()

    threads = [threading.Thread(target=real, args=(tag,)) for tag in ('a', 'b')]
    for thread in threads:
        thread.start()
    if gate is None:
        time.sleep(0.001)
        release.set()
    for thread in threads:
        thread.join(60)
    return outcome, latencies


# ------------------------------------------------------------------ workers

def w_create(tag):
    manual_entry.create_presentation(actor=USER, data=data(name=f'ردیف {tag}'), reason=REASON)


def w_create_model(tag):
    ProductPresentation(**data(name=f'مدل {tag}')).save()


def w_create_bulk(tag):
    row = ProductPresentation(**data(name=f'انبوه {tag}'))
    row.irc_normalized = normalize_search(TARGET)
    ProductPresentation.objects.bulk_create([row])


def _make_rows():
    first = ProductPresentation.objects.create(**{**data(name='ردیف الف', irc='RACE-A'),
                                                  'irc_normalized': normalize_search('RACE-A')})
    second = ProductPresentation.objects.create(**{**data(name='ردیف ب', irc='RACE-B'),
                                                   'irc_normalized': normalize_search('RACE-B')})
    return first.pk, second.pk


UPDATE_TARGET_PKS = {}


def w_update(tag):
    # Two *different* rows are edited into the same IRC: the case a per-row
    # ``select_for_update`` cannot serialise, because the rows differ.
    presentation = ProductPresentation.objects.get(pk=UPDATE_TARGET_PKS[tag])
    cleaned = manual_entry.validate_entry_data(data(name=f'ردیف {tag}', irc=TARGET))
    manual_entry.update_presentation(actor=USER, presentation=presentation, data=cleaned, reason=REASON)


def _prepare_update():
    first, second = _make_rows()
    UPDATE_TARGET_PKS.clear()
    UPDATE_TARGET_PKS.update({'a': first, 'b': second})


def rows():
    return ProductPresentation.objects.count()


def trials_for(name, worker, *, trials, barrier=True, pre=None, measure=None):
    records = []
    for trial in range(trials):
        wipe()
        if pre:
            pre()
        outcome, latencies = two_sessions(worker, barrier=barrier)
        records.append({'trial': trial + 1, 'outcome': outcome, 'latencies': latencies,
                        'rows': rows() if measure is None else measure()})
    return records


def summarise(records, *, expected_rows):
    two_rows = sum(1 for r in records if r['rows'] > expected_rows)
    results = {}
    for r in records:
        for tag, value in r['outcome'].items():
            results[value['result']] = results.get(value['result'], 0) + 1
    return {'trials': len(records), 'trials_with_more_rows_than_expected': two_rows,
            'outcomes': results, 'records': records}


def hold_lock_latency(trials, hold_seconds=0.25):
    """How long an unrelated create waits behind one slow writer.

    A "slow writer" holds whatever the tree's serialization uses (option C holds
    one global lock; a per-identity or index design holds nothing global) for
    ``hold_seconds`` inside its transaction while a second session creates an
    unrelated record.
    """
    latencies = []
    for _ in range(trials):
        wipe()
        held = threading.Event()

        def slow():
            try:
                with transaction.atomic():
                    manual_entry.create_presentation(
                        actor=USER, data=data(name=f'کند {time.time_ns()}', irc=f'SLOW-{time.time_ns()}'),
                        reason=REASON)
                    held.set()
                    time.sleep(hold_seconds)
            except Exception:  # noqa: BLE001
                held.set()
            finally:
                connections.close_all()

        thread = threading.Thread(target=slow)
        thread.start()
        held.wait(5)
        begin = time.perf_counter()
        try:
            _timed_unrelated()
        except Exception:  # noqa: BLE001
            pass
        latencies.append(time.perf_counter() - begin)
        thread.join(30)
    return {'trials': trials, 'hold_ms': int(hold_seconds * 1000),
            'median_ms': round(statistics.median(latencies) * 1000, 1),
            'max_ms': round(max(latencies) * 1000, 1),
            'samples_ms': [round(v * 1000, 1) for v in latencies]}


def unrelated_latency(trials):
    """A second session creates unrelated rows while the first writes."""
    latencies = []
    for _ in range(trials):
        wipe()
        ProductPresentation.objects.create(**{**data(name='ردیف موجود', irc='RACE-BASE'),
                                              'irc_normalized': normalize_search('RACE-BASE')})
        latencies.append(_timed_unrelated())
    return {'trials': trials, 'median_ms': round(statistics.median(latencies) * 1000, 1),
            'max_ms': round(max(latencies) * 1000, 1), 'samples_ms': [round(v * 1000, 1) for v in latencies]}


def _timed_unrelated():
    begin = time.perf_counter()
    manual_entry.create_presentation(actor=USER, data=data(name=f'بی‌ربط {time.time_ns()}', irc=f'UNREL-{time.time_ns()}'),
                                     reason=REASON)
    return time.perf_counter() - begin


def main():
    global USER
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--trials', type=int, default=31)
    parser.add_argument('--only', default='')
    args = parser.parse_args()
    User.objects.filter(username='race-probe').delete()
    USER = User.objects.create_user('race-probe', password='race', is_staff=True, is_superuser=True)
    trials = args.trials
    payload = {'tree': os.environ.get('PROBE_TREE', 'unknown'), 'trials': trials,
               'django': django.get_version()}
    wanted = {part.strip() for part in args.only.split(',') if part.strip()}
    try:
        if not wanted or 'create_create' in wanted:
            payload['create_create'] = summarise(
                trials_for('create_create', w_create, trials=trials), expected_rows=1)
        if not wanted or 'create_create_free' in wanted:
            payload['create_create_free'] = summarise(
                trials_for('create_create_free', w_create, trials=trials, barrier=False), expected_rows=1)
        if not wanted or 'update_update' in wanted:
            payload['update_update'] = summarise(
                trials_for('update_update', w_update, trials=trials, pre=_prepare_update,
                           measure=lambda: ProductPresentation.objects.filter(
                               irc_normalized=normalize_search(TARGET)).count()),
                expected_rows=1)
        if not wanted or 'model_model' in wanted:
            payload['model_model'] = summarise(
                trials_for('model_model', w_create_model, trials=trials), expected_rows=1)
        if not wanted or 'bulk_bulk' in wanted:
            payload['bulk_bulk'] = summarise(
                trials_for('bulk_bulk', w_create_bulk, trials=trials), expected_rows=1)
        if not wanted or 'unrelated_latency' in wanted:
            payload['unrelated_latency'] = unrelated_latency(min(trials, 10))
        if not wanted or 'hold_lock_latency' in wanted:
            payload['hold_lock_latency'] = hold_lock_latency(min(trials, 7))
    finally:
        wipe()
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()

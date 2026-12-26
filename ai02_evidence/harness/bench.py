#!/usr/bin/env python3
"""AI-02 contention and throughput bench, run against one tree at a time.

Phases (all timings measured with time.perf_counter around the service call):

  1  unrelated creates: two sessions create rows with distinct IRCs
  2  head-of-line: one session imports a 120-row CSV while another session
     creates unrelated single rows -- a global writer lock must show up here,
     a per-IRC lock must not
  3  unrelated edits: two sessions edit two different rows at once

Usage: PYTHONPATH=<tree> POSTGRES_PORT=... POSTGRES_DB=... python bench.py --label X
"""
import argparse
import json
import statistics
import threading
import time
import uuid

import django

import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
django.setup()

from django.contrib.auth.models import User  # noqa: E402
from django.db import connections  # noqa: E402

from catalog.manual_entry import create_presentation, import_rows, update_presentation  # noqa: E402
from catalog.models import PresentationRevision, PresentationSynonym, ProductPresentation  # noqa: E402

REASON = 'سنجش بار'


def base_data(tag):
    return {'name_fa': f'داروی بار {tag}', 'name_en': '', 'generic_name_fa': '', 'generic_name_en': '',
            'brand_name': '', 'active_ingredients': '', 'manufacturer': f'سازنده {tag}',
            'registration_holder': '', 'strength': '10 mg', 'dosage_form': 'قرص', 'route': '',
            'package_description': 'بسته ۱۰ عددی', 'package_quantity': None, 'package_unit': '',
            'irc': f'BENCH-{tag}', 'source_name': 'فایل مدیر',
            'source_url': 'https://example.org/manual', 'verified_at': None, 'published': False}


def wipe():
    PresentationSynonym.objects.all().delete()
    PresentationRevision.objects.all().delete()
    ProductPresentation.objects.all().delete()


def stats(values):
    values = sorted(values)
    return {'n': len(values), 'mean_ms': round(1000 * statistics.mean(values), 1),
            'p50_ms': round(1000 * statistics.median(values), 1),
            'p95_ms': round(1000 * values[max(0, int(0.95 * len(values)) - 1)], 1),
            'max_ms': round(1000 * values[-1], 1)}


def phase_unrelated_creates(user, per_thread=15):
    out = {'latencies': []}
    start = threading.Barrier(2, timeout=60)

    def run(slot):
        start.wait(timeout=60)
        try:
            for i in range(per_thread):
                tag = f'{slot}-{i}-{uuid.uuid4().hex[:8]}'
                t0 = time.perf_counter()
                create_presentation(actor=user, data=base_data(tag), reason=REASON)
                out['latencies'].append(time.perf_counter() - t0)
        finally:
            connections.close_all()

    wall0 = time.perf_counter()
    threads = [threading.Thread(target=run, args=(s,)) for s in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(180)
    out['wall_s'] = round(time.perf_counter() - wall0, 3)
    out['creates'] = len(out['latencies'])
    out['throughput_per_s'] = round(len(out['latencies']) / out['wall_s'], 1)
    out['latency'] = stats(out['latencies'])
    return out


def phase_head_of_line(user, singles=8, batch=120):
    rows = []
    for i in range(batch):
        tag = f'csv-{i}-{uuid.uuid4().hex[:8]}'
        rows.append({'source_record_id': str(i), 'name_fa': f'ردیف {tag}', 'name_en': '',
                     'manufacturer': f'سازنده {tag}', 'strength': '10 mg', 'dosage_form': 'قرص',
                     'package_description': 'بسته ۱۰ عددی', 'irc': f'BATCH-{tag}'})
    out = {'single_latencies': [], 'batch_s': None}
    started = threading.Event()

    def slow():
        try:
            started.set()
            t0 = time.perf_counter()
            import_rows(actor=user, rows=rows, source_name='فایل مدیر',
                        source_url='https://example.org/manual', reason=REASON)
            out['batch_s'] = round(time.perf_counter() - t0, 3)
        finally:
            connections.close_all()

    def quick():
        try:
            started.wait(timeout=60)
            time.sleep(0.05)
            for i in range(singles):
                tag = f'single-{i}-{uuid.uuid4().hex[:8]}'
                t0 = time.perf_counter()
                create_presentation(actor=user, data=base_data(tag), reason=REASON)
                out['single_latencies'].append(time.perf_counter() - t0)
        finally:
            connections.close_all()

    threads = [threading.Thread(target=slow), threading.Thread(target=quick)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(300)
    out['singles_queued_over_500ms'] = sum(1 for v in out['single_latencies'] if v > 0.5)
    out['singles'] = stats(out['single_latencies']) if out['single_latencies'] else None
    return out


def phase_unrelated_edits(user, per_thread=8):
    rows = [create_presentation(actor=user, data=base_data(f'edit-{s}-pre-{uuid.uuid4().hex[:8]}'),
                                reason=REASON).pk for s in range(2)]
    out = {'latencies': []}
    start = threading.Barrier(2, timeout=60)

    def run(slot):
        start.wait(timeout=60)
        try:
            for i in range(per_thread):
                target = ProductPresentation.objects.get(pk=rows[slot])
                data = base_data(f'edit-{slot}-{i}-{uuid.uuid4().hex[:8]}')
                t0 = time.perf_counter()
                update_presentation(actor=user, presentation=target, data=data, reason=REASON)
                out['latencies'].append(time.perf_counter() - t0)
        finally:
            connections.close_all()

    threads = [threading.Thread(target=run, args=(s,)) for s in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(180)
    out['edits'] = len(out['latencies'])
    out['latency'] = stats(out['latencies'])
    return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--label', default='base')
    ap.add_argument('--out', default='')
    args = ap.parse_args()
    User.objects.filter(username='bench-actor').delete()
    user = User.objects.create_user('bench-actor', password='pw', is_staff=True, is_superuser=True)
    result = {'label': args.label, 'started_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
    try:
        wipe()
        result['phase1_unrelated_creates'] = phase_unrelated_creates(user)
        result['phase2_head_of_line'] = phase_head_of_line(user)
        result['phase3_unrelated_edits'] = phase_unrelated_edits(user)
    finally:
        wipe()
        User.objects.filter(username='bench-actor').delete()
    result['finished_utc'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if args.out:
        with open(args.out, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False)

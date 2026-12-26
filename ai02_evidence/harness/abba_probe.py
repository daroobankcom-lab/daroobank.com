#!/usr/bin/env python3
"""AI-02: ABBA test for CSV batches that lock the same identities.

Two sessions import two rows each, listing the same two IRCs in opposite order:

  session 1: [ABBA-A, ABBA-B]
  session 2: [ABBA-B, ABBA-A]

A batch that locks each identity inside its row loop deadlocks. A batch that
locks all its identities up front, in sorted order, does not. Measured on the
scoped-lock tree and on the naive variant that exists only to prove the point.
"""
import json
import os
import threading
import time

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
django.setup()

from django.contrib.auth.models import User  # noqa: E402
from django.db import connections, transaction  # noqa: E402

from catalog.manual_entry import import_rows  # noqa: E402
from catalog.models import PresentationRevision, PresentationSynonym, ProductPresentation  # noqa: E402

REASON = 'بررسی ترتیب قفل'


def wipe():
    PresentationSynonym.objects.all().delete()
    PresentationRevision.objects.all().delete()
    ProductPresentation.objects.all().delete()


def rows_for(order, tag):
    return [{'source_record_id': f'{tag}-{i}', 'name_fa': f'ردیف {tag} {i}', 'name_en': '',
             'manufacturer': f'سازنده {tag} {i}', 'strength': '10 mg', 'dosage_form': 'قرص',
             'package_description': 'بسته', 'irc': irc}
            for i, irc in enumerate(order)]


def run(trials=5):
    out = {'trials': trials, 'deadlocks': 0, 'committed': 0, 'errors': [], 'rows_each_trial': []}
    for trial in range(1, trials + 1):
        wipe()
        gate = threading.Barrier(2, timeout=60)
        results = [None, None]

        def go(slot, order):
            try:
                with transaction.atomic():
                    gate.wait(timeout=60)
                    import_rows(actor=USER, rows=rows_for(order, f't{trial}s{slot}'),
                                source_name='فایل مدیر', source_url='https://example.org/manual',
                                reason=REASON)
                results[slot] = 'committed'
            except Exception as exc:
                results[slot] = f'{type(exc).__name__}: {str(exc)[:90]}'
                out['errors'].append(results[slot])
            finally:
                connections.close_all()

        threads = [threading.Thread(target=go, args=(0, ['ABBA-A', 'ABBA-B'])),
                   threading.Thread(target=go, args=(1, ['ABBA-B', 'ABBA-A']))]
        started = time.perf_counter()
        for t in threads:
            t.start()
        for t in threads:
            t.join(120)
        out['rows_each_trial'].append({'trial': trial, 'rows': ProductPresentation.objects.count(),
                                       'seconds': round(time.perf_counter() - started, 3),
                                       'sessions': results})
        out['committed'] += sum(1 for r in results if r == 'committed')
        out['deadlocks'] += sum(1 for r in results if r and 'deadlock' in r.lower())
    return out


if __name__ == '__main__':
    User.objects.filter(username='abba-actor').delete()
    USER = User.objects.create_user('abba-actor', password='pw', is_staff=True, is_superuser=True)
    try:
        print(json.dumps(run(5), indent=2, ensure_ascii=False))
    finally:
        wipe()

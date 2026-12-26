#!/usr/bin/env python3
"""AI-02: mixed-writer deadlock hunt.

Four threads, four seconds, a deliberately tiny IRC space so every writer keeps
colliding: creates, edits that move rows onto a shared IRC, CSV imports and
projection repairs. Counts deadlocks, other errors, and how many normalized IRCs
end up claimed more than once.

A remedy that locks in one global order finishes without a deadlock; a remedy
with an inconsistent order shows it here far more reliably than in a two-session
case.
"""
import collections
import json
import os
import random
import threading
import time

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
django.setup()

from django.contrib.auth.models import User  # noqa: E402
from django.db import connection, connections, transaction  # noqa: E402

from catalog import projection_repair  # noqa: E402
from catalog.manual_entry import (  # noqa: E402
    DuplicateAcknowledgementRequired, create_presentation, import_rows, update_presentation)
from catalog.models import PresentationRevision, PresentationSynonym, ProductPresentation  # noqa: E402

REASON = 'بررسی هم‌زمانی مختلط'
IRCS = ['FUZZ-1', 'FUZZ-2', 'FUZZ-3']
DURATION = 4.0


def wipe():
    PresentationSynonym.objects.all().delete()
    PresentationRevision.objects.all().delete()
    ProductPresentation.objects.all().delete()


def data(name, irc):
    return {'name_fa': name, 'name_en': '', 'generic_name_fa': '', 'generic_name_en': '',
            'brand_name': '', 'active_ingredients': '', 'manufacturer': f'سازنده {name}',
            'registration_holder': '', 'strength': '10 mg', 'dosage_form': 'قرص', 'route': '',
            'package_description': 'بسته', 'package_quantity': None, 'package_unit': '',
            'irc': irc, 'source_name': 'فایل مدیر', 'source_url': 'https://example.org/manual',
            'verified_at': None, 'published': False}


def row(irc, tag):
    return {'source_record_id': tag, 'name_fa': f'ردیف {tag}', 'name_en': '',
            'manufacturer': f'سازنده {tag}', 'strength': '10 mg', 'dosage_form': 'قرص',
            'package_description': 'بسته', 'irc': irc}


def run(user):
    wipe()
    deadline = time.monotonic() + DURATION
    stats = collections.Counter()
    lock = threading.Lock()
    barrier = threading.Barrier(4, timeout=60)

    def note(key):
        with lock:
            stats[key] += 1

    def create_worker(slot):
        barrier.wait(timeout=60)
        rng = random.Random(slot)
        while time.monotonic() < deadline:
            irc = rng.choice(IRCS)
            tag = f'c{slot}-{rng.randrange(10**6)}'
            try:
                with transaction.atomic():
                    create_presentation(actor=user, data=data(f'نام {tag}', irc), reason=REASON,
                                        acknowledge_duplicates=True)
                note('create_ok')
            except DuplicateAcknowledgementRequired:
                note('create_refused')
            except Exception as exc:
                note('deadlock' if 'deadlock' in str(exc).lower() else f'create_error:{type(exc).__name__}')
            finally:
                connections.close_all()

    def edit_worker(slot):
        barrier.wait(timeout=60)
        rng = random.Random(100 + slot)
        while time.monotonic() < deadline:
            irc = rng.choice(IRCS)
            try:
                with transaction.atomic():
                    target = ProductPresentation.objects.order_by('?').first()
                    if target is None:
                        note('edit_skipped')
                        continue
                    update_presentation(actor=user, presentation=target,
                                        data=data(f'ویرایش {slot}-{rng.randrange(10**6)}', irc),
                                        reason=REASON, acknowledge_duplicates=True)
                note('edit_ok')
            except DuplicateAcknowledgementRequired:
                note('edit_refused')
            except Exception as exc:
                note('deadlock' if 'deadlock' in str(exc).lower() else f'edit_error:{type(exc).__name__}')
            finally:
                connections.close_all()

    def import_worker(slot):
        barrier.wait(timeout=60)
        rng = random.Random(200 + slot)
        while time.monotonic() < deadline:
            picks = rng.sample(IRCS, k=2)
            rows = [row(picks[0], f'i{slot}a{rng.randrange(10**6)}'),
                    row(picks[1], f'i{slot}b{rng.randrange(10**6)}')]
            try:
                with transaction.atomic():
                    result = import_rows(actor=user, rows=rows, source_name='فایل مدیر',
                                         source_url='https://example.org/manual', reason=REASON)
                note('import_ok')
                note(f'import_created_{len(result["created"])}')
            except Exception as exc:
                note('deadlock' if 'deadlock' in str(exc).lower() else f'import_error:{type(exc).__name__}')
            finally:
                connections.close_all()

    def repair_worker(slot):
        barrier.wait(timeout=60)
        while time.monotonic() < deadline:
            try:
                with transaction.atomic():
                    target = ProductPresentation.objects.order_by('?').first()
                    if target is None:
                        note('repair_skipped')
                        continue
                    preview = projection_repair.preview_projection(presentation_id=target.pk)
                    if preview.get('status') == 'needs_repair':
                        projection_repair.apply_projection(presentation_id=target.pk,
                                                          token=preview['token'],
                                                          synthetic_confirmed=True)
                        note('repair_applied')
                    else:
                        note(f'repair_{preview.get("status")}')
            except Exception as exc:
                note('deadlock' if 'deadlock' in str(exc).lower() else f'repair_error:{type(exc).__name__}')
            finally:
                connections.close_all()

    threads = [threading.Thread(target=create_worker, args=(0,)),
               threading.Thread(target=edit_worker, args=(1,)),
               threading.Thread(target=import_worker, args=(2,)),
               threading.Thread(target=repair_worker, args=(3,))]
    started = time.perf_counter()
    for t in threads:
        t.start()
    for t in threads:
        t.join(120)
    elapsed = round(time.perf_counter() - started, 2)
    with connection.cursor() as c:
        c.execute("""SELECT count(*) FROM (
                       SELECT irc_normalized FROM catalog_productpresentation
                       WHERE irc_normalized <> '' GROUP BY irc_normalized HAVING count(*) > 1
                     ) AS dup""")
        duplicate_groups = c.fetchone()[0]
    total = ProductPresentation.objects.count()
    wipe()
    return {'seconds': elapsed, 'stats': dict(stats), 'duplicate_groups': duplicate_groups,
            'rows_total': total, 'deadlocks': stats['deadlock']}


if __name__ == '__main__':
    User.objects.filter(username='fuzz-actor').delete()
    user = User.objects.create_user('fuzz-actor', password='pw', is_staff=True, is_superuser=True)
    try:
        print(json.dumps(run(user), indent=2, ensure_ascii=False))
    finally:
        wipe()

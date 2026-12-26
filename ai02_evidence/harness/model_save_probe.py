#!/usr/bin/env python3
"""AI-02: the model-level partial save is a writer path of its own.

`ProductPresentation.save(update_fields=['irc'])` recomputes `irc_normalized`
under a row lock on the row being saved (catalog/models.py). It never goes
through `catalog.manual_entry`, so a service-layer lock cannot cover it.

Two sessions, two different rows, both moved onto the same IRC via the model
API. If both commit, the projection can be claimed twice without any service
call, revision record or duplicate acknowledgement.
"""
import json
import os
import threading

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
django.setup()

from django.contrib.auth.models import User  # noqa: E402
from django.db import connection, connections, transaction  # noqa: E402

from catalog.models import PresentationRevision, PresentationSynonym, ProductPresentation  # noqa: E402

TARGET = 'MODEL-IRC-1'


def wipe():
    PresentationSynonym.objects.all().delete()
    PresentationRevision.objects.all().delete()
    ProductPresentation.objects.all().delete()


def seed(slot):
    return ProductPresentation.objects.create(
        name_fa=f'ردیف مدل {slot}', name_en='', generic_name_fa='', generic_name_en='',
        brand_name='', active_ingredients='', manufacturer=f'سازنده مدل {slot}',
        registration_holder='', strength='10 mg', dosage_form='قرص', route='',
        package_description='بسته', package_quantity=None, package_unit='',
        irc=f'MODEL-ORIG-{slot}', source_name='فایل مدیر',
        source_url='https://example.org/manual', verified_at=None, published=False)


def run(trials=5):
    out = {'trials': trials, 'duplicates': 0, 'per_trial': []}
    for _ in range(trials):
        wipe()
        pks = [seed(0).pk, seed(1).pk]
        gate = threading.Barrier(2, timeout=60)
        results = [None, None]

        def go(slot):
            try:
                with transaction.atomic():
                    row = ProductPresentation.objects.get(pk=pks[slot])
                    gate.wait(timeout=60)
                    row.irc = TARGET
                    row.save(update_fields=['irc'])
                results[slot] = 'committed'
            except Exception as exc:
                results[slot] = f'{type(exc).__name__}: {str(exc)[:90]}'
            finally:
                connections.close_all()

        threads = [threading.Thread(target=go, args=(s,)) for s in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(120)
        rows = ProductPresentation.objects.filter(irc_normalized=TARGET.lower()).count()
        revisions = PresentationRevision.objects.count()
        out['per_trial'].append({'rows_with_target': rows, 'sessions': results,
                                 'revision_rows': revisions})
        out['duplicates'] += 1 if rows > 1 else 0
    return out


if __name__ == '__main__':
    User.objects.filter(username='model-actor').delete()
    User.objects.create_user('model-actor', password='pw', is_staff=True, is_superuser=True)
    try:
        print(json.dumps(run(5), indent=2, ensure_ascii=False))
    finally:
        wipe()

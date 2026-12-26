#!/usr/bin/env python3
"""AI-02: what the partial unique index does to documented behaviour.

Runs the same two flows against whichever tree it is imported from, so the
baseline tree and the index tree can be compared directly:

  1. an owner who *acknowledges* a duplicate -- documented in manual_entry.py
     and exposed as a form field in manual_views.py;
  2. a CSV batch whose second row duplicates an existing IRC -- documented as
     "rows with an exact duplicate are skipped and reported".
"""
import json
import os

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
django.setup()

from django.contrib.auth.models import User  # noqa: E402
from django.db import connection  # noqa: E402

from catalog.manual_entry import (  # noqa: E402
    DuplicateAcknowledgementRequired, create_presentation, import_rows)
from catalog.models import PresentationRevision, PresentationSynonym, ProductPresentation  # noqa: E402

REASON = 'بررسی اثر محدودیت'
DATA = {'name_fa': 'داروی آزمون اثر', 'name_en': '', 'generic_name_fa': '', 'generic_name_en': '',
        'brand_name': '', 'active_ingredients': '', 'manufacturer': 'سازنده آزمون',
        'registration_holder': '', 'strength': '10 mg', 'dosage_form': 'قرص', 'route': '',
        'package_description': 'بسته ۱۰ عددی', 'package_quantity': None, 'package_unit': '',
        'irc': 'EFFECT-IRC-1', 'source_name': 'فایل مدیر',
        'source_url': 'https://example.org/manual', 'verified_at': None, 'published': False}
ROW = {'source_record_id': '1', 'name_fa': 'ردیف نخست', 'name_en': '', 'manufacturer': 'سازنده آزمون',
       'strength': '10 mg', 'dosage_form': 'قرص', 'package_description': 'بسته ۱۰ عددی',
       'irc': 'BATCH-1'}
DUP_ROW = {**ROW, 'source_record_id': '2', 'name_fa': 'ردیف دوم', 'irc': 'EFFECT-IRC-1'}


def wipe():
    PresentationSynonym.objects.all().delete()
    PresentationRevision.objects.all().delete()
    ProductPresentation.objects.all().delete()


def run(user):
    out = {}

    # 1. acknowledged duplicate, sequentially, no concurrency involved.
    wipe()
    create_presentation(actor=user, data=dict(DATA), reason=REASON)
    try:
        second = create_presentation(actor=user, data={**DATA, 'name_fa': 'داروی آزمون دوم'},
                                     reason=REASON, acknowledge_duplicates=True)
        out['acknowledged_duplicate'] = {'result': 'created', 'pk': second.pk}
    except Exception as exc:
        out['acknowledged_duplicate'] = {'result': 'refused', 'error': f'{type(exc).__name__}: {exc}'}
    out['rows_after_acknowledged'] = ProductPresentation.objects.count()

    # 2. CSV batch: the second row duplicates an existing IRC.
    wipe()
    create_presentation(actor=user, data=dict(DATA), reason=REASON)
    before = ProductPresentation.objects.count()
    try:
        result = import_rows(actor=user, rows=[dict(ROW), dict(DUP_ROW)], source_name='فایل مدیر',
                             source_url='https://example.org/manual', reason=REASON)
        out['csv_batch_with_duplicate'] = {'result': 'returned', 'created': len(result['created']),
                                           'skipped': len(result['skipped'])}
    except Exception as exc:
        out['csv_batch_with_duplicate'] = {'result': 'raised', 'error': f'{type(exc).__name__}: {str(exc)[:160]}'}
    out['rows_before_batch'] = before
    out['rows_after_batch'] = ProductPresentation.objects.count()
    out['batch_survived'] = out['rows_after_batch'] == before + 1

    # 3. is the constraint enforced by the model's own validation as well?
    with connection.cursor() as c:
        c.execute("SELECT conname FROM pg_constraint WHERE conname = 'catalog_presentation_irc_normalized_unique'")
        out['constraint_present'] = bool(c.fetchone())
    return out


if __name__ == '__main__':
    User.objects.filter(username='effect-actor').delete()
    user = User.objects.create_user('effect-actor', password='pw', is_staff=True, is_superuser=True)
    try:
        print(json.dumps(run(user), indent=2, ensure_ascii=False))
    finally:
        wipe()
        User.objects.filter(username='effect-actor').delete()

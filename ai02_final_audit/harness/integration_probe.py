#!/usr/bin/env python3
"""Probe the three service paths the guard's own tests do not exercise end to end.

B. ``import_rows`` — a CSV batch that contains a duplicate of an existing code: is the row
   *skipped and reported* (as the docstring says), and does it leave no evidence behind?
C. the projection repair — a row whose ``search_text`` is stale: does ``apply_projection``
   repair the application-owned projection, leave ``irc_normalized`` to the database, and
   refuse a tampered token?

Run against a freshly migrated disposable database.

    DAROOBANK_DEBUG=1 POSTGRES_*... PYTHONPATH=<tree> python integration_probe.py
"""
import json
import os
import uuid
from decimal import Decimal

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
django.setup()

from django.contrib.auth import get_user_model  # noqa: E402
from django.contrib.auth.models import Permission  # noqa: E402
from django.db import connection, transaction  # noqa: E402

from catalog.manual_entry import create_presentation, import_rows  # noqa: E402
from catalog.models import ProductPresentation  # noqa: E402
from catalog.projection_repair import apply_projection, preview_projection  # noqa: E402

BASE = dict(name_fa='دارو', name_en='Drug', generic_name_fa='دارو', generic_name_en='Drug',
            brand_name='', active_ingredients='ماده', manufacturer='سازنده', registration_holder='دارنده',
            strength='10 mg', dosage_form='قرص', route='خوراکی', package_description='جعبه',
            package_quantity=Decimal('10'), package_unit='عدد', irc='', source_name='منبع',
            source_url='https://example.org/probe', verified_at=None, published=False)


def count(sql, params):
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchone()[0]


def main():
    out = {}
    tag = uuid.uuid4().hex[:6]
    User = get_user_model()
    actor, _ = User.objects.get_or_create(username='integration-auditor-' + tag)
    actor.is_staff = True
    actor.save()
    actor.user_permissions.add(*Permission.objects.filter(
        content_type__app_label='catalog',
        codename__in=('view_productpresentation', 'add_productpresentation',
                      'change_productpresentation')))

    # B. import_rows with a duplicate inside the batch and against an existing row.
    code = 'IMP-' + tag
    existing = create_presentation(actor=actor, data=dict(BASE, irc=code, name_fa='دارو ' + tag),
                                   reason='probe: existing row')
    rows = [
        {'name_fa': 'دارو تکراری ' + tag, 'name_en': 'Dup', 'generic_name_fa': 'دارو', 'generic_name_en': 'Drug',
         'brand_name': '', 'active_ingredients': 'ماده', 'manufacturer': 'سازنده',
         'registration_holder': 'دارنده', 'strength': '10 mg', 'dosage_form': 'قرص', 'route': 'خوراکی',
         'package_description': 'جعبه', 'package_quantity': '10', 'package_unit': 'عدد', 'irc': code,
         'source_name': 'CSV', 'source_url': 'https://example.org/csv'},
        {'name_fa': 'دارو نو ' + tag, 'name_en': 'New', 'generic_name_fa': 'دارو', 'generic_name_en': 'Drug',
         'brand_name': '', 'active_ingredients': 'ماده', 'manufacturer': 'سازنده',
         'registration_holder': 'دارنده', 'strength': '10 mg', 'dosage_form': 'قرص', 'route': 'خوراکی',
         'package_description': 'جعبه', 'package_quantity': '10', 'package_unit': 'عدد',
         'irc': 'IMP-NEW-' + tag,
         'source_name': 'CSV', 'source_url': 'https://example.org/csv'},
    ]
    evidence_before = count('SELECT count(*) FROM catalog_ircacknowledgement', [])
    created = import_rows(actor=actor, rows=rows, source_name='CSV',
                          source_url='https://example.org/csv', reason='probe: import')
    evidence_after = count('SELECT count(*) FROM catalog_ircacknowledgement', [])
    out['B_import'] = {
        'created_pks': created['created'],
        'skipped': created['skipped'],
        'duplicate_rows_written': count('SELECT count(*) FROM catalog_productpresentation WHERE irc = %s', [code]) - 1,
        'new_rows_written': count('SELECT count(*) FROM catalog_productpresentation WHERE irc = %s', ['IMP-NEW-' + tag]),
        'evidence_delta': evidence_after - evidence_before,
        'package_quantity_of_imported_row': count(
            'SELECT count(*) FROM catalog_productpresentation WHERE irc = %s AND package_quantity IS NULL',
            ['IMP-NEW-' + tag]),
    }

    # D. repair a stale application-owned projection.
    target = create_presentation(actor=actor, data=dict(BASE, irc='REP-' + tag, name_fa='ترمیم ' + tag),
                                 reason='probe: repair target')
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("UPDATE catalog_productpresentation SET search_text = %s WHERE id = %s",
                       ['stale-value', target.pk])
    try:
        preview = preview_projection(presentation_id=target.pk)
    except Exception as exc:
        # Recorded, not swallowed: on the canonical base this is finding F-7.
        out['C_repair'] = {'preview_raised': f'{type(exc).__name__}: {exc}',
                           'target_package_quantity': str(ProductPresentation.objects.values_list(
                               'package_quantity', flat=True).get(pk=target.pk))}
        print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
        return
    applied = apply_projection(presentation_id=target.pk, token=preview['token'], synthetic_confirmed=True)
    after = ProductPresentation.objects.filter(pk=target.pk).values('search_text', 'irc_normalized')[0]
    tampered = None
    # A repaired row has nothing left to repair, and a preview with nothing to do issues no token
    # at all; damage it again so the tamper check has a token to damage.
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("UPDATE catalog_productpresentation SET search_text = %s WHERE id = %s",
                       ['stale-again', target.pk])
    try:
        fresh = preview_projection(presentation_id=target.pk)
        apply_projection(presentation_id=target.pk, token=fresh['token'][:-2] + 'xx',
                         synthetic_confirmed=True)
        tampered = 'ACCEPTED (a tampered token was applied)'
    except Exception as exc:
        tampered = f'refused: {type(exc).__name__}'
    out['C_repair'] = {
        'preview_status': preview['status'], 'preview_fields': preview.get('fields'),
        'preview_deferred': preview.get('deferred'),
        'applied_status': applied.get('status'),
        'search_text_after': after['search_text'][:40],
        'irc_normalized_after': after['irc_normalized'],
        'tampered_token': tampered,
    }
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str))


if __name__ == '__main__':
    main()

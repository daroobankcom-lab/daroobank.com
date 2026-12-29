#!/usr/bin/env python3
"""N-1 probe: does the database derive the IRC projection on every write path?

Each scenario writes through a different path and then reads the stored
``irc_normalized`` (and, where relevant, the registry row) back with raw SQL, so the
answer comes from the database rather than from the ORM's in-memory object.
"""
import json
import os
import sys

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
django.setup()

from django.db import IntegrityError, connection, transaction  # noqa: E402

from catalog.models import ProductPresentation  # noqa: E402
from catalog.normalization import normalize_search  # noqa: E402

RESULTS = []


def record(name, expected, actual, detail=None):
    RESULTS.append({'scenario': name, 'expected': expected, 'actual': actual,
                    'ok': expected == actual, 'detail': detail})


def reset():
    with connection.cursor() as c:
        c.execute('DELETE FROM catalog_ircacknowledgement')
        c.execute('DELETE FROM catalog_ircholder')
        c.execute('DELETE FROM catalog_productpresentation')
        c.execute('DELETE FROM catalog_identitypackagedraft')


def insert_raw(c, irc, normalized, published=False):
    c.execute("""INSERT INTO catalog_productpresentation
                 (irc, irc_normalized, name_fa, name_en, manufacturer, strength, dosage_form,
                  package_description, search_text, published, source_name, source_url,
                  active_ingredients, brand_name, generic_name_en, generic_name_fa,
                  package_unit, registration_holder, route, synonyms_text)
                 VALUES (%s, %s, 'نام', '', 'سازنده', '۵ mg', 'قرص', 'جعبه', '', %s,
                         'منبع', 'https://example.test/source', '', '', '', '', '', '', '', '')
                 RETURNING id""", [irc, normalized, published])
    return c.fetchone()[0]


def stored(c, pk):
    c.execute('SELECT irc, irc_normalized FROM catalog_productpresentation WHERE id = %s', [pk])
    return c.fetchone()


def holder(c, pk):
    c.execute('SELECT irc_normalized, ack_token FROM catalog_ircholder WHERE presentation_id = %s', [pk])
    return c.fetchone()


def main():
    reset()
    with connection.cursor() as c:
        pk = insert_raw(c, 'RAW-1', '')
        record('s_raw_insert_blank_projection', 'raw-1', stored(c, pk)[1])
        record('s_raw_insert_blank_registry', 'raw-1', (holder(c, pk) or ('',))[0])

        pk = insert_raw(c, 'RAW-2', 'zzz-not-the-projection')
        record('s_raw_insert_stale_projection', 'raw-2', stored(c, pk)[1])

        pk = insert_raw(c, '\u0640\u0640\u0640', '')
        record('s_tatweel_only_normalizes_empty', '', stored(c, pk)[1])

        pk = insert_raw(c, 'Persian ۱۲۳', '')
        record('s_persian_digits_folded', 'persian 123', stored(c, pk)[1])

        pk = insert_raw(c, 'Ûnicode\u00a0NBSP', '')
        record('s_expansion_and_nbsp', normalize_search('Ûnicode\u00a0NBSP'), stored(c, pk)[1])

        pk = insert_raw(c, 'REG-1', '')
        before = holder(c, pk)
        c.execute("UPDATE catalog_productpresentation SET irc = 'REG-2' WHERE id = %s", [pk])
        record('s_update_only_irc_reprojects', 'reg-2', stored(c, pk)[1])
        record('s_update_only_irc_moves_registry', 'reg-2', (holder(c, pk) or ('',))[0])
        record('s_update_only_irc_registry_was_current', 'reg-1', (before or ('',))[0])

    with transaction.atomic():
        ProductPresentation.objects.bulk_create([ProductPresentation(
            irc='BULK-3', irc_normalized='stale-value', name_fa='نام', manufacturer='سازنده',
            strength='۵ mg', dosage_form='قرص', package_description='جعبه', search_text='')])
    with connection.cursor() as c:
        c.execute("SELECT irc_normalized FROM catalog_productpresentation WHERE irc = 'BULK-3'")
        record('s_bulk_create_stale_projection', 'bulk-3', c.fetchone()[0])

    from django.contrib.auth.models import User
    with connection.cursor() as c:
        for table in ('catalog_identitypackagereview', 'catalog_identitypackagerevision',
                      'catalog_identitypackagedraft', 'catalog_identityproductdraft',
                      'catalog_formulationdraft'):
            c.execute(f'DELETE FROM {table}')
    User.objects.filter(username='n1-probe').delete()
    user = User.objects.create_user('n1-probe', password='x')
    user_id = user.pk
    with transaction.atomic():
        with connection.cursor() as c:
            c.execute("""INSERT INTO catalog_formulationdraft
                         (source_name, source_url, payload_sha256, created_at,
                          name, dosage_form, route, recorded_by_id)
                         VALUES ('منبع', 'https://example.test/form', %s, now(),
                                 'فرمول', 'قرص', 'خوراکی', %s)
                         RETURNING id""", ['4' * 64, user_id])
            formulation_id = c.fetchone()[0]
    with transaction.atomic():
        with connection.cursor() as c:
            c.execute("""INSERT INTO catalog_identityproductdraft
                         (source_name, source_url, payload_sha256, created_at,
                          formulation_sha256, name, brand, manufacturer,
                          formulation_id, recorded_by_id)
                         VALUES ('منبع', 'https://example.test/product', %s, now(), %s,
                                 'نام', 'برند', 'سازنده', %s, %s)
                         RETURNING id""", ['3' * 64, '6' * 64, formulation_id, user_id])
            product_id = c.fetchone()[0]
    with transaction.atomic():
        with connection.cursor() as c:
            c.execute("""INSERT INTO catalog_identitypackagedraft
                         (source_name, source_url, payload_sha256, created_at,
                          product_sha256, description, quantity, quantity_unit,
                          irc, irc_normalized, recorded_by_id, product_id)
                         VALUES ('منبع', 'https://example.test/source', %s, now(),
                                 %s, 'بسته', 1, 'جعبه', 'PKG-7', 'wrong', %s, %s)
                         RETURNING id""", ['1' * 64, '2' * 64, user_id, product_id])
            package_id = c.fetchone()[0]
    with connection.cursor() as c:
        c.execute('SELECT irc_normalized FROM catalog_identitypackagedraft WHERE id = %s', [package_id])
        record('s_package_draft_projection_derived', 'pkg-7', c.fetchone()[0])

    # The undecidable range must fail closed rather than invent a projection.
    with connection.cursor() as c:
        try:
            insert_raw(c, 'PUA\uE100code', '')
            record('s_undecidable_blank_refused', 'refused', 'accepted')
        except IntegrityError as exc:
            record('s_undecidable_blank_refused', 'refused', 'refused', str(exc)[:80])
    with connection.cursor() as c:
        pk = insert_raw(c, 'PUA\uE100code', 'writer-supplied')
        record('s_undecidable_keeps_writer_value', 'writer-supplied', stored(c, pk)[1])

    reset()
    with connection.cursor() as c:
        for table in ('catalog_identitypackagereview', 'catalog_identitypackagerevision',
                      'catalog_identitypackagedraft', 'catalog_identityproductdraft',
                      'catalog_formulationdraft'):
            c.execute(f'DELETE FROM {table}')
    try:
        User.objects.filter(username='n1-probe').delete()
    except Exception as exc:                       # PROTECT from revision history
        print(json.dumps({'note': 'probe user retained', 'error': str(exc)[:80]}))
    print(json.dumps({'scenarios': RESULTS,
                      'passed': sum(1 for r in RESULTS if r['ok']),
                      'total': len(RESULTS)}, ensure_ascii=False, indent=1))
    return 0 if all(r['ok'] for r in RESULTS) else 1


if __name__ == '__main__':
    sys.exit(main())

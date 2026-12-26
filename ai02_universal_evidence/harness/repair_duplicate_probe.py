#!/usr/bin/env python3
"""Can the projection-repair path create a duplicate IRC?

The repair rewrites only derived columns under a row lock, and refuses stale
observations. But a row whose raw ``irc`` is already correct while its
``irc_normalized`` is blank (which any writer that bypasses ``save()`` can
produce) is exactly "stale projection, correct source". Repairing it makes the
two rows share one identity — without any duplicate check.
"""
import json
import os

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
django.setup()

from django.db import connections  # noqa: E402

from catalog.models import ProductPresentation  # noqa: E402
from catalog.normalization import normalize_search  # noqa: E402
from catalog.projection_repair import (ProjectionRepairError, apply_projection,  # noqa: E402
                                       preview_projection)


def data(name, irc):
    return dict(name_fa=name, name_en='', generic_name_fa='', generic_name_en='', brand_name='',
                active_ingredients='', manufacturer='سازندهٔ تعمیر', registration_holder='', route='',
                package_quantity=None, package_unit='', synonyms_text='', strength='5 mg',
                dosage_form='قرص', package_description='بسته', irc=irc,
                irc_normalized=normalize_search(irc), source_name='فایل تعمیر',
                source_url='https://example.org/manual', published=False, search_text='x')


def main():
    payload = {'tree': os.environ.get('PROBE_TREE', 'unknown')}
    ProductPresentation.objects.all().delete()
    canonical = ProductPresentation.objects.create(**data('ردیف اصلی', 'REPAIR-IRC-1'))
    legacy_irc = os.environ.get('LEGACY_IRC', 'REPAIR-IRC-1')
    legacy_projection = os.environ.get('LEGACY_PROJECTION', '')
    # A row written the way a projection-blind writer writes it: raw IRC correct,
    # projection blank. ``Model.save()`` would recompute it, so this has to be a
    # raw INSERT — exactly what bulk_create/raw SQL do in production.
    from django.db import connection
    with connection.cursor() as cursor:
        cursor.execute(
            '''INSERT INTO catalog_productpresentation
               (name_fa, name_en, generic_name_fa, generic_name_en, brand_name, active_ingredients,
                registration_holder, route, package_unit, synonyms_text, manufacturer, strength,
                dosage_form, package_description, irc, irc_normalized, source_name, source_url,
                published, search_text)
               VALUES ('ردیف قدیمی','','','','','','','','','','سازندهٔ تعمیر','5 mg','قرص','بسته',
                       %s, %s, 'فایل تعمیر','https://example.org/manual',false,'')''',
            [legacy_irc, legacy_projection])
        cursor.execute('SELECT max(id) FROM catalog_productpresentation')
        legacy_pk = cursor.fetchone()[0]
    legacy = ProductPresentation.objects.get(pk=legacy_pk)
    payload['before'] = {'rows': ProductPresentation.objects.count(),
                         'rows_with_identity': ProductPresentation.objects.filter(
                             irc_normalized=normalize_search('REPAIR-IRC-1')).count()}
    preview = preview_projection(presentation_id=legacy.pk)
    payload['preview'] = {'status': preview['status'], 'fields': preview['fields'],
                          'token_present': 'token' in preview}
    try:
        result = apply_projection(presentation_id=legacy.pk, token=preview.get('token'),
                                  synthetic_confirmed=True)
        payload['repair'] = {'result': 'applied', 'detail': result}
    except ProjectionRepairError as exc:
        payload['repair'] = {'result': 'refused', 'error': f'ProjectionRepairError: {str(exc)[:120]}'}
    except Exception as exc:  # noqa: BLE001
        payload['repair'] = {'result': 'error', 'error': f'{type(exc).__name__}: {str(exc)[:120]}'}
    payload['after'] = {'rows': ProductPresentation.objects.count(),
                        'rows_with_identity': ProductPresentation.objects.filter(
                            irc_normalized=normalize_search('REPAIR-IRC-1')).count(),
                        'canonical_pk': canonical.pk, 'legacy_pk': legacy.pk}
    payload['duplicate_created_by_repair'] = payload['after']['rows_with_identity'] > 1
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    connections.close_all()


if __name__ == '__main__':
    main()

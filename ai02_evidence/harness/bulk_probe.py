#!/usr/bin/env python3
"""AI-02: does a bulk or raw write bypass the proposed protection?

Two independent sessions each insert one row with the same normalized IRC,
using (a) ``ProductPresentation.objects.bulk_create`` -- which saves through
Django but skips the service layer -- and (b) a raw SQL INSERT. Neither path
calls the duplicate check, so only a database constraint can stop them.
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

IRC = 'BULK-IRC-1'


def wipe():
    PresentationSynonym.objects.all().delete()
    PresentationRevision.objects.all().delete()
    ProductPresentation.objects.all().delete()


def make(prefix, slot):
    return ProductPresentation(
        name_fa=f'{prefix} {slot}', name_en='', generic_name_fa='', generic_name_en='',
        brand_name='', active_ingredients='', manufacturer=f'سازنده {slot}',
        registration_holder='', strength='10 mg', dosage_form='قرص', route='',
        package_description='بسته', package_quantity=None, package_unit='',
        irc=IRC, irc_normalized=IRC.lower(),  # explicit projection, as a bulk job would
        source_name='فایل مدیر', source_url='https://example.org/manual',
        verified_at=None, published=False, search_text=f'{prefix} {slot}')


def raw_sql(slot):
    with connection.cursor() as c:
        c.execute("""INSERT INTO catalog_productpresentation
                     (name_fa,name_en,manufacturer,strength,dosage_form,package_description,irc,
                      source_name,source_url,verified_at,published,search_text,irc_normalized,
                      active_ingredients,brand_name,generic_name_en,generic_name_fa,package_quantity,
                      package_unit,registration_holder,route,synonyms_text)
                     VALUES (%s,'','م','1','قرص','ب',%s,'م','https://e.org/m',NULL,false,%s,%s,
                             '','','','',NULL,'','','','')""",
                  [f'خام {slot}', IRC, f'raw {slot}', IRC.lower()])


def run(kind):
    wipe()
    results = [None, None]
    gate = threading.Barrier(2, timeout=60)

    def go(slot):
        try:
            with transaction.atomic():
                gate.wait(timeout=60)
                if kind == 'bulk':
                    ProductPresentation.objects.bulk_create([make('انبوه', slot)])
                else:
                    raw_sql(slot)
            results[slot] = 'committed'
        except Exception as exc:
            results[slot] = f'{type(exc).__name__}: {str(exc)[:110]}'
        finally:
            connections.close_all()

    threads = [threading.Thread(target=go, args=(s,)) for s in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(120)
    rows = ProductPresentation.objects.filter(irc_normalized=IRC.lower()).count()
    return {'kind': kind, 'sessions': results, 'rows_with_target': rows,
            'duplicate_created': rows > 1}


if __name__ == '__main__':
    User.objects.filter(username='bulk-actor').delete()
    User.objects.create_user('bulk-actor', password='pw', is_staff=True, is_superuser=True)
    out = {'bulk_create': run('bulk'), 'raw_sql': run('raw')}
    wipe()
    print(json.dumps(out, indent=2, ensure_ascii=False))

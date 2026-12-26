#!/usr/bin/env python3
"""AI-02: checks that only make sense on PR #35's tree.

1  duplicate-evidence coverage: #35 replaced the two-pass duplicate lookup with
   one OR query bounded at 50, so an exact-IRC row can fall outside the bound
2  identity packages: two packages may carry the same normalized IRC, and a
   revision child repeats its parent's IRC by design -- so a unique index on
   identitypackagedraft.irc_normalized cannot be added
"""
import json
import os

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
django.setup()

from django.contrib.auth.models import User  # noqa: E402
from django.db import connection, transaction  # noqa: E402

from catalog.duplicates import MAX_DUPLICATE_CANDIDATES, blocking_duplicates, find_duplicates  # noqa: E402
from catalog.models import (  # noqa: E402
    FormulationDraft, IdentityPackageDraft, IdentityProductDraft,
    PresentationRevision, PresentationSynonym, ProductPresentation)

IRC = 'COVER-IRC-1'
NAME = 'آزمون پوشش'


def presentation_data(name, irc):
    return {'name_fa': name, 'name_en': '', 'generic_name_fa': '', 'generic_name_en': '',
            'brand_name': '', 'active_ingredients': '', 'manufacturer': 'سازنده پوشش',
            'registration_holder': '', 'strength': '10 mg', 'dosage_form': 'قرص', 'route': '',
            'package_description': 'بسته ۱۰ عددی', 'package_quantity': None, 'package_unit': '',
            'irc': irc, 'source_name': 'فایل مدیر', 'source_url': 'https://example.org/manual',
            'verified_at': None, 'published': False}


def wipe():
    PresentationSynonym.objects.all().delete()
    PresentationRevision.objects.all().delete()
    ProductPresentation.objects.all().delete()


def coverage(user):
    """50 lower-pk name matches, then one exact-IRC row at a higher pk."""
    wipe()
    for i in range(MAX_DUPLICATE_CANDIDATES):
        ProductPresentation.objects.create(**presentation_data(f'{NAME} {i}', f'FILLER-{i}'))
    exact = ProductPresentation.objects.create(**presentation_data('نام دیگر', IRC))
    # Prospective name is a substring of all 50 filler names, as in real data
    # where several packages share one product name.
    values = presentation_data(NAME, IRC)
    found = find_duplicates(values)
    kinds = [item['kind'] for item in found]
    ids = [item['presentation'].pk for item in found]
    return {'exact_irc_pk': exact.pk, 'candidates_returned': len(found),
            'exact_irc_present': exact.pk in ids, 'kinds': sorted(set(kinds)),
            'blocking': len(blocking_duplicates(values)),
            'bound': MAX_DUPLICATE_CANDIDATES}


def identity_packages():
    """Same-IRC packages and a revision-style duplicate, then try a unique index."""
    out = {}
    with transaction.atomic():
        user = User.objects.filter(username='pkg-actor').first() or User.objects.create_user(
            'pkg-actor', password='pw', is_staff=True, is_superuser=True)
        src = dict(source_name='مأخذ', source_url='https://example.org/src')
        formulation = FormulationDraft.objects.create(
            name='فرمول', dosage_form='قرص', route='خوراکی', recorded_by=user,
            payload_sha256='1' * 64, **src)
        product = IdentityProductDraft.objects.create(
            formulation=formulation, formulation_sha256='2' * 64, name='فرآورده',
            manufacturer='سازنده', recorded_by=user, payload_sha256='3' * 64, **src)
        common = dict(product=product, product_sha256=product.payload_sha256, description='بسته',
                      quantity=10, quantity_unit='عدد', irc='PKG-IRC-1', recorded_by=user, **src)
        first = IdentityPackageDraft.objects.create(payload_sha256='4' * 64, **common)
        # A revision child repeats its parent's IRC by design: revising a package
        # creates a new row, it never edits the old one.
        second = IdentityPackageDraft.objects.create(payload_sha256='5' * 64, **common)
        out['package_pks'] = [first.pk, second.pk]
        out['normalized_value'] = first.irc_normalized
        out['rows_with_target'] = IdentityPackageDraft.objects.filter(irc_normalized='pkg-irc-1').count()
    # Outside the transaction, so no pending FK triggers block the index build.
    try:
        with connection.cursor() as c:
            c.execute("""CREATE UNIQUE INDEX probe_pkg_irc_unique
                         ON catalog_identitypackagedraft (irc_normalized)
                         WHERE irc_normalized <> ''""")
        out['unique_index_on_packages'] = 'created'
        with connection.cursor() as c:
            c.execute('DROP INDEX probe_pkg_irc_unique')
    except Exception as exc:
        out['unique_index_on_packages'] = f'{type(exc).__name__}: {str(exc)[:140]}'
    return out


if __name__ == '__main__':
    User.objects.filter(username='check-actor').delete()
    user = User.objects.create_user('check-actor', password='pw', is_staff=True, is_superuser=True)
    packages = None
    if hasattr(IdentityPackageDraft, 'irc_normalized'):
        packages = identity_packages()
    out = {'coverage': coverage(user), 'identity_packages': packages}
    wipe()
    # Identity graph rows are PROTECTed by their author, so they are left in
    # place in this disposable database rather than force-deleted.
    print(json.dumps(out, indent=2, ensure_ascii=False))

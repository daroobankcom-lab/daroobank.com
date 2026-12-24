"""Fabricated products for the local review build.

The guards refuse everything except a database that is named as a demo and holds nothing
else. No price, clinical text or account is created: a stored price is public only as an
approved one, and a fabricated price must never look approved.
"""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection, transaction
from django.utils import timezone

from catalog.models import IdentityPackageDraft, IngredientDraft, ProductCandidate, ProductPresentation
from clinical.models import ClinicalDraft
from daroobank.configuration import is_demo_name
from pricing.models import PriceCandidate, PriceObservation
from sources.models import SourceClaim

SOURCE_NAME = 'منبع ساختگی (دادهٔ نمایشی)'
# A reserved domain that never resolves, so no link can pass for an official source.
SOURCE_URL = 'https://demo.example/fabricated'
FORMS = ('قرص نمایشی', 'کپسول نمایشی', 'شربت نمایشی')
MAKERS = ('سازندهٔ ساختگی یک', 'سازندهٔ ساختگی دو', 'سازندهٔ ساختگی سه', 'سازندهٔ ساختگی چهار')
PRODUCTS = 36  # Enough for a second page of search results.
# Any row here, or any account, means the database already belongs to somebody.
RECORDS = (ProductPresentation, ProductCandidate, IdentityPackageDraft, IngredientDraft, PriceCandidate,
           PriceObservation, ClinicalDraft, SourceClaim)


class DemoRefused(Exception):
    """Seeding would be unsafe or was not asked for; nothing was written."""


def require_demo_database():
    if not settings.DEBUG:
        raise DemoRefused('Demo data is for the local review build. DAROOBANK_DEBUG is not 1.')
    if not settings.DEMO_DATA_ENABLED:
        raise DemoRefused('Set DAROOBANK_DEMO_DATA=1 to ask for demo data.')
    if not settings.DEMO_DATABASE or not is_demo_name(connection.settings_dict['NAME']):
        raise DemoRefused('The database name must end in "_demo". No other database is ever changed.')


def product(number):
    return ProductPresentation(
        name_fa=f'فرآوردهٔ ساختگی {number:02d}', name_en=f'Fabricated demo product {number:02d}',
        manufacturer=MAKERS[number % len(MAKERS)], strength=f'مقدار نمایشی {number % 5 + 1}',
        dosage_form=FORMS[number % len(FORMS)], package_description=f'بستهٔ نمایشی {number % 3 + 1}',
        irc=f'DEMO-{number:04d}', source_name=SOURCE_NAME, source_url=SOURCE_URL,
        verified_at=timezone.now(), published=True)


def seed():
    """Add the demo products once; return whether anything was written."""
    require_demo_database()
    with transaction.atomic():
        with connection.cursor() as cursor:
            # Two starts at the same moment must not both find an empty database.
            cursor.execute("SELECT pg_advisory_xact_lock(hashtext('daroobank-demo-data'))")
        if ProductPresentation.objects.filter(source_url=SOURCE_URL).exists():
            return False
        if any(model.objects.exists() for model in (*RECORDS, get_user_model())):
            raise DemoRefused('This database already holds other records, so nothing was added.')
        for number in range(1, PRODUCTS + 1):
            product(number).save()
    return True

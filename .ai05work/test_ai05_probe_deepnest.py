"""AI-05 continuation probe (temporary, not part of candidate tree):
deeply nested / malformed anomaly_reasons stored via raw SQL must not 500.
"""
import datetime

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import connection
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from catalog.models import ProductPresentation
from pricing.models import PriceCandidate, PriceObservation


class DeepNestProbeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user = get_user_model().objects.create_user(
            username='probe-staff', password='probe-pass-12345',
            is_staff=True, is_active=True)
        user.user_permissions.add(Permission.objects.get(codename='view_pricecandidate'))
        pkg = ProductPresentation.objects.create(
            name_fa='x', name_en='x', manufacturer='m', strength='10mg',
            dosage_form='tablet', package_description='30', irc='002',
            source_name='s', source_url='https://example.org/p')
        cand = PriceCandidate.objects.create(
            source_name='s', source_url='https://example.org/feed',
            source_record_id='probe1', payload_sha256='b' * 64,
            source_fields={'irc': '002'}, original_amount='1000',
            original_currency='RIAL', amount_rial=1000, price_category='retail',
            unit='package', match_status='unmatched', staged_by=user,
            source_rights_attested=True)
        cls.obs = PriceObservation.objects.create(
            package=pkg, candidate=cand, source_name='s',
            source_url='https://example.org/feed', source_record_id='probe1',
            source_revision='b' * 64, original_amount='1000',
            declared_currency='RIAL', amount_rial=1000, price_category='retail',
            unit='package', source_published_date=datetime.date(2026, 1, 1),
            author=user, status='published', verified_at=timezone.now(),
            published_at=timezone.now(), anomaly_reasons=[], anomaly_flagged=False)
        cls.user = user

    def _store_raw(self, value):
        with connection.cursor() as cur:
            cur.execute(
                "UPDATE pricing_priceobservation SET anomaly_reasons = %s::jsonb WHERE id = %s",
                [value, self.obs.pk])

    def _assert_pages_200(self, label):
        self.client.force_login(self.user)
        for name, kwargs in (('staff_price_observations', {}),
                             ('staff_price_observation_detail', {'args': [self.obs.pk]}),
                             ('prices', {})):
            response = self.client.get(reverse(name, **kwargs))
            self.assertEqual(response.status_code, 200, f'{label} via {name}')

    def test_deeply_nested_10000(self):
        self._store_raw('[' * 10000 + '1' + ']' * 10000)
        self._assert_pages_200('deep10000')

    def test_deeply_nested_dict_5000(self):
        payload = '"x"'
        for _ in range(5000):
            payload = '{"a":' + payload + '}'
        self._store_raw(payload)
        self._assert_pages_200('deepdict5000')

    def test_mixed_and_scalar_shapes(self):
        for value in ('[1, {"a": [true, null]}, "missing_effective_date"]',
                      '"just-a-string"', '42', 'null', '{"k": "v"}'):
            self._store_raw(value)
            self._assert_pages_200(f'shape {value[:20]}')

    def test_invalid_status_filter_is_400_not_500(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('staff_price_observations'), {'status': 'bogus'})
        self.assertEqual(response.status_code, 400)

"""Persian error pages: translated, account-independent and silent about the reason."""
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import Client, RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from . import error_views

ROOT = Path(__file__).resolve().parent.parent
CANARY = 'synthetic-error-canary'
VIEWS = {'bad_request': 400, 'permission_denied': 403, 'page_not_found': 404}


class ErrorViewTests(SimpleTestCase):
    def test_each_page_is_persian_and_never_repeats_the_request_or_the_exception(self):
        request = RequestFactory().get(f'/{CANARY}/', {'q': CANARY})
        for name, status in VIEWS.items():
            with self.subTest(view=name):
                response = getattr(error_views, name)(request, ValueError(CANARY))
                self.assertEqual(response.status_code, status)
                self.assertContains(response, '<html lang="fa" dir="rtl">', status_code=status)
                self.assertContains(response, 'noindex', status_code=status)
                self.assertContains(response, '<h1>', count=1, status_code=status)
                self.assertNotContains(response, CANARY, status_code=status)

    def test_a_page_is_identical_for_every_request(self):
        first = RequestFactory().get('/staff/', headers={'accept-language': 'en'})
        second = RequestFactory().post(f'/{CANARY}/')
        for name in VIEWS:
            with self.subTest(view=name):
                view = getattr(error_views, name)
                self.assertEqual(view(first).content, view(second).content)

    def test_the_server_error_page_survives_a_broken_template(self):
        self.assertContains(error_views.server_error(None), 'خطایی در سامانه رخ داد', status_code=500)
        with patch.object(error_views, 'render_to_string', side_effect=RuntimeError(CANARY)):
            response = error_views.server_error(None)
        self.assertContains(response, 'خطایی در سامانه رخ داد', status_code=500)
        self.assertNotContains(response, CANARY, status_code=500)

    @override_settings(DEBUG=False)
    def test_csrf_failure_hides_the_reason_and_says_nothing_was_saved(self):
        response = error_views.csrf_failure(None, reason=CANARY)
        self.assertContains(response, 'چیزی ثبت نشد', status_code=403)
        self.assertNotContains(response, CANARY, status_code=403)

    def test_the_form_script_is_external_and_injects_text_only(self):
        # The policy allows scripts from this origin only, never inline ones.
        base = (ROOT / 'templates' / 'base.html').read_text(encoding='utf-8')
        self.assertIn("<script src=\"{% static 'js/site.js' %}\" defer></script>", base)
        script = (ROOT / 'static' / 'js' / 'site.js').read_text(encoding='utf-8')
        for forbidden in ('innerHTML', 'eval(', 'fetch(', 'XMLHttpRequest', 'localStorage', 'document.cookie'):
            self.assertNotIn(forbidden, script)


@override_settings(DEBUG=False, STAFF_PORTAL_ENABLED=True)
class ErrorPageRoutingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.bare = User.objects.create_user('error-bare', password='synthetic-only', is_staff=True)
        cls.viewer = User.objects.create_user('error-viewer', password='synthetic-only', is_staff=True)
        cls.viewer.user_permissions.add(*Permission.objects.filter(codename__in=[
            'view_productcandidate', 'view_pricecandidate', 'view_sourceclaim', 'view_clinicaldraft',
            'view_identityworkspace']))

    def test_unknown_address_uses_the_persian_page(self):
        with self.assertNumQueries(0):
            response = self.client.get(f'/{CANARY}/')
        self.assertContains(response, 'صفحه پیدا نشد', status_code=404)
        self.assertNotContains(response, CANARY, status_code=404)

    def test_denied_staff_get_a_way_back_and_no_account_detail(self):
        self.client.force_login(self.bare)
        response = self.client.get(reverse('staff_products'))
        self.assertContains(response, 'به این بخش دسترسی ندارید', status_code=403)
        self.assertContains(response, f'href="{reverse("staff_workspace")}"', status_code=403)
        self.assertNotContains(response, 'error-bare', status_code=403)
        self.assertEqual(response['Cache-Control'], 'private, no-store, max-age=0')

    def test_invalid_staff_filters_use_the_persian_page(self):
        self.client.force_login(self.viewer)
        for route, query in (('staff_products', 'status'), ('staff_prices', 'status'), ('staff_prices', 'review'),
                             ('staff_sources', 'status'), ('staff_clinical_drafts', 'status'),
                             ('staff_identity_list', 'kind'), ('staff_import_receipts', 'kind')):
            with self.subTest(route=route, query=query):
                response = self.client.get(reverse(route), {query: CANARY})
                self.assertContains(response, 'درخواست قابل پردازش نیست', status_code=400)
                self.assertNotContains(response, CANARY, status_code=400)

    def test_a_missing_csrf_token_uses_the_persian_page(self):
        response = Client(enforce_csrf_checks=True).post(reverse('staff_logout'), {'next': CANARY})
        self.assertContains(response, 'فرم دیگر معتبر نیست', status_code=403)
        self.assertNotContains(response, CANARY, status_code=403)

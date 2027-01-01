"""Staff authorization against existing rows; synthetic evidence, not a review.

`test_staff_authorization_matrix.py` probes every route with a missing primary
key, which shows whether a permission check runs but not what an account sees
when the row exists. This suite repeats the matrix against real synthetic rows so
that:

* an unauthorized account still gets 403 rather than a 404 or content, so the
  route does not turn existence into an oracle;
* an authorized account reaches the row (never 403, never 404);
* no probe writes or deletes anything.

It remains a record of current behavior on a development-only portal with
synthetic data, not an authorization design review.
"""
import io
import types
from datetime import date, datetime, timedelta, timezone as dt_timezone

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase, override_settings
from django.urls import reverse

from catalog.identity import create_ingredient
from catalog.intake import stage_products
from catalog.irc_guard import acknowledging_duplicates
from catalog.models import IdentityPackageDraft, IdentityPackageReview, IngredientDraft, ProductCandidate, ProductCandidateReview, ProductPresentation
from catalog.test_identity import PACKAGE, build
from catalog.test_intake import make_csv
from clinical.evidence import evidence_state
from clinical.models import (ClinicalDraft, ClinicalDraftReview, ClinicalPeriodicReview, ClinicalPublication,
                             ClinicalPublicationWithdrawal, ClinicalReferenceAssertion)
from clinical.publications import publish_draft
from clinical.services import create_draft, review_draft
from ingestion.models import ImportReceipt, ImportReceiptItem
from ingestion.receipts import stage_product_with_receipt
from pricing.importer import stage_csv
from pricing.models import PriceCandidate, PriceCandidateReview
from pricing.test_workflow import csv_bytes
from sources.intelligence.models import (MonitoredSource, SourceAuthorization, SourceCheck, SourceFinding,
                                         SourceFindingReview, SourceRegistryChange)
from sources.intelligence.registry import register_source
from sources.intelligence.runner import run_file_check
from sources.models import SourceClaim, SourceClaimReview
from sources.services import record_claim
from sources.test_intelligence_support import config

from .test_staff_authorization_matrix import (ALL_PERMISSIONS, CLAIM, DRAFT, IDENTITY, PRESENTATION, PRICE,
                                              PRODUCT, ROUTES, STAFF_ONLY, VIEW_PERMISSIONS, satisfies)

PRODUCT_ROW = dict(source_record_id='one', name_fa='فرآورده فرضی', name_en='Synthetic', manufacturer='سازنده فرضی',
                   strength='5 mg', dosage_form='قرص', package_description='10 عدد', irc='001')
PRICE_ROW = dict(source_record_id='one', irc='001', manufacturer='سازنده فرضی', strength='5 mg',
                 dosage_form='قرص', package_description='10 عدد', amount='100', currency='RIAL',
                 category='retail', unit='package', effective_date='', source_published_date='')
DRAFT_DATA = {'subject': 'موضوع فرضی', 'audience': 'patient', 'title': 'عنوان ساختگی',
              'statement': 'گزاره ساختگی صرفاً برای آزمون', 'reference_title': 'ارجاع فرضی',
              'reference_url': 'https://example.org/reference', 'reference_location': 'بخش فرضی',
              'reference_author': '', 'reference_version': '', 'reference_published_on': None,
              'reference_accessed_on': None}
CLAIM_DATA = {'source_name': 'منبع ساختگی', 'source_url': 'https://example.org/matrix-object',
              'owner': 'مالک فرضی', 'evidence_url': 'https://example.org/evidence', 'evidence_note': '',
              'claims_collection': True, 'claims_storage': False, 'claims_publication': False,
              'starts_on': None, 'expires_on': None}
PRESENTATION_FIELDS = dict(name_fa='نام ساختگی محرمانه', name_en='Private synthetic name',
                           manufacturer='سازنده فرضی', strength='۵ میلی‌گرم', dosage_form='قرص',
                           package_description='۱۰ عدد', irc='۰۰۱', source_name='منبع ساختگی',
                           source_url='https://example.org/private',
                           verified_at=datetime(2026, 1, 1, tzinfo=dt_timezone.utc))
COUNTED_MODELS = (SourceClaim, SourceClaimReview, ProductCandidate, ProductCandidateReview, PriceCandidate,
                  PriceCandidateReview, ClinicalDraft, ClinicalDraftReview, ClinicalReferenceAssertion,
                  ClinicalPublication, ClinicalPublicationWithdrawal, ClinicalPeriodicReview,
                  IngredientDraft, IdentityPackageDraft, IdentityPackageReview, ImportReceipt, ImportReceiptItem,
                  ProductPresentation, MonitoredSource, SourceAuthorization, SourceCheck, SourceFinding,
                  SourceFindingReview, SourceRegistryChange)


def build_object_rows(author):
    """Create one real row per object route through the normal services.

    Shared with `test_staff_denial_parity.py` so both suites compare the same
    rows. Returns a namespace; the caller supplies a fully permitted author.
    """
    rows = types.SimpleNamespace()
    rows.claim = record_claim(actor=author, data=dict(CLAIM_DATA))[0]
    stage_products(io.BytesIO(make_csv([PRODUCT_ROW])), 'منبع ساختگی', 'https://example.org/matrix-product',
                   actor=author, commit=True, rights_attested=True)
    rows.candidate = ProductCandidate.objects.get()
    stage_csv(io.BytesIO(csv_bytes([PRICE_ROW])), 'منبع ساختگی', 'https://example.org/matrix-price',
              staged_by=author, commit=True, rights_attested=True)
    rows.price = PriceCandidate.objects.get()
    # The observation routes need a promotable candidate of their own, staged
    # with source dates; `rows.price` stays unreviewed for the suites that
    # count it as pending preliminary review.
    stage_csv(io.BytesIO(csv_bytes([dict(PRICE_ROW, source_record_id='one-obs',
                                         effective_date='2026-01-01',
                                         source_published_date='2026-01-01')])),
              'منبع ساختگی', 'https://example.org/matrix-price',
              staged_by=author, commit=True, rights_attested=True)
    rows.price_obs_candidate = PriceCandidate.objects.get(source_record_id='one-obs')
    User = get_user_model()
    rows.price_package = ProductPresentation.objects.create(
        name_fa='بسته ماتریس', manufacturer='سازنده فرضی', strength='5 mg', dosage_form='قرص',
        package_description='10 عدد', irc='001', source_name='منبع ساختگی',
        source_url='https://example.org/matrix-package', verified_at=datetime(2026, 1, 1, tzinfo=dt_timezone.utc), published=True)
    _reviewer = User.objects.create_user('obj-price-reviewer-' + str(rows.price_obs_candidate.pk),
                                         password='synthetic-only', is_staff=True)
    _reviewer.user_permissions.add(*Permission.objects.filter(
        content_type__app_label='pricing',
        codename__in=['view_pricecandidate', 'review_pricecandidate']))
    rows.price_obs_candidate.match_status = PriceCandidate.MATCH_SUGGESTED
    rows.price_obs_candidate.suggested_product_id = rows.price_package.pk
    rows.price_obs_candidate.save(update_fields=['match_status', 'suggested_product'])
    from pricing.reviews import record_preliminary_review, product_fingerprint
    record_preliminary_review(
        candidate_id=rows.price_obs_candidate.pk, actor=_reviewer,
        decision=PriceCandidateReview.ACCEPT_SUGGESTION, reason='پذیرش ماتریسی ساختگی.',
        expected_review=0, expected_product=rows.price_package.pk,
        expected_product_hash=product_fingerprint(rows.price_package))
    from pricing.pipeline import promote_accepted_candidate
    rows.observation = promote_accepted_candidate(candidate_id=rows.price_obs_candidate.pk, actor=author)
    rows.draft = create_draft(actor=author, data=dict(DRAFT_DATA))
    User = get_user_model()
    pub_reviewer = User.objects.create_user('obj-pub-reviewer-' + str(rows.draft.pk), password='synthetic-only',
                                            is_staff=True)
    pub_reviewer.user_permissions.add(*Permission.objects.filter(
        content_type__app_label='clinical', codename__in=['view_clinicaldraft', 'review_clinicaldraft']))
    pub_publisher = User.objects.create_user('obj-pub-publisher-' + str(rows.draft.pk), password='synthetic-only',
                                             is_staff=True)
    pub_publisher.user_permissions.add(*Permission.objects.filter(
        content_type__app_label='clinical', codename__in=['view_clinicaldraft', 'publish_clinicaldraft']))
    pub_draft = create_draft(actor=author, data=dict(DRAFT_DATA, subject='موضوع فرضی منتشرشده'))
    pub_ev = evidence_state(pub_draft)['fingerprint']
    pub_review = review_draft(actor=pub_reviewer, draft_id=pub_draft.pk, decision='approve',
                              reason='تایید ساختگی برای ماتریس اشیاء', expected_review=0,
                              expected_hash=pub_draft.payload_sha256, expected_evidence_hash=pub_ev)
    rows.publication = publish_draft(
        actor=pub_publisher, draft_id=pub_draft.pk, expected_draft_hash=pub_draft.payload_sha256,
        expected_evidence_hash=pub_ev, expected_review_id=pub_review.pk,
        scope_notice='دامنه آزمایشی ماتریس مجوز اشیاء.', next_review_due_on=date.today() + timedelta(days=90),
    )
    rows.ingredient, _part, _form, _product, rows.package = build(author)
    # The price-observation package above already holds IRC '001' in this fixture;
    # the presentation row is an acknowledged duplicate of it (catalog IRC guard).
    with acknowledging_duplicates(actor=author, reason='داده آزمایشی ساختگی',
                                  irc_normalized='001', duplicate_pks=[rows.price_package.pk]):
        rows.presentation = ProductPresentation.objects.create(**PRESENTATION_FIELDS, published=True)
    _counts, rows.receipt = stage_product_with_receipt(
        io.BytesIO(make_csv([dict(PRODUCT_ROW, source_record_id='two')])), 'منبع ساختگی',
        'https://example.org/matrix-receipt', actor=author, rights_attested=True)
    # An unauthorized source: its refused check and finding are real rows without any granted access.
    rows.intelligence_source = register_source(actor=author, code='matrix-object', data=config(),
                                               reason='منبع ساختگی برای ماتریس اشیاء')
    rows.intelligence_check = run_file_check(actor=author, source_id=rows.intelligence_source.pk, file=io.BytesIO(b''))
    rows.intelligence_finding = rows.intelligence_check.findings.get()
    return rows


OBJECT_ROUTES = (
        'staff_source_detail', 'staff_source_review_inspection', 'staff_source_review',
        'staff_product_detail', 'staff_product_review_inspection', 'staff_product_review',
        'staff_price_detail', 'staff_price_review_inspection', 'staff_price_review',
        'staff_price_observation_detail', 'staff_price_observation_action', 'staff_price_promote',
        'staff_clinical_detail', 'staff_clinical_review_inspection', 'staff_clinical_lineage',
        'staff_clinical_revise', 'staff_clinical_reference_create', 'staff_clinical_review',
        'staff_clinical_publish', 'staff_clinical_publication_detail',
        'staff_clinical_publication_rereview', 'staff_clinical_publication_withdraw',
        'staff_identity_detail', 'staff_identity_lineage', 'staff_identity_revise_component',
        'staff_identity_revise', 'staff_identity_review', 'staff_catalog_quality_irc',
        'staff_catalog_manual_detail', 'staff_catalog_manual_edit',
        'staff_import_receipt_detail', 'staff_import_manifest_inspection',
        'staff_intelligence_source', 'staff_intelligence_source_edit', 'staff_intelligence_source_authorize',
        'staff_intelligence_source_check', 'staff_intelligence_check', 'staff_intelligence_check_decide',
        'staff_intelligence_finding', 'staff_intelligence_finding_review',
)


@override_settings(STAFF_PORTAL_ENABLED=True)
class StaffAuthorizationObjectTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.outsider = User.objects.create_user('object-outsider', password='synthetic-only')
        cls.bare = User.objects.create_user('object-bare-staff', password='synthetic-only', is_staff=True)
        cls.viewer = User.objects.create_user('object-view-staff', password='synthetic-only', is_staff=True)
        cls.viewer.user_permissions.add(*Permission.objects.filter(codename__in=[c for _a, c in VIEW_PERMISSIONS]))
        cls.full = User.objects.create_user('object-full-staff', password='synthetic-only', is_staff=True)
        cls.full.user_permissions.add(*Permission.objects.filter(codename__in=[c for _a, c in ALL_PERMISSIONS]))

        author = User.objects.create_user('object-author', password='synthetic-only', is_staff=True)
        author.user_permissions.add(*Permission.objects.filter(codename__in=[c for _a, c in ALL_PERMISSIONS]))
        rows = build_object_rows(author)
        cls.claim, cls.candidate, cls.price, cls.draft = rows.claim, rows.candidate, rows.price, rows.draft
        cls.publication = rows.publication
        cls.ingredient, cls.package = rows.ingredient, rows.package
        cls.presentation, cls.receipt = rows.presentation, rows.receipt
        cls.observation = rows.observation
        cls.intelligence_source, cls.intelligence_check = rows.intelligence_source, rows.intelligence_check
        cls.intelligence_finding = rows.intelligence_finding

    OBJECT_ROUTES = OBJECT_ROUTES

    def kwargs_for(self, name):
        objects = {
            'staff_source_detail': {'pk': self.claim.pk},
            'staff_source_review_inspection': {'pk': self.claim.pk},
            'staff_source_review': {'pk': self.claim.pk},
            'staff_product_detail': {'pk': self.candidate.pk},
            'staff_product_review_inspection': {'pk': self.candidate.pk},
            'staff_product_review': {'pk': self.candidate.pk},
            'staff_price_detail': {'pk': self.price.pk},
            'staff_price_review_inspection': {'pk': self.price.pk},
            'staff_price_review': {'pk': self.price.pk},
            'staff_price_observation_detail': {'pk': self.observation.pk},
            'staff_price_observation_action': {'pk': self.observation.pk},
            'staff_price_promote': {'pk': self.price.pk},
            'staff_clinical_detail': {'pk': self.draft.pk},
            'staff_clinical_review_inspection': {'pk': self.draft.pk},
            'staff_clinical_lineage': {'pk': self.draft.pk},
            'staff_clinical_revise': {'pk': self.draft.pk},
            'staff_clinical_reference_create': {'pk': self.draft.pk},
            'staff_clinical_review': {'pk': self.draft.pk},
            'staff_clinical_publish': {'pk': self.draft.pk},
            'staff_clinical_publication_detail': {'pk': self.publication.pk},
            'staff_clinical_publication_rereview': {'pk': self.publication.pk},
            'staff_clinical_publication_withdraw': {'pk': self.publication.pk},
            'staff_identity_detail': {'kind': 'package', 'pk': self.package.pk},
            'staff_identity_lineage': {'kind': 'package', 'pk': self.package.pk},
            'staff_identity_revise_component': {'kind': 'ingredient', 'pk': self.ingredient.pk},
            'staff_identity_revise': {'pk': self.package.pk},
            'staff_identity_review': {'pk': self.package.pk},
            'staff_catalog_quality_irc': {'pk': self.presentation.pk},
            'staff_catalog_manual_detail': {'pk': self.presentation.pk},
            'staff_catalog_manual_edit': {'pk': self.presentation.pk},
            'staff_import_receipt_detail': {'pk': self.receipt.pk},
            'staff_import_manifest_inspection': {'pk': self.receipt.pk},
            'staff_intelligence_source': {'pk': self.intelligence_source.pk},
            'staff_intelligence_source_edit': {'pk': self.intelligence_source.pk},
            'staff_intelligence_source_authorize': {'pk': self.intelligence_source.pk},
            'staff_intelligence_source_check': {'pk': self.intelligence_source.pk},
            'staff_intelligence_check': {'pk': self.intelligence_check.pk},
            'staff_intelligence_check_decide': {'pk': self.intelligence_check.pk},
            'staff_intelligence_finding': {'pk': self.intelligence_finding.pk},
            'staff_intelligence_finding_review': {'pk': self.intelligence_finding.pk},
        }
        return objects[name]

    def object_routes(self):
        # Only routes whose argument identifies a stored row; `staff_identity_create`
        # takes a kind, not an object, and stays in the missing-key matrix.
        return [(name, self.kwargs_for(name), method, requirement)
                for name, _kwargs, method, requirement in ROUTES if name in self.OBJECT_ROUTES]

    def counts(self):
        return {model: model.objects.count() for model in COUNTED_MODELS}

    def request(self, account, name, kwargs, method):
        client = self.client_class()
        if account is not None:
            client.force_login(account)
        url = reverse(name, kwargs=kwargs)
        return client.get(url) if method == 'GET' else client.post(url, {})

    def test_object_routes_are_exactly_the_routes_that_take_a_primary_key(self):
        self.assertEqual(len(self.object_routes()), 40)
        self.assertEqual(set(self.OBJECT_ROUTES),
                         {name for name, kwargs, _method, _requirement in ROUTES if 'pk' in kwargs})
        self.assertEqual(len(set(self.OBJECT_ROUTES)), len(self.OBJECT_ROUTES))

    def test_anonymous_requests_are_redirected_even_when_the_row_exists(self):
        login = reverse('staff_login')
        for name, kwargs, method, _requirement in self.object_routes():
            with self.subTest(route=name):
                response = self.request(None, name, kwargs, method)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response['Location'].startswith(login))

    def test_unauthorized_accounts_get_403_rather_than_a_existence_oracle(self):
        for account in (self.outsider, self.bare, self.viewer):
            for name, kwargs, method, requirement in self.object_routes():
                if satisfies(account, requirement):
                    continue
                with self.subTest(account=account.username, route=name):
                    response = self.request(account, name, kwargs, method)
                    self.assertEqual(response.status_code, 403,
                                     'An existing row must not change the denial into 404 or content.')

    def test_authorized_accounts_render_existing_rows(self):
        # Exact expectations: a GET renders the row (200) and a POST-only review
        # route rejects the deliberately empty form (400) only after reaching it.
        # Anything else - 403, 404, a login redirect or a silent 302 - means the
        # account never reached the row this suite created.
        for account in (self.viewer, self.full):
            for name, kwargs, method, requirement in self.object_routes():
                if not satisfies(account, requirement):
                    continue
                with self.subTest(account=account.username, route=name):
                    response = self.request(account, name, kwargs, method)
                    self.assertEqual(response.status_code, 200 if method == 'GET' else 400)
                    self.assertIn('no-store', response['Cache-Control'])
                    self.assertEqual(response['X-Robots-Tag'], 'noindex, nofollow')

    def test_a_permission_less_staff_account_is_denied_every_object_route(self):
        for name, kwargs, method, requirement in self.object_routes():
            self.assertNotEqual(requirement, STAFF_ONLY)
            with self.subTest(route=name):
                self.assertEqual(self.request(self.bare, name, kwargs, method).status_code, 403)

    def test_probing_every_object_route_writes_nothing(self):
        before = self.counts()
        for account in (None, self.outsider, self.bare, self.viewer, self.full):
            for name, kwargs, method, _requirement in self.object_routes():
                self.request(account, name, kwargs, method)
        self.assertEqual(self.counts(), before)


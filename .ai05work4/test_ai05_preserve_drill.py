"""AI-05 Stage-A migration-preservation drill (temporary evidence test).

Proves the 0004/0005 pair: rolling pricing back from 0005 to 0004 snapshots
anomaly_reasons into the archive table (0004) and dropping the column loses
nothing; rolling forward again restores the recorded reasons. Rolling back
to 0003 also drops the archive table and IS destructive — asserted here so
the boundary is explicit, never silent.
"""
import io
import json

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.management import call_command
from django.db import connection
from django.test import TransactionTestCase, override_settings

from pricing.pipeline import promote_accepted_candidate
from pricing.reviews import product_fingerprint, record_preliminary_review
from pricing.test_pipeline import PipelineFixtureMixin


@override_settings(STAFF_PORTAL_ENABLED=True)
class AnomalyReasonsPreservationDrillTests(PipelineFixtureMixin, TransactionTestCase):
    def _observation(self, suffix):
        User = get_user_model()
        type(self).stager = User.objects.create_user(f'drill-stager-{suffix}', password='synthetic-only', is_staff=True)
        type(self).stager.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='pricing',
            codename__in=['view_pricecandidate', 'add_pricecandidate', 'review_pricecandidate']))
        type(self).author = User.objects.create_user(f'drill-author-{suffix}', password='synthetic-only', is_staff=True)
        type(self).author.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='pricing',
            codename__in=['view_pricecandidate', 'add_pricecandidate', 'review_pricecandidate']))
        type(self).reviewer = User.objects.create_user(f'drill-reviewer-{suffix}', password='synthetic-only', is_staff=True)
        type(self).reviewer.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='pricing', codename__in=['view_pricecandidate', 'review_pricecandidate']))
        type(self).package = self.build_package()
        candidate = self.stage_candidate(f'drill-{suffix}')
        record_preliminary_review(
            candidate_id=candidate.pk, actor=self.reviewer,
            decision='accept_suggestion', reason='پذیرش صرفاً آزمایشی است.',
            expected_review=0, expected_product=type(self).package.pk,
            expected_product_hash=product_fingerprint(type(self).package))
        return promote_accepted_candidate(candidate_id=candidate.pk, actor=self.author)

    def test_rollback_to_0004_and_reforward_preserves_reasons(self):
        obs = self._observation('a1')
        obs.anomaly_reasons = ['backdated']
        obs.anomaly_flagged = True
        obs.save()
        call_command('migrate', 'pricing', '0004', interactive=False, verbosity=0)
        with connection.cursor() as cur:
            cur.execute("SELECT reasons FROM pricing_priceobservationanomalyreasonsarchive WHERE observation_id=%s", [obs.pk])
            archived = cur.fetchone()[0]
            cur.execute("SELECT column_name FROM information_schema.columns WHERE table_name='pricing_priceobservation' AND column_name='anomaly_reasons'")
            column_after_rollback = cur.fetchone()
        print(f"DRILL rollback->0004 archived={archived} column={column_after_rollback}")
        self.assertEqual(json.loads(archived), ['backdated'])
        self.assertIsNone(column_after_rollback)
        call_command('migrate', 'pricing', '0005', interactive=False, verbosity=0)
        obs.refresh_from_db()
        print(f"DRILL reforward->0005 reasons={obs.anomaly_reasons} flagged={obs.anomaly_flagged}")
        self.assertEqual(obs.anomaly_reasons, ['backdated'])
        self.assertTrue(obs.anomaly_flagged)

    def test_rollback_to_0003_is_the_documented_destructive_boundary(self):
        obs = self._observation('b2')
        obs.anomaly_reasons = ['currency_change', 'unit_change']
        obs.anomaly_flagged = True
        obs.save()
        call_command('migrate', 'pricing', '0003', interactive=False, verbosity=0)
        with connection.cursor() as cur:
            cur.execute("SELECT to_regclass('public.pricing_priceobservationanomalyreasonsarchive')")
            archive_table = cur.fetchone()[0]
        print(f"DRILL rollback->0003 archive_table={archive_table} (destructive by design)")
        self.assertIsNone(archive_table)
        call_command('migrate', 'pricing', '0005', interactive=False, verbosity=0)
        obs.refresh_from_db()
        self.assertEqual(obs.anomaly_reasons, [])
        self.assertTrue(obs.anomaly_flagged)

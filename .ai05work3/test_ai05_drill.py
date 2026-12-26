from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.management import call_command
from django.db import connection
from django.test import TransactionTestCase, override_settings

from daroobank.test_staff_authorization_matrix import ALL_PERMISSIONS
from daroobank.test_staff_denial_parity import build_object_rows


@override_settings(STAFF_PORTAL_ENABLED=True)
class Pricing0004DrillTests(TransactionTestCase):
    def test_anomaly_reasons_data_loss_on_rollback(self):
        User = get_user_model()
        author = User.objects.create_user('drill-author', password='synthetic-only', is_staff=True)
        author.user_permissions.add(*Permission.objects.filter(codename__in=[c for _a, c in ALL_PERMISSIONS]))
        rows = build_object_rows(author)
        obs = rows.observation
        obs.anomaly_reasons = ['backdated']
        obs.anomaly_flagged = True
        obs.save()
        pk = obs.pk
        call_command('migrate', 'pricing', '0003', interactive=False, verbosity=0)
        with connection.cursor() as cur:
            cur.execute("SELECT anomaly_flagged FROM pricing_priceobservation WHERE id=%s", [pk])
            flag_after_rollback = cur.fetchone()[0]
            cur.execute("SELECT column_name FROM information_schema.columns WHERE table_name='pricing_priceobservation' AND column_name='anomaly_reasons'")
            col_after_rollback = cur.fetchone()
        print(f"DRILL after rollback to 0003: anomaly_flagged={flag_after_rollback} anomaly_reasons_column={col_after_rollback}")
        self.assertTrue(flag_after_rollback)
        self.assertIsNone(col_after_rollback)
        call_command('migrate', 'pricing', '0004', interactive=False, verbosity=0)
        obs.refresh_from_db()
        print(f"DRILL after re-forward to 0004: anomaly_reasons={obs.anomaly_reasons} anomaly_flagged={obs.anomaly_flagged}")
        self.assertEqual(obs.anomaly_reasons, [])
        self.assertTrue(obs.anomaly_flagged)

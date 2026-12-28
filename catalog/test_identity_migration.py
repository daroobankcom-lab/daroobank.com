"""Verify the additive identity migration preserves pre-existing catalog data."""
from django.core.exceptions import FieldDoesNotExist
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class IdentityMigrationTests(TransactionTestCase):
    migrate_from = [('catalog', '0004_productcandidate_irc_normalized')]
    migrate_to = [('catalog', '0005_formulationdraft_identityproductdraft_and_more')]

    def setUp(self):
        super().setUp()
        # Register before changing schema: unittest runs this even if setup fails.
        self.addCleanup(self.restore_migrations)
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        apps = executor.loader.project_state(self.migrate_from).apps
        user = apps.get_model('auth', 'User').objects.create(username='synthetic-migration-user', is_staff=True)
        presentation = apps.get_model('catalog', 'ProductPresentation').objects.create(
            name_fa='رکورد ساختگی', name_en='', manufacturer='سازنده', strength='۱', dosage_form='قرص',
            package_description='بسته', irc='۰۰۱', irc_normalized='001', source_name='منبع ساختگی',
            source_url='https://example.org/source', search_text='رکورد ساختگی', published=False)
        candidate = apps.get_model('catalog', 'ProductCandidate').objects.create(
            source_name='منبع ساختگی', source_url='https://example.org/source', source_record_id='synthetic-1',
            source_fields={'irc': '۰۰۱', 'name_fa': 'رکورد ساختگی'}, irc_normalized='001',
            payload_sha256='a' * 64, staged_by_id=user.pk, source_rights_attested=True)
        review = apps.get_model('catalog', 'ProductCandidateReview').objects.create(
            candidate_id=candidate.pk, reviewer_id=user.pk, decision='defer', reason='بررسی ساختگی پیش از مهاجرت',
            candidate_payload_sha256='a' * 64, review_snapshot={'synthetic': True})
        self.ids = user.pk, presentation.pk, candidate.pk, review.pk
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_to)
        self.apps = executor.loader.project_state(self.migrate_to).apps

    def restore_migrations(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_upgrade_preserves_existing_catalog_and_starts_empty(self):
        user_id, presentation_id, candidate_id, review_id = self.ids
        user = self.apps.get_model('auth', 'User').objects.get(pk=user_id)
        self.assertEqual(user.username, 'synthetic-migration-user')
        presentation = self.apps.get_model('catalog', 'ProductPresentation').objects.get(pk=presentation_id)
        self.assertEqual((presentation.name_fa, presentation.irc, presentation.irc_normalized, presentation.published),
                         ('رکورد ساختگی', '۰۰۱', '001', False))
        candidate = self.apps.get_model('catalog', 'ProductCandidate').objects.get(pk=candidate_id)
        self.assertEqual((candidate.staged_by_id, candidate.irc_normalized, candidate.source_fields['irc']),
                         (user_id, '001', '۰۰۱'))
        review = self.apps.get_model('catalog', 'ProductCandidateReview').objects.get(pk=review_id)
        self.assertEqual((review.candidate_id, review.reviewer_id, review.review_snapshot),
                         (candidate_id, user_id, {'synthetic': True}))
        for model in ('IngredientDraft', 'FormulationDraft', 'FormulationComponent',
                      'IdentityProductDraft', 'IdentityPackageDraft', 'IdentityPackageReview'):
            self.assertFalse(self.apps.get_model('catalog', model).objects.exists())


class IdentityPackageIRCMigrationTests(TransactionTestCase):
    """0008 -> 0010 (via 0009_manual_entry) backfills the indexed IRC copy."""

    migrate_from = [('catalog', '0008_presentation_published_date_constraint')]
    migrate_to = [('catalog', '0010_identitypackage_irc_normalized')]

    def setUp(self):
        super().setUp()
        self.addCleanup(self.restore_migrations)
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        apps = executor.loader.project_state(self.migrate_from).apps
        user = apps.get_model('auth', 'User').objects.create(
            username='synthetic-package-irc-migration-user', is_staff=True)
        common = {'source_name': 'منبع ساختگی', 'source_url': 'https://example.org/source',
                  'recorded_by_id': user.pk, 'payload_sha256': 'a' * 64}
        ingredient = apps.get_model('catalog', 'IngredientDraft').objects.create(
            name_fa='ماده ساختگی', **common)
        formulation = apps.get_model('catalog', 'FormulationDraft').objects.create(
            name='فرمول ساختگی', dosage_form='قرص', route='خوراکی', **common)
        apps.get_model('catalog', 'FormulationComponent').objects.create(
            formulation_id=formulation.pk, ingredient_id=ingredient.pk, ingredient_sha256='a' * 64,
            ordinal=1, numerator='2.5', numerator_unit='mg', denominator='1', denominator_unit='tablet')
        product = apps.get_model('catalog', 'IdentityProductDraft').objects.create(
            formulation_id=formulation.pk, formulation_sha256='a' * 64, name='فرآورده ساختگی',
            brand='', manufacturer='سازنده ساختگی', **common)
        Package = apps.get_model('catalog', 'IdentityPackageDraft')
        self.ids = []
        for irc in ('۰۰۱۲۳', 'ﬃ' * 40, ''):
            package = Package.objects.create(
                product_id=product.pk, product_sha256='a' * 64, description='بسته ساختگی',
                quantity='10', quantity_unit='عدد', irc=irc, **common)
            self.ids.append(package.pk)
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_to)
        self.apps = executor.loader.project_state(self.migrate_to).apps

    def restore_migrations(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_existing_packages_gain_the_normalized_copy_and_keep_the_raw_irc(self):
        Package = self.apps.get_model('catalog', 'IdentityPackageDraft')
        found = [(Package.objects.get(pk=pk).irc, Package.objects.get(pk=pk).irc_normalized)
                 for pk in self.ids]
        # The ligature expands past 80 characters when normalized, so it fails
        # closed to '' rather than truncating into a false identifier match.
        self.assertEqual(found, [('۰۰۱۲۳', '00123'), ('ﬃ' * 40, ''), ('', '')])

    def test_populated_rollback_to_0009_keeps_raw_irc_and_reforward_restores_copy(self):
        """0010 -> 0009_manual_entry with rows present drops only the projection.

        The reverse is a schema drop of the lookup column: the asserted raw
        IRC strings (leading zeros included) survive the rollback untouched,
        and migrating forward again re-derives the same normalized copy.
        """
        executor = MigrationExecutor(connection)
        executor.migrate([('catalog', '0009_manual_entry')])
        apps = executor.loader.project_state([('catalog', '0009_manual_entry')]).apps
        Package = apps.get_model('catalog', 'IdentityPackageDraft')
        with self.assertRaises(FieldDoesNotExist):
            Package._meta.get_field('irc_normalized')
        self.assertEqual([Package.objects.get(pk=pk).irc for pk in self.ids],
                         ['۰۰۱۲۳', 'ﬃ' * 40, ''])
        executor = MigrationExecutor(connection)
        executor.migrate([('catalog', '0010_identitypackage_irc_normalized')])
        apps = executor.loader.project_state(
            [('catalog', '0010_identitypackage_irc_normalized')]).apps
        Package = apps.get_model('catalog', 'IdentityPackageDraft')
        found = [(Package.objects.get(pk=pk).irc, Package.objects.get(pk=pk).irc_normalized)
                 for pk in self.ids]
        self.assertEqual(found, [('۰۰۱۲۳', '00123'), ('ﬃ' * 40, ''), ('', '')])

    def test_rollback_from_0010_to_0009_preserves_populated_packages_and_raw_irc(self):
        executor = MigrationExecutor(connection)
        executor.migrate([('catalog', '0009_manual_entry')])
        apps_0009 = executor.loader.project_state(
            [('catalog', '0009_manual_entry')]).apps
        Package = apps_0009.get_model('catalog', 'IdentityPackageDraft')
        packages = list(Package.objects.filter(pk__in=self.ids).order_by('pk'))

        self.assertEqual(len(packages), 3)
        self.assertEqual([package.irc for package in packages], ['۰۰۱۲۳', 'ﬃ' * 40, ''])
        self.assertFalse(hasattr(packages[0], 'irc_normalized'))

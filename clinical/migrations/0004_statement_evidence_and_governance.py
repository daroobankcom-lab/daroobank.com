import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('clinical', '0003_editorial_publication_lifecycle'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='ClinicalCitationCheck',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('citation_payload_sha256', models.CharField(max_length=64)),
                ('outcome', models.CharField(choices=[('confirmed', 'Source opened; the stated relation holds at the stated location'), ('mismatch', 'Source opened; the stated relation or location does not hold'), ('inaccessible', 'Source could not be opened')], max_length=20)),
                ('note', models.TextField(max_length=1000)),
                ('check_sha256', models.CharField(max_length=64)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={
                'ordering': ['-pk'],
                'default_permissions': (),
            },
        ),
        migrations.CreateModel(
            name='ClinicalReviewerQualification',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('profession', models.CharField(choices=[('pharmacist', 'Pharmacist'), ('physician', 'Physician')], max_length=20)),
                ('decision', models.CharField(choices=[('recognized', 'Recognized'), ('withdrawn', 'Withdrawn')], max_length=20)),
                ('basis', models.TextField(max_length=1000)),
                ('valid_until', models.DateField(blank=True, null=True)),
                ('qualification_sha256', models.CharField(max_length=64)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={
                'ordering': ['-pk'],
                'permissions': [('manage_clinicalqualification', 'Can record clinical reviewer qualifications')],
                'default_permissions': (),
            },
        ),
        migrations.CreateModel(
            name='ClinicalReviewNotice',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('kind', models.CharField(choices=[('due_soon', 'Due soon'), ('overdue', 'Overdue'), ('expired', 'Expired')], max_length=20)),
                ('due_on', models.DateField()),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={
                'ordering': ['-pk'],
                'default_permissions': (),
            },
        ),
        migrations.CreateModel(
            name='ClinicalStatement',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('draft_payload_sha256', models.CharField(max_length=64)),
                ('section', models.CharField(choices=[('indication', 'Indication'), ('contraindication', 'Contraindication'), ('warning', 'Warning or precaution'), ('adverse_effect', 'Adverse effect'), ('interaction', 'Interaction'), ('dosage', 'Dosage'), ('special_population', 'Special population')], max_length=24)),
                ('evidence_status', models.CharField(choices=[('not_assessed', 'Not assessed'), ('unknown', 'Unknown'), ('incomplete_evidence', 'Incomplete evidence'), ('verified_finding', 'Finding with checked supporting evidence'), ('verified_negative', 'Negative finding with checked supporting evidence')], max_length=24)),
                ('body', models.TextField(blank=True, max_length=1000)),
                ('population', models.CharField(blank=True, max_length=200)),
                ('counterpart', models.CharField(blank=True, max_length=200)),
                ('ai_assisted', models.BooleanField(default=False)),
                ('payload_sha256', models.CharField(max_length=64)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={
                'ordering': ['pk'],
                'default_permissions': (),
            },
        ),
        migrations.CreateModel(
            name='ClinicalStatementCitation',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('statement_payload_sha256', models.CharField(max_length=64)),
                ('reference_title', models.CharField(max_length=300)),
                ('reference_url', models.URLField()),
                ('reference_location', models.CharField(max_length=300)),
                ('reference_author', models.CharField(blank=True, max_length=200)),
                ('reference_version', models.CharField(blank=True, max_length=200)),
                ('reference_published_on', models.DateField(blank=True, null=True)),
                ('reference_accessed_on', models.DateField(blank=True, null=True)),
                ('relation', models.CharField(choices=[('supports', 'Claimed support'), ('contradicts', 'Claimed contradiction'), ('context', 'Context'), ('unclear', 'Unclear relationship')], max_length=20)),
                ('payload_sha256', models.CharField(max_length=64)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={
                'ordering': ['pk'],
                'default_permissions': (),
            },
        ),
        migrations.AddField(
            model_name='clinicalpublication',
            name='change_kind',
            field=models.CharField(blank=True, choices=[('correction', 'Correction of an error'), ('update', 'Update for newer evidence')], default='', max_length=20),
        ),
        migrations.AddField(
            model_name='clinicalpublication',
            name='change_note',
            field=models.CharField(blank=True, default='', max_length=300),
        ),
        migrations.AddField(
            model_name='clinicalpublication',
            name='reviewer_profession',
            field=models.CharField(blank=True, choices=[('pharmacist', 'Pharmacist'), ('physician', 'Physician')], default='', max_length=20),
        ),
        migrations.AddField(
            model_name='clinicalpublication',
            name='statements_snapshot',
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.AddConstraint(
            model_name='clinicalpublication',
            constraint=models.CheckConstraint(condition=models.Q(models.Q(('change_kind', ''), ('change_note', '')), models.Q(('change_kind__in', ['correction', 'update']), ('supersedes__isnull', False), models.Q(('change_note', ''), _negated=True)), _connector='OR'), name='clinical_pub_change_consistent'),
        ),
        migrations.AddConstraint(
            model_name='clinicalpublication',
            constraint=models.CheckConstraint(condition=models.Q(('reviewer_profession__in', ['', 'pharmacist', 'physician'])), name='clinical_pub_valid_profession'),
        ),
        migrations.AddField(
            model_name='clinicalcitationcheck',
            name='checked_by',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='clinical_citation_checks', to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name='clinicalreviewerqualification',
            name='recorded_by',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='clinical_qualifications_recorded', to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name='clinicalreviewerqualification',
            name='reviewer',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='clinical_qualifications', to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name='clinicalcitationcheck',
            name='qualification',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='citation_checks', to='clinical.clinicalreviewerqualification'),
        ),
        migrations.AddField(
            model_name='clinicaldraftreview',
            name='qualification',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='draft_reviews', to='clinical.clinicalreviewerqualification'),
        ),
        migrations.AddField(
            model_name='clinicalperiodicreview',
            name='qualification',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='periodic_reviews', to='clinical.clinicalreviewerqualification'),
        ),
        migrations.AddField(
            model_name='clinicalreviewnotice',
            name='publication',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='review_notices', to='clinical.clinicalpublication'),
        ),
        migrations.AddField(
            model_name='clinicalstatement',
            name='draft',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='statements', to='clinical.clinicaldraft'),
        ),
        migrations.AddField(
            model_name='clinicalstatement',
            name='recorded_by',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='clinical_statements', to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name='clinicalstatementcitation',
            name='recorded_by',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='clinical_statement_citations', to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddField(
            model_name='clinicalstatementcitation',
            name='statement',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='citations', to='clinical.clinicalstatement'),
        ),
        migrations.AddField(
            model_name='clinicalcitationcheck',
            name='citation',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='checks', to='clinical.clinicalstatementcitation'),
        ),
        migrations.AddIndex(
            model_name='clinicalreviewerqualification',
            index=models.Index(fields=['reviewer', '-id'], name='clinical_qual_reviewer_pk_idx'),
        ),
        migrations.AddConstraint(
            model_name='clinicalreviewerqualification',
            constraint=models.CheckConstraint(condition=models.Q(('profession__in', ['pharmacist', 'physician'])), name='clinical_qual_valid_profession'),
        ),
        migrations.AddConstraint(
            model_name='clinicalreviewerqualification',
            constraint=models.CheckConstraint(condition=models.Q(models.Q(('decision', 'recognized'), ('valid_until__isnull', False)), models.Q(('decision', 'withdrawn'), ('valid_until__isnull', True)), _connector='OR'), name='clinical_qual_decision_expiry'),
        ),
        migrations.AddConstraint(
            model_name='clinicalreviewerqualification',
            constraint=models.CheckConstraint(condition=models.Q(('basis', ''), _negated=True), name='clinical_qual_nonempty_basis'),
        ),
        migrations.AddConstraint(
            model_name='clinicalreviewerqualification',
            constraint=models.CheckConstraint(condition=models.Q(('reviewer', models.F('recorded_by')), _negated=True), name='clinical_qual_not_self_recorded'),
        ),
        migrations.AddConstraint(
            model_name='clinicalreviewnotice',
            constraint=models.UniqueConstraint(fields=('publication', 'kind', 'due_on'), name='unique_clinical_review_notice'),
        ),
        migrations.AddConstraint(
            model_name='clinicalreviewnotice',
            constraint=models.CheckConstraint(condition=models.Q(('kind__in', ['due_soon', 'overdue', 'expired'])), name='clinical_notice_valid_kind'),
        ),
        migrations.AddConstraint(
            model_name='clinicalstatement',
            constraint=models.UniqueConstraint(fields=('draft', 'payload_sha256'), name='unique_clinical_statement'),
        ),
        migrations.AddConstraint(
            model_name='clinicalstatement',
            constraint=models.CheckConstraint(condition=models.Q(('section__in', ['indication', 'contraindication', 'warning', 'adverse_effect', 'interaction', 'dosage', 'special_population'])), name='clinical_statement_valid_section'),
        ),
        migrations.AddConstraint(
            model_name='clinicalstatement',
            constraint=models.CheckConstraint(condition=models.Q(models.Q(('body', ''), ('evidence_status__in', ['not_assessed', 'unknown'])), models.Q(('evidence_status__in', ['incomplete_evidence', 'verified_finding', 'verified_negative']), models.Q(('body', ''), _negated=True)), _connector='OR'), name='clinical_statement_status_body'),
        ),
        migrations.AddConstraint(
            model_name='clinicalstatement',
            constraint=models.CheckConstraint(condition=models.Q(models.Q(('section', 'dosage'), _negated=True), ('evidence_status__in', ['not_assessed', 'unknown', 'verified_finding']), _connector='OR'), name='clinical_statement_dosage_status'),
        ),
        migrations.AddConstraint(
            model_name='clinicalstatement',
            constraint=models.CheckConstraint(condition=models.Q(models.Q(('section', 'interaction'), models.Q(('counterpart', ''), _negated=True)), models.Q(models.Q(('section', 'interaction'), _negated=True), ('counterpart', '')), _connector='OR'), name='clinical_statement_counterpart'),
        ),
        migrations.AddConstraint(
            model_name='clinicalstatement',
            constraint=models.CheckConstraint(condition=models.Q(models.Q(('section__in', ['dosage', 'special_population']), _negated=True), models.Q(('population', ''), _negated=True), _connector='OR'), name='clinical_statement_population'),
        ),
        migrations.AddConstraint(
            model_name='clinicalstatementcitation',
            constraint=models.UniqueConstraint(fields=('statement', 'payload_sha256'), name='unique_clinical_statement_citation'),
        ),
        migrations.AddConstraint(
            model_name='clinicalstatementcitation',
            constraint=models.CheckConstraint(condition=models.Q(('relation__in', ['supports', 'contradicts', 'context', 'unclear'])), name='clinical_citation_valid_relation'),
        ),
        migrations.AddConstraint(
            model_name='clinicalcitationcheck',
            constraint=models.CheckConstraint(condition=models.Q(('outcome__in', ['confirmed', 'mismatch', 'inaccessible'])), name='clinical_check_valid_outcome'),
        ),
        migrations.AddConstraint(
            model_name='clinicalcitationcheck',
            constraint=models.CheckConstraint(condition=models.Q(('note', ''), _negated=True), name='clinical_check_nonempty_note'),
        ),
    ]

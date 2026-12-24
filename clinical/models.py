from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q


class ClinicalDraft(models.Model):
    """An unverified private statement and asserted reference, never public content."""
    PATIENT = 'patient'
    PROFESSIONAL = 'professional'
    AUDIENCES = [(PATIENT, 'Patient'), (PROFESSIONAL, 'Professional')]
    INTERACTION_NOT_ASSESSED = 'not_assessed'
    INTERACTION_UNKNOWN = 'unknown'
    INTERACTION_INCOMPLETE_EVIDENCE = 'incomplete_evidence'
    INTERACTION_VERIFIED_NONE = 'verified_no_interaction'
    INTERACTION_KNOWN = 'known_interaction'
    INTERACTION_STATUSES = [
        (INTERACTION_NOT_ASSESSED, 'Not assessed'),
        (INTERACTION_UNKNOWN, 'Unknown'),
        (INTERACTION_INCOMPLETE_EVIDENCE, 'Incomplete evidence'),
        (INTERACTION_VERIFIED_NONE, 'Verified no known interaction'),
        (INTERACTION_KNOWN, 'Known interaction documented'),
    ]
    subject = models.CharField(max_length=200)
    audience = models.CharField(max_length=20, choices=AUDIENCES)
    title = models.CharField(max_length=200)
    statement = models.TextField(max_length=4000)
    interaction_status = models.CharField(max_length=32, choices=INTERACTION_STATUSES, default=INTERACTION_NOT_ASSESSED)
    reference_title = models.CharField(max_length=300)
    reference_url = models.URLField(max_length=200)
    reference_location = models.CharField(max_length=300)
    reference_author = models.CharField(max_length=200, blank=True)
    reference_version = models.CharField(max_length=200, blank=True)
    reference_published_on = models.DateField(null=True, blank=True)
    reference_accessed_on = models.DateField(null=True, blank=True)
    parent = models.ForeignKey('self', on_delete=models.PROTECT, null=True, blank=True, related_name='revisions')
    parent_payload_sha256 = models.CharField(max_length=64, blank=True, default='')
    change_reason = models.TextField(max_length=1000, blank=True)
    payload_sha256 = models.CharField(max_length=64)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='clinical_drafts')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-pk']
        permissions = [
            ('review_clinicaldraft', 'Can record clinical draft editorial reviews'),
            ('publish_clinicaldraft', 'Can publish and withdraw clinical monographs'),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(audience__in=['patient', 'professional']), name='clinical_draft_valid_audience'),
            models.CheckConstraint(
                condition=Q(interaction_status__in=[
                    'not_assessed', 'unknown', 'incomplete_evidence', 'verified_no_interaction', 'known_interaction',
                ]),
                name='clinical_draft_valid_interaction_status',
            ),
            models.CheckConstraint(condition=(Q(parent__isnull=True, parent_payload_sha256='', change_reason='') |
                                             (Q(parent__isnull=False) & ~Q(parent_payload_sha256='') & ~Q(change_reason=''))),
                                   name='clinical_parent_fields_consistent'),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError('Draft versions cannot be edited; create a revision.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Draft versions cannot be deleted through this model.')


class ClinicalDraftReview(models.Model):
    APPROVE = 'approve'
    FURTHER_REVIEW = 'further_review'
    REJECT = 'reject'
    DEFER = 'defer'
    DECISIONS = [
        (APPROVE, 'Approve for publication eligibility'),
        (FURTHER_REVIEW, 'Refer for further review'),
        (REJECT, 'Reject'),
        (DEFER, 'Defer'),
    ]
    draft = models.ForeignKey(ClinicalDraft, on_delete=models.PROTECT, related_name='reviews')
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='clinical_draft_reviews')
    decision = models.CharField(max_length=20, choices=DECISIONS)
    reason = models.TextField(max_length=1000)
    draft_payload_sha256 = models.CharField(max_length=64)
    review_snapshot = models.JSONField()
    # Set on every approval recorded since ADR 0245; null on other decisions and older rows.
    qualification = models.ForeignKey('ClinicalReviewerQualification', on_delete=models.PROTECT, null=True, blank=True,
                                      related_name='draft_reviews')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-pk']
        constraints = [models.CheckConstraint(condition=Q(decision__in=['approve', 'further_review', 'reject', 'defer']),
                                               name='clinical_review_valid_decision')]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError('Reviews cannot be edited; record a new review.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Reviews cannot be deleted through this model.')


class ClinicalReferenceAssertion(models.Model):
    """Supplementary asserted citation for a single draft version; never verified."""
    RELATIONS = [('supports', 'Claimed support'), ('contradicts', 'Claimed contradiction'),
                 ('context', 'Context'), ('unclear', 'Unclear relationship')]
    draft = models.ForeignKey(ClinicalDraft, on_delete=models.PROTECT, related_name='additional_references')
    draft_payload_sha256 = models.CharField(max_length=64)
    reference_title = models.CharField(max_length=300)
    reference_url = models.URLField(max_length=200)
    reference_location = models.CharField(max_length=300)
    reference_author = models.CharField(max_length=200, blank=True)
    reference_version = models.CharField(max_length=200, blank=True)
    reference_published_on = models.DateField(null=True, blank=True)
    reference_accessed_on = models.DateField(null=True, blank=True)
    relation = models.CharField(max_length=20, choices=RELATIONS)
    payload_sha256 = models.CharField(max_length=64)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='clinical_reference_assertions')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        default_permissions = ()  # clinical draft add/view permissions govern the workflow
        ordering = ['pk']
        constraints = [
            models.UniqueConstraint(fields=['draft', 'payload_sha256'], name='unique_clinical_reference_assertion'),
            models.CheckConstraint(condition=Q(relation__in=['supports', 'contradicts', 'context', 'unclear']),
                                   name='clinical_reference_valid_relation'),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError('Reference assertions cannot be edited; record a new assertion.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Reference assertions cannot be deleted through this model.')


class ClinicalStatement(models.Model):
    """One typed claim, or one explicit evidence gap, belonging to a single draft version."""
    INDICATION = 'indication'
    CONTRAINDICATION = 'contraindication'
    WARNING = 'warning'
    ADVERSE_EFFECT = 'adverse_effect'
    INTERACTION = 'interaction'
    DOSAGE = 'dosage'
    SPECIAL_POPULATION = 'special_population'
    SECTIONS = [
        (INDICATION, 'Indication'),
        (CONTRAINDICATION, 'Contraindication'),
        (WARNING, 'Warning or precaution'),
        (ADVERSE_EFFECT, 'Adverse effect'),
        (INTERACTION, 'Interaction'),
        (DOSAGE, 'Dosage'),
        (SPECIAL_POPULATION, 'Special population'),
    ]
    NOT_ASSESSED = 'not_assessed'
    UNKNOWN = 'unknown'
    INCOMPLETE_EVIDENCE = 'incomplete_evidence'
    VERIFIED_FINDING = 'verified_finding'
    VERIFIED_NEGATIVE = 'verified_negative'
    EVIDENCE_STATUSES = [
        (NOT_ASSESSED, 'Not assessed'),
        (UNKNOWN, 'Unknown'),
        (INCOMPLETE_EVIDENCE, 'Incomplete evidence'),
        (VERIFIED_FINDING, 'Finding with checked supporting evidence'),
        (VERIFIED_NEGATIVE, 'Negative finding with checked supporting evidence'),
    ]
    draft = models.ForeignKey(ClinicalDraft, on_delete=models.PROTECT, related_name='statements')
    draft_payload_sha256 = models.CharField(max_length=64)
    section = models.CharField(max_length=24, choices=SECTIONS)
    evidence_status = models.CharField(max_length=24, choices=EVIDENCE_STATUSES)
    body = models.TextField(max_length=1000, blank=True)
    population = models.CharField(max_length=200, blank=True)
    counterpart = models.CharField(max_length=200, blank=True)
    ai_assisted = models.BooleanField(default=False)
    payload_sha256 = models.CharField(max_length=64)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='clinical_statements')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        default_permissions = ()  # clinical draft add/view permissions govern the workflow
        ordering = ['pk']
        constraints = [
            models.UniqueConstraint(fields=['draft', 'payload_sha256'], name='unique_clinical_statement'),
            models.CheckConstraint(
                condition=Q(section__in=['indication', 'contraindication', 'warning', 'adverse_effect',
                                         'interaction', 'dosage', 'special_population']),
                name='clinical_statement_valid_section',
            ),
            # A gap carries no claim text, so it can never be read as a finding.
            models.CheckConstraint(
                condition=(Q(evidence_status__in=['not_assessed', 'unknown'], body='') |
                           (Q(evidence_status__in=['incomplete_evidence', 'verified_finding', 'verified_negative'])
                            & ~Q(body=''))),
                name='clinical_statement_status_body',
            ),
            models.CheckConstraint(
                condition=(~Q(section='dosage') |
                           Q(evidence_status__in=['not_assessed', 'unknown', 'verified_finding'])),
                name='clinical_statement_dosage_status',
            ),
            models.CheckConstraint(
                condition=((Q(section='interaction') & ~Q(counterpart='')) |
                           (~Q(section='interaction') & Q(counterpart=''))),
                name='clinical_statement_counterpart',
            ),
            models.CheckConstraint(
                condition=(~Q(section__in=['dosage', 'special_population']) | ~Q(population='')),
                name='clinical_statement_population',
            ),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError('Clinical statements cannot be edited; create a draft revision.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Clinical statements cannot be deleted through this model.')


class ClinicalStatementCitation(models.Model):
    """Asserted evidence for one statement, with its exact location in the source."""
    statement = models.ForeignKey(ClinicalStatement, on_delete=models.PROTECT, related_name='citations')
    statement_payload_sha256 = models.CharField(max_length=64)
    reference_title = models.CharField(max_length=300)
    reference_url = models.URLField(max_length=200)
    reference_location = models.CharField(max_length=300)
    reference_author = models.CharField(max_length=200, blank=True)
    reference_version = models.CharField(max_length=200, blank=True)
    reference_published_on = models.DateField(null=True, blank=True)
    reference_accessed_on = models.DateField(null=True, blank=True)
    relation = models.CharField(max_length=20, choices=ClinicalReferenceAssertion.RELATIONS)
    payload_sha256 = models.CharField(max_length=64)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                    related_name='clinical_statement_citations')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        default_permissions = ()
        ordering = ['pk']
        constraints = [
            models.UniqueConstraint(fields=['statement', 'payload_sha256'], name='unique_clinical_statement_citation'),
            models.CheckConstraint(condition=Q(relation__in=['supports', 'contradicts', 'context', 'unclear']),
                                   name='clinical_citation_valid_relation'),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError('Statement citations cannot be edited; create a draft revision.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Statement citations cannot be deleted through this model.')


class ClinicalReviewerQualification(models.Model):
    """Append-only record that someone else checked a reviewer's professional standing."""
    PHARMACIST = 'pharmacist'
    PHYSICIAN = 'physician'
    PROFESSIONS = [(PHARMACIST, 'Pharmacist'), (PHYSICIAN, 'Physician')]
    RECOGNIZED = 'recognized'
    WITHDRAWN = 'withdrawn'
    DECISIONS = [(RECOGNIZED, 'Recognized'), (WITHDRAWN, 'Withdrawn')]
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='clinical_qualifications')
    profession = models.CharField(max_length=20, choices=PROFESSIONS)
    decision = models.CharField(max_length=20, choices=DECISIONS)
    basis = models.TextField(max_length=1000)
    valid_until = models.DateField(null=True, blank=True)
    qualification_sha256 = models.CharField(max_length=64)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                    related_name='clinical_qualifications_recorded')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        default_permissions = ()
        permissions = [('manage_clinicalqualification', 'Can record clinical reviewer qualifications')]
        ordering = ['-pk']
        indexes = [models.Index(fields=['reviewer', '-id'], name='clinical_qual_reviewer_pk_idx')]
        constraints = [
            models.CheckConstraint(condition=Q(profession__in=['pharmacist', 'physician']),
                                   name='clinical_qual_valid_profession'),
            models.CheckConstraint(condition=(Q(decision='recognized', valid_until__isnull=False) |
                                              Q(decision='withdrawn', valid_until__isnull=True)),
                                   name='clinical_qual_decision_expiry'),
            models.CheckConstraint(condition=~Q(basis=''), name='clinical_qual_nonempty_basis'),
            models.CheckConstraint(condition=~Q(reviewer=F('recorded_by')), name='clinical_qual_not_self_recorded'),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError('Reviewer qualifications cannot be edited; record a new entry.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Reviewer qualifications cannot be deleted; record a revocation.')


class ClinicalCitationCheck(models.Model):
    """A reviewer's record of opening one cited source at its stated location."""
    CONFIRMED = 'confirmed'
    MISMATCH = 'mismatch'
    INACCESSIBLE = 'inaccessible'
    OUTCOMES = [
        (CONFIRMED, 'Source opened; the stated relation holds at the stated location'),
        (MISMATCH, 'Source opened; the stated relation or location does not hold'),
        (INACCESSIBLE, 'Source could not be opened'),
    ]
    citation = models.ForeignKey(ClinicalStatementCitation, on_delete=models.PROTECT, related_name='checks')
    citation_payload_sha256 = models.CharField(max_length=64)
    outcome = models.CharField(max_length=20, choices=OUTCOMES)
    note = models.TextField(max_length=1000)
    check_sha256 = models.CharField(max_length=64)
    qualification = models.ForeignKey(ClinicalReviewerQualification, on_delete=models.PROTECT,
                                      related_name='citation_checks')
    checked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                   related_name='clinical_citation_checks')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        default_permissions = ()
        ordering = ['-pk']
        constraints = [
            models.CheckConstraint(condition=Q(outcome__in=['confirmed', 'mismatch', 'inaccessible']),
                                   name='clinical_check_valid_outcome'),
            models.CheckConstraint(condition=~Q(note=''), name='clinical_check_nonempty_note'),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError('Citation checks cannot be edited; record a new check.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Citation checks cannot be deleted through this model.')


class ClinicalPublication(models.Model):
    """Immutable public release of a clinically approved draft with separated publisher."""
    CORRECTION = 'correction'
    UPDATE = 'update'
    CHANGE_KINDS = [(CORRECTION, 'Correction of an error'), (UPDATE, 'Update for newer evidence')]
    draft = models.OneToOneField(ClinicalDraft, on_delete=models.PROTECT, related_name='publication')
    draft_payload_sha256 = models.CharField(max_length=64)
    approving_review = models.OneToOneField(ClinicalDraftReview, on_delete=models.PROTECT, related_name='publication')
    evidence_fingerprint = models.CharField(max_length=64)
    supersedes = models.OneToOneField('self', on_delete=models.PROTECT, null=True, blank=True, related_name='superseded_by')
    supersedes_sha256 = models.CharField(max_length=64, blank=True, default='')
    version_number = models.PositiveIntegerField()
    subject = models.CharField(max_length=200)
    subject_normalized = models.CharField(max_length=200, db_index=True)
    search_text = models.TextField(editable=False, default='')
    audience = models.CharField(max_length=20, choices=ClinicalDraft.AUDIENCES)
    title = models.CharField(max_length=200)
    statement = models.TextField(max_length=4000)
    interaction_status = models.CharField(max_length=32, choices=ClinicalDraft.INTERACTION_STATUSES)
    scope_notice = models.CharField(max_length=300)
    reference_title = models.CharField(max_length=300)
    reference_url = models.URLField(max_length=200)
    reference_location = models.CharField(max_length=300)
    reference_author = models.CharField(max_length=200, blank=True)
    reference_version = models.CharField(max_length=200, blank=True)
    reference_published_on = models.DateField(null=True, blank=True)
    reference_accessed_on = models.DateField(null=True, blank=True)
    citations_snapshot = models.JSONField(default=list)
    statements_snapshot = models.JSONField(default=list, blank=True)
    change_kind = models.CharField(max_length=20, choices=CHANGE_KINDS, blank=True, default='')
    change_note = models.CharField(max_length=300, blank=True, default='')
    reviewer_profession = models.CharField(max_length=20, choices=ClinicalReviewerQualification.PROFESSIONS,
                                           blank=True, default='')
    reviewed_at = models.DateTimeField()
    published_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='clinical_publications')
    published_at = models.DateTimeField(auto_now_add=True)
    next_review_due_on = models.DateField()
    publication_sha256 = models.CharField(max_length=64)

    class Meta:
        default_permissions = ()
        ordering = ['-pk']
        indexes = [
            models.Index(fields=['audience', '-id'], name='clinical_pub_aud_pk_idx'),
            models.Index(fields=['subject_normalized', 'id'], name='clinical_pub_subj_pk_idx'),
            models.Index(fields=['next_review_due_on', '-id'], name='clinical_pub_due_idx'),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(audience__in=['patient', 'professional']), name='clinical_pub_valid_audience'),
            models.CheckConstraint(
                condition=Q(interaction_status__in=[
                    'not_assessed', 'unknown', 'incomplete_evidence', 'verified_no_interaction', 'known_interaction',
                ]),
                name='clinical_pub_valid_interaction',
            ),
            models.CheckConstraint(condition=Q(version_number__gte=1), name='clinical_pub_positive_version'),
            models.CheckConstraint(
                condition=(Q(supersedes__isnull=True, supersedes_sha256='', version_number=1) |
                           (Q(supersedes__isnull=False) & ~Q(supersedes_sha256='') & Q(version_number__gte=2))),
                name='clinical_pub_supersedes_consistent',
            ),
            models.CheckConstraint(condition=~Q(scope_notice=''), name='clinical_pub_nonempty_scope'),
            models.CheckConstraint(
                condition=(Q(change_kind='', change_note='') |
                           (Q(change_kind__in=['correction', 'update'], supersedes__isnull=False) & ~Q(change_note=''))),
                name='clinical_pub_change_consistent',
            ),
            models.CheckConstraint(condition=Q(reviewer_profession__in=['', 'pharmacist', 'physician']),
                                   name='clinical_pub_valid_profession'),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError('Clinical publications cannot be edited; publish a superseding version.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Clinical publications cannot be deleted; record a withdrawal.')


class ClinicalPublicationWithdrawal(models.Model):
    """Immutable withdrawal removing a clinical publication from public visibility."""
    publication = models.OneToOneField(ClinicalPublication, on_delete=models.PROTECT, related_name='withdrawal')
    publication_sha256 = models.CharField(max_length=64)
    reason = models.TextField(max_length=1000)
    withdrawn_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='clinical_withdrawals')
    withdrawn_at = models.DateTimeField(auto_now_add=True)
    withdrawal_sha256 = models.CharField(max_length=64)

    class Meta:
        default_permissions = ()
        ordering = ['-pk']
        constraints = [
            models.CheckConstraint(condition=~Q(reason=''), name='clinical_withdrawal_nonempty_reason'),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError('Publication withdrawals cannot be edited.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Publication withdrawals cannot be deleted.')


class ClinicalPeriodicReview(models.Model):
    """Append-only scheduled/periodic clinical re-review of an active publication."""
    REAFFIRMED = 'reaffirmed'
    REVISION_NEEDED = 'revision_needed'
    WITHDRAW_RECOMMENDED = 'withdraw_recommended'
    DECISIONS = [
        (REAFFIRMED, 'Reaffirmed'),
        (REVISION_NEEDED, 'Revision needed'),
        (WITHDRAW_RECOMMENDED, 'Withdrawal recommended'),
    ]
    publication = models.ForeignKey(ClinicalPublication, on_delete=models.PROTECT, related_name='periodic_reviews')
    publication_sha256 = models.CharField(max_length=64)
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='clinical_periodic_reviews')
    decision = models.CharField(max_length=32, choices=DECISIONS)
    reason = models.TextField(max_length=1000)
    next_review_due_on = models.DateField(null=True, blank=True)
    # Set on every reaffirmation recorded since ADR 0245; null on other decisions and older rows.
    qualification = models.ForeignKey('ClinicalReviewerQualification', on_delete=models.PROTECT, null=True, blank=True,
                                      related_name='periodic_reviews')
    reviewed_at = models.DateTimeField(auto_now_add=True)
    review_sha256 = models.CharField(max_length=64)

    class Meta:
        default_permissions = ()
        ordering = ['-pk']
        indexes = [
            models.Index(fields=['publication', '-id'], name='clinical_periodic_pub_pk_idx'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(decision__in=['reaffirmed', 'revision_needed', 'withdraw_recommended']),
                name='clinical_periodic_valid_decision',
            ),
            models.CheckConstraint(
                condition=(Q(decision='reaffirmed', next_review_due_on__isnull=False) |
                           (~Q(decision='reaffirmed') & Q(next_review_due_on__isnull=True))),
                name='clinical_periodic_due_date_consistent',
            ),
            models.CheckConstraint(condition=~Q(reason=''), name='clinical_periodic_nonempty_reason'),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError('Periodic reviews cannot be edited; record a new review.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Periodic reviews cannot be deleted.')


class ClinicalReviewNotice(models.Model):
    """One in-app reminder that a publication reached a re-review stage; never a delivery receipt."""
    DUE_SOON = 'due_soon'
    OVERDUE = 'overdue'
    EXPIRED = 'expired'
    KINDS = [(DUE_SOON, 'Due soon'), (OVERDUE, 'Overdue'), (EXPIRED, 'Expired')]
    publication = models.ForeignKey(ClinicalPublication, on_delete=models.PROTECT, related_name='review_notices')
    kind = models.CharField(max_length=20, choices=KINDS)
    due_on = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        default_permissions = ()
        ordering = ['-pk']
        constraints = [
            models.UniqueConstraint(fields=['publication', 'kind', 'due_on'], name='unique_clinical_review_notice'),
            models.CheckConstraint(condition=Q(kind__in=['due_soon', 'overdue', 'expired']),
                                   name='clinical_notice_valid_kind'),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError('Review notices cannot be edited.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Review notices cannot be deleted.')

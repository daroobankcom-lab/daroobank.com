from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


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


class ClinicalPublication(models.Model):
    """Immutable public release of a clinically approved draft with separated publisher."""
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


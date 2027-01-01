from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


CATEGORY_LABELS = {
    'official_consumer': 'مصرف‌کننده اعلام‌شده', 'retail': 'خرده‌فروشی',
    'manufacturer': 'تولیدکننده', 'wholesale': 'عمده‌فروشی', 'unit': 'واحد',
}
UNIT_LABELS = {'package': 'بسته', 'tablet': 'قرص', 'capsule': 'کپسول', 'ampoule': 'آمپول', 'vial': 'ویال', 'ml': 'میلی‌لیتر'}
CURRENCY_LABELS = {'RIAL': 'ریال', 'TOMAN': 'تومان'}


class PriceCandidate(models.Model):
    """A staged source assertion, never an approved or publicly visible price."""
    MATCH_SUGGESTED = 'suggested'
    MATCH_AMBIGUOUS = 'ambiguous'
    MATCH_UNMATCHED = 'unmatched'
    MATCH_CHOICES = [
        (MATCH_SUGGESTED, 'Suggested for review'),
        (MATCH_AMBIGUOUS, 'Ambiguous'),
        (MATCH_UNMATCHED, 'Unmatched'),
    ]

    source_name = models.CharField(max_length=200)
    source_url = models.URLField(max_length=200)
    source_record_id = models.CharField(max_length=160)
    payload_sha256 = models.CharField(max_length=64)
    # Retain only the validated, structured CSV fields, not arbitrary raw files.
    source_fields = models.JSONField()
    original_amount = models.CharField(max_length=50)
    original_currency = models.CharField(max_length=5)
    amount_rial = models.PositiveBigIntegerField()
    price_category = models.CharField(max_length=24)
    unit = models.CharField(max_length=16)
    effective_date = models.DateField(null=True, blank=True)
    source_published_date = models.DateField(null=True, blank=True)
    collected_at = models.DateTimeField(auto_now_add=True)
    staged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='staged_price_candidates',
    )
    source_rights_attested = models.BooleanField(default=False)
    suggested_product = models.ForeignKey(
        'catalog.ProductPresentation', on_delete=models.PROTECT,
        null=True, blank=True, related_name='price_suggestions',
    )
    match_status = models.CharField(max_length=12, choices=MATCH_CHOICES)

    class Meta:
        permissions = [('review_pricecandidate', 'Can record preliminary price candidate reviews')]
        constraints = [
            models.UniqueConstraint(
                fields=['source_url', 'source_record_id', 'payload_sha256'],
                name='unique_price_candidate_source_revision',
            ),
            models.CheckConstraint(condition=models.Q(amount_rial__gt=0), name='candidate_positive_rial'),
            models.CheckConstraint(
                condition=(models.Q(match_status='suggested', suggested_product__isnull=False)
                           | models.Q(match_status__in=['ambiguous', 'unmatched'], suggested_product__isnull=True)),
                name='candidate_suggestion_consistent',
            ),
        ]
        indexes = [models.Index(fields=['source_url', 'source_record_id'])]


class PriceCandidateReview(models.Model):
    """Preliminary identity triage only; not a price approval or publication."""
    ACCEPT_SUGGESTION = 'accept_suggestion'
    REJECT = 'reject'
    DEFER = 'defer'
    DECISIONS = [
        (ACCEPT_SUGGESTION, 'Accept preliminary suggestion'),
        (REJECT, 'Reject candidate'),
        (DEFER, 'Request further investigation'),
    ]
    candidate = models.ForeignKey(PriceCandidate, on_delete=models.PROTECT, related_name='reviews')
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='price_reviews')
    decision = models.CharField(max_length=24, choices=DECISIONS)
    reason = models.TextField(max_length=1000)
    reviewed_product = models.ForeignKey(
        'catalog.ProductPresentation', on_delete=models.PROTECT,
        null=True, blank=True, related_name='preliminary_price_reviews',
    )
    candidate_payload_sha256 = models.CharField(max_length=64)
    product_identity_sha256 = models.CharField(max_length=64, blank=True)
    review_snapshot = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-pk']
        constraints = [
            models.CheckConstraint(
                condition=(models.Q(decision='accept_suggestion', reviewed_product__isnull=False)
                           | models.Q(decision__in=['reject', 'defer'], reviewed_product__isnull=True)),
                name='review_product_matches_decision',
            ),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError('Review records cannot be edited; add a new review instead.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Review records cannot be deleted through this model.')


class FlagListField(models.JSONField):
    """Recorded flag codes; a stored value that cannot be decoded loads as None.

    Otherwise one corrupt row would raise in every query that reads it, the
    public price list included. The column is an ordinary JSONField.
    """

    def from_db_value(self, value, expression, connection):
        try:
            return super().from_db_value(value, expression, connection)
        except (ValueError, RecursionError):
            return None

    def deconstruct(self):
        name, _path, args, kwargs = super().deconstruct()
        return name, 'django.db.models.JSONField', args, kwargs


class PriceObservation(models.Model):
    """An approved package-level price observation, never a staged assertion.

    Price belongs to the evidence-identified package the foreign key names, not
    to a name, an ingredient or a brand. Original decimal amount and declared
    currency stay separate from the canonical exact integer Rial amount, and the
    five source/collection/verification/publication timestamps stay separate
    columns. Approval and publication are append-only decisions recorded by
    ``PriceObservationDecision``; this row only carries the current status.
    """

    STATUS_DRAFT = 'draft'
    STATUS_SUBMITTED = 'submitted'
    STATUS_APPROVED = 'approved'
    STATUS_PUBLISHED = 'published'
    STATUS_WITHDRAWN = 'withdrawn'
    STATUS_CHOICES = [
        (STATUS_DRAFT, 'Draft'),
        (STATUS_SUBMITTED, 'Submitted for review'),
        (STATUS_APPROVED, 'Approved, not published'),
        (STATUS_PUBLISHED, 'Published'),
        (STATUS_WITHDRAWN, 'Withdrawn from publication'),
    ]

    package = models.ForeignKey(
        'catalog.ProductPresentation', on_delete=models.PROTECT,
        related_name='price_observations',
    )
    candidate = models.ForeignKey(
        PriceCandidate, on_delete=models.PROTECT, related_name='observations',
    )
    # Source ownership and revision, copied from the staged candidate so the
    # observation stays traceable if the candidate view changes.
    source_name = models.CharField(max_length=200)
    source_url = models.URLField(max_length=200)
    source_record_id = models.CharField(max_length=160)
    source_revision = models.CharField(max_length=64)
    original_amount = models.DecimalField(max_digits=19, decimal_places=1)
    declared_currency = models.CharField(max_length=5)
    amount_rial = models.PositiveBigIntegerField()
    price_category = models.CharField(max_length=24)
    unit = models.CharField(max_length=16)
    # Five timestamps, never collapsed: source effective (nullable when the
    # source does not state it), source publication, collection, verification
    # and DarooBank publication.
    source_effective_date = models.DateField(null=True, blank=True)
    source_published_date = models.DateField()
    collected_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)

    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default=STATUS_DRAFT)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='authored_price_observations',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    # The comparable predecessor is only ever filled by approval against an
    # approved observation for the same package, category, unit and currency
    # with a strictly earlier effective date; all three columns move together
    # so a percentage can never exist without the observation it came from.
    previous_observation = models.ForeignKey(
        'self', on_delete=models.PROTECT, null=True, blank=True,
        related_name='successors',
    )
    previous_amount = models.PositiveBigIntegerField(null=True, blank=True)
    change_percent = models.DecimalField(max_digits=25, decimal_places=2, null=True, blank=True)
    anomaly_flagged = models.BooleanField(default=False)
    # Machine-readable exception codes recorded at approval (see
    # ``pricing.anomalies``). An empty list means approval found no exception;
    # a non-empty list always has ``anomaly_flagged`` set, so a flagged
    # observation can only be published with a recorded reason.
    anomaly_reasons = FlagListField(default=list, blank=True)

    @property
    def _latest_decision(self):
        return self.decisions.order_by('-pk').first()

    @property
    def review_cycle(self):
        """Cycle derived from append-only history, not a second mutable state."""
        latest = self._latest_decision
        return latest.review_cycle if latest is not None else 1

    @property
    def re_review_required(self):
        """Whether the latest submitted transition is a fresh-cycle request."""
        latest = self._latest_decision
        return bool(latest is not None and latest.re_review_request
                    and self.status == self.STATUS_SUBMITTED)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount_rial__gt=0), name='observation_positive_rial',
            ),
            models.CheckConstraint(
                condition=models.Q(original_amount__gt=0), name='observation_positive_amount',
            ),
            models.CheckConstraint(
                condition=(models.Q(previous_observation__isnull=True,
                                    previous_amount__isnull=True,
                                    change_percent__isnull=True)
                           | models.Q(previous_observation__isnull=False,
                                      previous_amount__isnull=False,
                                      change_percent__isnull=False)),
                name='observation_comparison_is_complete',
            ),
            models.CheckConstraint(
                condition=(models.Q(status__in=['draft', 'submitted'])
                           | models.Q(verified_at__isnull=False)),
                name='observation_approval_requires_verification',
            ),
            models.CheckConstraint(
                condition=(~models.Q(status='published')
                           | models.Q(published_at__isnull=False)),
                name='observation_publication_requires_timestamp',
            ),
            models.CheckConstraint(
                condition=(models.Q(published_at__isnull=True)
                           | (models.Q(verified_at__isnull=False)
                              & models.Q(published_at__gte=models.F('verified_at')))),
                name='observation_publication_after_verification',
            ),
        ]
        indexes = [
            models.Index(
                fields=['package', 'price_category', 'unit', 'declared_currency',
                        'source_effective_date'],
                name='observation_comparable_order',
            ),
        ]

    # Display only: a value without a label is shown as unknown, never guessed.
    @property
    def category_label(self):
        return CATEGORY_LABELS.get(self.price_category, 'نامشخص')

    @property
    def unit_label(self):
        return UNIT_LABELS.get(self.unit, 'نامشخص')

    @property
    def currency_label(self):
        return CURRENCY_LABELS.get(self.declared_currency, 'واحد پول نامشخص')

    @property
    def amount_rial_grouped(self):
        return f'{self.amount_rial:,}'

    @property
    def previous_amount_grouped(self):
        return '' if self.previous_amount is None else f'{self.previous_amount:,}'


class PriceObservationAnomalyReasonsSnapshot(models.Model):
    """Rollback-preserved copy of ``PriceObservation.anomaly_reasons``.

    Migration pair 0004/0005 (AI-05 Stage-A repair): rolling ``pricing`` back
    past the anomaly-reasons column snapshots current values here first, and
    rolling forward again restores them, so the recorded anomaly history is
    not destroyed by a rollback/reapply round trip. One row per observation;
    the latest snapshot wins. PROTECT keeps a snapshot from vanishing with
    its observation.
    """

    observation = models.OneToOneField(
        PriceObservation, on_delete=models.PROTECT, related_name='anomaly_reasons_snapshot',
    )
    reasons = models.JSONField(default=list)


class PriceObservationDecision(models.Model):
    """An append-only submit, approve, reject, publish or withdraw decision."""

    SUBMIT = 'submit'
    APPROVE = 'approve'
    REJECT = 'reject'
    PUBLISH = 'publish'
    WITHDRAW = 'withdraw'
    ACTIONS = [
        (SUBMIT, 'Submit for review'),
        (APPROVE, 'Approve observation'),
        (REJECT, 'Reject and return to draft'),
        (PUBLISH, 'Publish observation'),
        (WITHDRAW, 'Withdraw observation from publication'),
    ]

    observation = models.ForeignKey(
        PriceObservation, on_delete=models.PROTECT, related_name='decisions',
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='price_observation_decisions',
    )
    action = models.CharField(max_length=16, choices=ACTIONS)
    reason = models.TextField(max_length=1000, blank=True)
    # Cycle, request marker, previous decision ID, and the exact candidate/package
    # snapshots are kept together so old decisions remain self-describing without
    # adding a parallel audit table or another foreign key.  Legacy rows have an
    # empty snapshot and retain the existing current-row publication checks.
    review_snapshot = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def _snapshot_value(self, key, default):
        value = self.review_snapshot.get(key, default) if isinstance(self.review_snapshot, dict) else default
        return value

    @property
    def review_cycle(self):
        value = self._snapshot_value('review_cycle', 1)
        return value if type(value) is int and value >= 1 else 1

    @property
    def re_review_request(self):
        return self._snapshot_value('re_review_request', False) is True

    @property
    def re_review_reasons(self):
        value = self._snapshot_value('re_review_reasons', [])
        if not isinstance(value, list):
            return []
        return [item for item in value if isinstance(item, str)]

    @property
    def previous_decision_id(self):
        value = self._snapshot_value('previous_decision_id', None)
        return value if type(value) is int and value > 0 else None

    @property
    def evidence_sha256(self):
        value = self._snapshot_value('candidate_sha256', '')
        return value if isinstance(value, str) else ''

    @property
    def package_sha256(self):
        value = self._snapshot_value('package_sha256', '')
        return value if isinstance(value, str) else ''

    class Meta:
        ordering = ['-pk']

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError('Observation decisions cannot be edited; add a new decision instead.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Observation decisions cannot be deleted through this model.')

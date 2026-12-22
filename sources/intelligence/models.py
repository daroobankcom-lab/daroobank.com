"""Registry, authorization, check, comparison-state and finding records.

Everything here is private and advisory. No row in this module is a medicine
record, a price or clinical content, and nothing here points at one with a
foreign key: a finding names internal catalog IDs as evidence only.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q


class AppendOnlyRecord(models.Model):
    """Ordinary instance writes cannot rewrite history; not a tamper-proof store."""

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError('Source intelligence history cannot be edited; add a new record instead.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Source intelligence history cannot be deleted through this model.')


class MonitoredSource(models.Model):
    """One registered source and how it may be read; registration grants no access."""
    UNDETERMINED = 'undetermined'
    FILE_CSV = 'file_csv'
    FILE_JSON = 'file_json'
    API_JSON = 'api_json'
    METHODS = [(UNDETERMINED, 'No permitted access established'), (FILE_CSV, 'Authorized CSV export'),
               (FILE_JSON, 'Authorized JSON export'), (API_JSON, 'Authorized HTTPS JSON API')]
    FULL = 'full_snapshot'
    INCREMENTAL = 'incremental'
    COVERAGE = [(FULL, 'Every delivery lists every entry'), (INCREMENTAL, 'Deliveries list changed entries only')]

    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=200)
    authority = models.CharField(max_length=200)
    official_url = models.URLField(max_length=200)
    access_method = models.CharField(max_length=12, choices=METHODS, default=UNDETERMINED)
    endpoint_url = models.URLField(max_length=200, blank=True)
    coverage = models.CharField(max_length=13, choices=COVERAGE, default=FULL)
    field_map = models.JSONField(default=dict)
    status_map = models.JSONField(default=dict)
    restrictions = models.TextField(max_length=1000, blank=True)
    interval_hours = models.PositiveSmallIntegerField(default=168)
    enabled = models.BooleanField(default=True)
    config_version = models.PositiveIntegerField(default=1)
    registered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    registered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        default_permissions = ()
        permissions = [
            ('view_sourceintelligence', 'Can view official-source intelligence'),
            ('manage_sourceintelligence', 'Can register and configure monitored sources'),
            ('authorize_sourceintelligence', 'Can record or revoke monitored source authorizations'),
            ('run_sourceintelligence', 'Can start checks of authorized sources'),
            ('review_sourceintelligence', 'Can record preliminary reviews of source findings and held checks'),
        ]
        ordering = ['code']
        constraints = [
            models.CheckConstraint(condition=Q(access_method__in=['undetermined', 'file_csv', 'file_json', 'api_json']),
                                   name='monitored_source_known_method'),
            models.CheckConstraint(condition=Q(coverage__in=['full_snapshot', 'incremental']),
                                   name='monitored_source_known_coverage'),
            models.CheckConstraint(condition=Q(interval_hours__gte=1, interval_hours__lte=8784),
                                   name='monitored_source_interval_range'),
        ]

    def delete(self, *args, **kwargs):
        raise ValidationError('Monitored sources cannot be deleted; disable the source instead.')


class SourceAuthorization(AppendOnlyRecord):
    """A named person's decision to permit or stop checks; not legal proof."""
    AUTHORIZE = 'authorize'
    REVOKE = 'revoke'
    DECISIONS = [(AUTHORIZE, 'Authorize'), (REVOKE, 'Revoke')]
    source = models.ForeignKey(MonitoredSource, on_delete=models.PROTECT, related_name='authorizations')
    claim = models.ForeignKey('sources.SourceClaim', on_delete=models.PROTECT, related_name='authorizations')
    decision = models.CharField(max_length=9, choices=DECISIONS)
    reason = models.TextField(max_length=1000)
    # What was authorized. Changing the access path or retained fields voids it.
    scope_sha256 = models.CharField(max_length=64)
    claim_sha256 = models.CharField(max_length=64)
    starts_on = models.DateField()
    expires_on = models.DateField()
    min_interval_minutes = models.PositiveIntegerField(default=1440)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    decided_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        default_permissions = ()
        ordering = ['-pk']
        constraints = [
            models.CheckConstraint(condition=Q(decision__in=['authorize', 'revoke']), name='source_authorization_decision'),
            models.CheckConstraint(condition=Q(starts_on__lte=F('expires_on')), name='source_authorization_date_order'),
            models.CheckConstraint(condition=Q(min_interval_minutes__gte=60), name='source_authorization_min_interval'),
        ]


class SourceCheck(models.Model):
    """One attempt to read a source. Only an ``applied`` check moves comparison state."""
    RUNNING = 'running'
    APPLIED = 'applied'
    DUPLICATE = 'duplicate'
    PARTIAL = 'partial'
    HELD = 'held'
    DISCARDED = 'discarded'
    FAILED = 'failed'
    REFUSED = 'refused'
    STATES = [(RUNNING, 'Running'), (APPLIED, 'Applied'), (DUPLICATE, 'Same content as the applied check'),
              (PARTIAL, 'Partial, not compared'), (HELD, 'Held for human decision'),
              (DISCARDED, 'Held check discarded'), (FAILED, 'Failed'), (REFUSED, 'Refused, access not permitted')]

    source = models.ForeignKey(MonitoredSource, on_delete=models.PROTECT, related_name='checks')
    authorization = models.ForeignKey(SourceAuthorization, null=True, blank=True, on_delete=models.PROTECT,
                                      related_name='checks')
    # Null only for a scheduled command run, which acts under the authorization above.
    started_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT,
                                   related_name='+')
    started_at = models.DateTimeField(auto_now_add=True)
    heartbeat_at = models.DateTimeField()
    finished_at = models.DateTimeField(null=True, blank=True)
    state = models.CharField(max_length=9, choices=STATES, default=RUNNING)
    failure_code = models.CharField(max_length=40, blank=True)
    attempt = models.PositiveSmallIntegerField(default=1)
    config_version = models.PositiveIntegerField()
    content_sha256 = models.CharField(max_length=64, blank=True)
    checkpoint = models.JSONField(default=dict)
    columns = models.JSONField(default=list)
    declared_total = models.PositiveIntegerField(null=True, blank=True)
    rows_seen = models.PositiveIntegerField(default=0)
    rows_rejected = models.PositiveIntegerField(default=0)
    new_count = models.PositiveIntegerField(default=0)
    changed_count = models.PositiveIntegerField(default=0)
    missing_count = models.PositiveIntegerField(default=0)

    class Meta:
        default_permissions = ()
        ordering = ['-pk']
        constraints = [models.CheckConstraint(condition=Q(state__in=[
            'running', 'applied', 'duplicate', 'partial', 'held', 'discarded', 'failed', 'refused']),
            name='source_check_known_state')]

    def delete(self, *args, **kwargs):
        raise ValidationError('Source checks cannot be deleted through this model.')


class SourceCheckRow(models.Model):
    """Transient staging for an unfinished or held check; removed once applied or superseded."""
    source_check = models.ForeignKey(SourceCheck, on_delete=models.PROTECT, related_name='rows')
    ordinal = models.PositiveIntegerField()
    record_key = models.CharField(max_length=160)
    payload_sha256 = models.CharField(max_length=64)
    fields = models.JSONField()

    class Meta:
        default_permissions = ()
        ordering = ['ordinal']
        constraints = [models.UniqueConstraint(fields=['source_check', 'ordinal'], name='source_check_row_ordinal')]


class ExternalRecord(models.Model):
    """The last applied state of one external entry; not a catalog record."""
    PRESENT = 'present'
    MISSING = 'missing'
    REMOVED = 'removed'
    PRESENCE = [(PRESENT, 'Present'), (MISSING, 'Absent once, unconfirmed'), (REMOVED, 'Absent in repeated full checks')]

    source = models.ForeignKey(MonitoredSource, on_delete=models.PROTECT, related_name='records')
    record_key = models.CharField(max_length=160)
    payload_sha256 = models.CharField(max_length=64)
    fields = models.JSONField()
    presence = models.CharField(max_length=7, choices=PRESENCE, default=PRESENT)
    missing_checks = models.PositiveSmallIntegerField(default=0)
    # As of the last applied check; pages recompute it for the rows they show.
    catalog_match = models.CharField(max_length=12, default='none')
    first_check = models.ForeignKey(SourceCheck, on_delete=models.PROTECT, related_name='+')
    last_check = models.ForeignKey(SourceCheck, on_delete=models.PROTECT, related_name='+')
    changed_check = models.ForeignKey(SourceCheck, on_delete=models.PROTECT, related_name='+')

    class Meta:
        default_permissions = ()
        ordering = ['record_key']
        constraints = [
            models.UniqueConstraint(fields=['source', 'record_key'], name='external_record_unique_key'),
            models.CheckConstraint(condition=Q(presence__in=['present', 'missing', 'removed']),
                                   name='external_record_known_presence'),
            models.CheckConstraint(condition=Q(catalog_match__in=[
                'identifier', 'conflict', 'ambiguous', 'attributes', 'possible', 'none']),
                name='external_record_known_match'),
        ]


class SourceFinding(AppendOnlyRecord):
    """An administrator notification with evidence; it changes nothing by itself."""
    KINDS = [
        ('baseline', 'First comparison baseline'), ('new_entry', 'Possible new entry'),
        ('registration_changed', 'Registration identifier changed'), ('brand_changed', 'Name or brand changed'),
        ('manufacturer_changed', 'Manufacturer or licence holder changed'),
        ('details_changed', 'Form, strength or package changed'), ('status_changed', 'Source status changed'),
        ('removed', 'Entry no longer listed'), ('reappeared', 'Entry listed again'),
        ('catalog_conflict', 'Differs from the internal catalog'), ('duplicate_key', 'Conflicting duplicate entries'),
        ('schema_changed', 'Source structure changed'), ('check_failed', 'Check failed or was incomplete'),
        ('check_held', 'Check held for a human decision'), ('access_blocked', 'Access is not permitted'),
    ]
    LEVELS = [('high', 'High'), ('medium', 'Medium'), ('low', 'Low')]
    source = models.ForeignKey(MonitoredSource, on_delete=models.PROTECT, related_name='findings')
    source_check = models.ForeignKey(SourceCheck, on_delete=models.PROTECT, related_name='findings')
    kind = models.CharField(max_length=20, choices=KINDS)
    severity = models.CharField(max_length=6, choices=LEVELS)
    # A documented rule-based label, never a probability or a verification.
    confidence = models.CharField(max_length=6, choices=LEVELS)
    record_key = models.CharField(max_length=160, blank=True)
    evidence = models.JSONField()
    evidence_sha256 = models.CharField(max_length=64)
    suggested_action = models.CharField(max_length=30)
    dedupe_sha256 = models.CharField(max_length=64, unique=True)
    detected_at = models.DateTimeField()

    class Meta:
        default_permissions = ()
        ordering = ['-pk']
        constraints = [
            models.CheckConstraint(condition=Q(severity__in=['high', 'medium', 'low'])
                                   & Q(confidence__in=['high', 'medium', 'low']), name='source_finding_known_levels'),
        ]


class SourceFindingReview(AppendOnlyRecord):
    """A person's triage of one finding; it never edits the catalog."""
    ACKNOWLEDGE = 'acknowledge'
    CONFIRM = 'confirm'
    FALSE_POSITIVE = 'false_positive'
    RESOLVE = 'resolve'
    DECISIONS = [(ACKNOWLEDGE, 'Seen, still open'), (CONFIRM, 'Relevant, manual follow-up needed'),
                 (FALSE_POSITIVE, 'False positive'), (RESOLVE, 'Handled manually')]
    finding = models.ForeignKey(SourceFinding, on_delete=models.PROTECT, related_name='reviews')
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    decision = models.CharField(max_length=14, choices=DECISIONS)
    reason = models.TextField(max_length=1000)
    evidence_sha256 = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        default_permissions = ()
        ordering = ['-pk']
        constraints = [models.CheckConstraint(condition=Q(decision__in=[
            'acknowledge', 'confirm', 'false_positive', 'resolve']), name='source_finding_review_decision')]


class SourceRegistryChange(AppendOnlyRecord):
    """Who changed a source's registration or decided a held check, and why."""
    ACTIONS = [('registered', 'Registered'), ('configured', 'Configured'),
               ('hold_released', 'Held check released'), ('hold_discarded', 'Held check discarded')]
    source = models.ForeignKey(MonitoredSource, on_delete=models.PROTECT, related_name='changes')
    source_check = models.ForeignKey(SourceCheck, null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    action = models.CharField(max_length=14, choices=ACTIONS)
    before = models.JSONField(default=dict)
    after = models.JSONField(default=dict)
    reason = models.TextField(max_length=1000)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        default_permissions = ()
        ordering = ['-pk']
        constraints = [models.CheckConstraint(condition=Q(action__in=[
            'registered', 'configured', 'hold_released', 'hold_discarded']), name='source_registry_change_action')]

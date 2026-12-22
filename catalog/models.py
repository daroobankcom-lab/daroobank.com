from copy import copy

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import models, router, transaction
from .normalization import normalize_search

PRESENTATION_SEARCH_FIELDS = ('name_fa', 'name_en', 'manufacturer', 'strength', 'dosage_form', 'package_description', 'irc')


class ProductPresentation(models.Model):
    """A limited, source-backed package record, not a drug monograph or price."""
    name_fa = models.CharField(max_length=200)
    name_en = models.CharField(max_length=200, blank=True)
    manufacturer = models.CharField(max_length=200)
    strength = models.CharField(max_length=100)
    dosage_form = models.CharField(max_length=100)
    package_description = models.CharField(max_length=200)
    irc = models.CharField(max_length=80, blank=True)
    irc_normalized = models.CharField(max_length=80, blank=True, default='', db_index=True, editable=False)
    source_name = models.CharField(max_length=200)
    source_url = models.URLField(validators=[URLValidator(schemes=['https'])])
    verified_at = models.DateTimeField(null=True, blank=True)
    published = models.BooleanField(default=False)
    search_text = models.TextField(editable=False, default='')

    class Meta:
        constraints = [models.CheckConstraint(
            condition=models.Q(published=False) | models.Q(verified_at__isnull=False),
            name='catalog_published_requires_verified',
        )]

    def clean(self):
        super().clean()
        if self.published and not self.verified_at:
            raise ValidationError({'verified_at': 'Published products need a verification date.'})

    def save(self, *args, force_insert=False, force_update=False, using=None, update_fields=None):
        # Mirror Django 5.2's deprecated positional save parameters before
        # deciding whether a partial update needs projection maintenance.
        if args:
            force_insert, force_update, using, update_fields = self._parse_save_params(
                *args, method_name='save', force_insert=force_insert, force_update=force_update,
                using=using, update_fields=update_fields)
        # Django normally infers a partial update when saving a deferred object
        # back to its original database. Capture that intent before projection
        # generation/full_clean touch deferred attributes and make them appear
        # loaded to Model.save(). Otherwise a concurrent unrelated field change
        # can be overwritten by a stale value loaded before the UPDATE waits.
        if update_fields is None and not force_insert:
            deferred = {field.attname for field in self._meta.concrete_fields
                        if field.attname not in self.__dict__ and field.generated is False}
            if deferred:
                write_db = using or router.db_for_write(type(self), instance=self)
                if write_db == self._state.db:
                    field_names = {field.attname for field in self._meta.concrete_fields
                                   if field not in self._meta.pk_fields and not hasattr(field, 'through')}
                    loaded = field_names.difference(deferred)
                    if loaded:
                        update_fields = loaded
                        using = write_db
        kwargs = dict(force_insert=force_insert, force_update=force_update, using=using, update_fields=update_fields)
        if update_fields is not None:
            update_fields = set(update_fields)
            kwargs['update_fields'] = update_fields
            if not update_fields:
                return super().save(**kwargs)
            kwargs['update_fields'] = update_fields | {'search_text', 'irc_normalized'}
        fields = PRESENTATION_SEARCH_FIELDS
        if update_fields is not None:
            if self.pk:
                using = kwargs.get('using') or router.db_for_write(type(self), instance=self)
                # The read and write must share a row lock: another partial save
                # must not change a source field between projection and UPDATE.
                with transaction.atomic(using=using):
                    # The old search projection is discarded and rebuilt below;
                    # never transfer it merely to overwrite it under the lock.
                    stored = type(self).objects.using(using).select_for_update().defer('search_text').get(pk=self.pk)
                    # Validate the actual prospective row, not the potentially
                    # stale or locally modified fields excluded from this UPDATE.
                    prospective = copy(self)
                    prospective._state = copy(stored._state)
                    for field in self._meta.concrete_fields:
                        if (field.primary_key or field.name == 'search_text'
                                or field.name in update_fields or field.attname in update_fields):
                            continue
                        setattr(prospective, field.attname, getattr(stored, field.attname))
                    values = {field: getattr(prospective, field) for field in fields}
                    prospective.irc_normalized = normalize_search(values['irc'])
                    prospective.search_text = normalize_search(' '.join(values[field] for field in fields))
                    prospective.full_clean()
                    # full_clean can coerce values; keep the written fields and
                    # derived projections on the original signal-bearing object.
                    for field in self._meta.concrete_fields:
                        if field.name in kwargs['update_fields'] or field.attname in kwargs['update_fields']:
                            setattr(self, field.attname, getattr(prospective, field.attname))
                    kwargs['using'] = using
                    return super().save(**kwargs)
        values = {field: getattr(self, field) for field in fields}
        return self._save_with_projection(values, **kwargs)

    def _save_with_projection(self, values, **kwargs):
        self.irc_normalized = normalize_search(values['irc'])
        self.search_text = normalize_search(' '.join(values[field] for field in PRESENTATION_SEARCH_FIELDS))
        self.full_clean()
        return super().save(**kwargs)


class ProductCandidate(models.Model):
    """Private source assertions; never a public product or clinical approval."""
    source_name = models.CharField(max_length=200)
    source_url = models.URLField(max_length=200)
    source_record_id = models.CharField(max_length=160)
    source_fields = models.JSONField()
    irc_normalized = models.CharField(max_length=80, blank=True, default='', db_index=True, editable=False)
    payload_sha256 = models.CharField(max_length=64)
    staged_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='staged_product_candidates')
    source_rights_attested = models.BooleanField(default=False)
    collected_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        permissions = [('review_productcandidate', 'Can record preliminary product candidate reviews')]
        constraints = [models.UniqueConstraint(
            fields=['source_url', 'source_record_id', 'payload_sha256'], name='unique_product_source_revision',
        )]


class ProductCandidateReview(models.Model):
    FURTHER_REVIEW = 'further_review'
    REJECT = 'reject'
    DEFER = 'defer'
    DECISIONS = [(FURTHER_REVIEW, 'Suitable for further review'), (REJECT, 'Reject'), (DEFER, 'Defer')]
    candidate = models.ForeignKey(ProductCandidate, on_delete=models.PROTECT, related_name='reviews')
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='product_candidate_reviews')
    decision = models.CharField(max_length=20, choices=DECISIONS)
    reason = models.TextField(max_length=1000)
    candidate_payload_sha256 = models.CharField(max_length=64)
    review_snapshot = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-pk']
        constraints = [models.CheckConstraint(
            condition=models.Q(decision__in=['further_review', 'reject', 'defer']),
            name='product_review_valid_decision',
        )]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError('Review records cannot be edited; add a new review instead.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Review records cannot be deleted through this model.')


class PrivateIdentityRecord(models.Model):
    """Synthetic, unverified assertion; ordinary writes cannot rewrite it."""
    source_name = models.CharField(max_length=200)
    source_url = models.URLField(max_length=200)
    payload_sha256 = models.CharField(max_length=64)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError('Identity assertions cannot be edited; record a new assertion.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Identity assertions cannot be deleted through this model.')


class IngredientDraft(PrivateIdentityRecord):
    name_fa = models.CharField(max_length=200)
    name_en = models.CharField(max_length=200, blank=True)

    class Meta:
        default_permissions = ()
        permissions = [('view_identityworkspace', 'Can view private catalog identity drafts'),
                       ('add_identityworkspace', 'Can add private catalog identity drafts'),
                       ('review_identityworkspace', 'Can record preliminary catalog identity reviews')]
        ordering = ['-pk']


class FormulationDraft(PrivateIdentityRecord):
    name = models.CharField(max_length=200)
    dosage_form = models.CharField(max_length=100)
    route = models.CharField(max_length=100)

    class Meta:
        default_permissions = ()
        ordering = ['-pk']


class FormulationComponent(models.Model):
    formulation = models.ForeignKey(FormulationDraft, on_delete=models.PROTECT, related_name='components')
    ingredient = models.ForeignKey(IngredientDraft, on_delete=models.PROTECT, related_name='formulation_components')
    ingredient_sha256 = models.CharField(max_length=64)
    ordinal = models.PositiveSmallIntegerField()
    numerator = models.DecimalField(max_digits=12, decimal_places=4)
    numerator_unit = models.CharField(max_length=50)
    denominator = models.DecimalField(max_digits=12, decimal_places=4)
    denominator_unit = models.CharField(max_length=50)

    class Meta:
        default_permissions = ()
        ordering = ['ordinal']
        constraints = [
            models.UniqueConstraint(fields=['formulation', 'ordinal'], name='identity_component_ordinal_unique'),
            models.UniqueConstraint(fields=['formulation', 'ingredient'], name='identity_component_ingredient_unique'),
            models.CheckConstraint(condition=models.Q(ordinal__gte=1, ordinal__lte=5), name='identity_component_ordinal_range'),
            models.CheckConstraint(condition=models.Q(numerator__gt=0, denominator__gt=0), name='identity_component_positive'),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError('Components cannot be edited; record a new formulation.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Components cannot be deleted through this model.')


class IdentityProductDraft(PrivateIdentityRecord):
    formulation = models.ForeignKey(FormulationDraft, on_delete=models.PROTECT, related_name='product_drafts')
    formulation_sha256 = models.CharField(max_length=64)
    name = models.CharField(max_length=200)
    brand = models.CharField(max_length=200, blank=True)
    manufacturer = models.CharField(max_length=200)

    class Meta:
        default_permissions = ()
        ordering = ['-pk']


class IdentityPackageDraft(PrivateIdentityRecord):
    product = models.ForeignKey(IdentityProductDraft, on_delete=models.PROTECT, related_name='package_drafts')
    product_sha256 = models.CharField(max_length=64)
    description = models.CharField(max_length=200)
    quantity = models.DecimalField(max_digits=12, decimal_places=4)
    quantity_unit = models.CharField(max_length=50)
    # The raw IRC stays a string exactly as asserted, leading zeros included;
    # this indexed copy is only the lookup projection, mirroring
    # ProductPresentation.irc_normalized and ProductCandidate.irc_normalized.
    # It is never part of the package graph snapshot or its digest.
    irc = models.CharField(max_length=80, blank=True)
    irc_normalized = models.CharField(max_length=80, blank=True, default='', db_index=True, editable=False)

    class Meta:
        default_permissions = ()
        ordering = ['-pk']
        constraints = [models.CheckConstraint(condition=models.Q(quantity__gt=0), name='identity_package_quantity_positive')]

    def save(self, *args, **kwargs):
        if not self.pk:
            # Overlong normalization is never truncated into a false identifier
            # match. Bulk and raw SQL writes bypass this, as they bypass the
            # presentation search projection; the raw IRC remains the record.
            normalized = normalize_search(self.irc)
            self.irc_normalized = normalized if len(normalized) <= 80 else ''
        return super().save(*args, **kwargs)


class IdentityPackageReview(models.Model):
    DECISIONS = [('further_review', 'Refer for further review'), ('reject', 'Reject'), ('defer', 'Defer')]
    package = models.ForeignKey(IdentityPackageDraft, on_delete=models.PROTECT, related_name='reviews')
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    decision = models.CharField(max_length=20, choices=DECISIONS)
    reason = models.TextField(max_length=1000)
    graph_sha256 = models.CharField(max_length=64)
    graph_snapshot = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        default_permissions = ()
        ordering = ['-pk']
        constraints = [models.CheckConstraint(condition=models.Q(decision__in=['further_review', 'reject', 'defer']),
                                             name='identity_review_valid_decision')]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError('Identity reviews cannot be edited.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Identity reviews cannot be deleted through this model.')


class IdentityPackageRevision(models.Model):
    """An asserted correction link, not a verified identity or approval."""
    parent = models.ForeignKey(IdentityPackageDraft, on_delete=models.PROTECT, related_name='revision_children')
    child = models.OneToOneField(IdentityPackageDraft, on_delete=models.PROTECT, related_name='revision_parent')
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    change_reason = models.TextField(max_length=1000)
    parent_graph_sha256 = models.CharField(max_length=64)
    child_graph_sha256 = models.CharField(max_length=64)
    payload_sha256 = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        default_permissions = ()
        ordering = ['-pk']
        constraints = [models.CheckConstraint(condition=models.Q(parent_id__lt=models.F('child_id')),
                                               name='identity_revision_parent_before_child')]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError('Identity revision links cannot be edited.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Identity revision links cannot be deleted through this model.')


class PrivateIdentityRevision(models.Model):
    """Immediate asserted correction link; ordinary instance mutation is guarded."""
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    change_reason = models.TextField(max_length=1000)
    parent_graph_sha256 = models.CharField(max_length=64)
    child_graph_sha256 = models.CharField(max_length=64)
    payload_sha256 = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError('Identity revision links cannot be edited.')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Identity revision links cannot be deleted through this model.')


class IngredientRevision(PrivateIdentityRevision):
    parent = models.ForeignKey(IngredientDraft, on_delete=models.PROTECT, related_name='revision_children')
    child = models.OneToOneField(IngredientDraft, on_delete=models.PROTECT, related_name='revision_parent')

    class Meta:
        default_permissions = ()
        ordering = ['-pk']
        constraints = [models.CheckConstraint(condition=models.Q(parent_id__lt=models.F('child_id')),
                                               name='ingredient_revision_parent_before_child')]


class FormulationRevision(PrivateIdentityRevision):
    parent = models.ForeignKey(FormulationDraft, on_delete=models.PROTECT, related_name='revision_children')
    child = models.OneToOneField(FormulationDraft, on_delete=models.PROTECT, related_name='revision_parent')

    class Meta:
        default_permissions = ()
        ordering = ['-pk']
        constraints = [models.CheckConstraint(condition=models.Q(parent_id__lt=models.F('child_id')),
                                               name='form_revision_parent_before_child')]


class ProductRevision(PrivateIdentityRevision):
    parent = models.ForeignKey(IdentityProductDraft, on_delete=models.PROTECT, related_name='revision_children')
    child = models.OneToOneField(IdentityProductDraft, on_delete=models.PROTECT, related_name='revision_parent')

    class Meta:
        default_permissions = ()
        ordering = ['-pk']
        constraints = [models.CheckConstraint(condition=models.Q(parent_id__lt=models.F('child_id')),
                                               name='product_revision_parent_before_child')]

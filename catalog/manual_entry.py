"""Owner-operated manual medicine entry (AI-02).

The owner personally creates and edits catalog records here. Nothing in this
module imports from external sources, creates records automatically, or
publishes clinical content: new records start unpublished, publication still
requires an explicit verification timestamp, duplicates require explicit
acknowledgement, and every write records an immutable revision entry with
the editor, a reason and a field-level diff.
"""
import unicodedata
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction

from daroobank.actor_recheck import recheck_actor
from daroobank.validation import valid_private_source_url
from daroobank.write_conflict_boundary import write_conflict_boundary

from .duplicates import blocking_duplicates, find_duplicates
from .irc_guard import (acknowledging_duplicates, clearing_acknowledgement,
                        is_duplicate_violation, is_projection_length_violation,
                        is_synonym_length_violation)
from .intake import require_staff
from .models import PRESENTATION_EDITABLE_FIELDS, PresentationRevision, PresentationSynonym, ProductPresentation
from .normalization import normalize_search
from .write_locks import lock_keys, service_lock_keys

VIEW = 'catalog.view_productpresentation'
ADD = 'catalog.add_productpresentation'
CHANGE = 'catalog.change_productpresentation'
MAX_SYNONYMS = 20
MAX_REASON = 1000
LIMITS = {'name_fa': 200, 'name_en': 200, 'generic_name_fa': 200, 'generic_name_en': 200,
          'brand_name': 200, 'active_ingredients': 1000, 'manufacturer': 200, 'registration_holder': 200,
          'strength': 100, 'dosage_form': 100, 'route': 100, 'package_description': 200,
          'package_unit': 50, 'irc': 80, 'source_name': 200}
REQUIRED = {'name_fa', 'manufacturer', 'strength', 'dosage_form', 'package_description', 'source_name'}


class ManualEntryError(ValueError):
    pass


class DuplicateAcknowledgementRequired(ManualEntryError):
    """Exact duplicates exist; the owner must explicitly acknowledge them."""

    def __init__(self, duplicates):
        super().__init__('رکورد مشابه دقیق یافت شد؛ برای ادامه، آگاهی از موارد تکراری را صریحاً تأیید کنید.')
        self.duplicates = duplicates


def _valid_text(field, value):
    if (not isinstance(value, str) or value != value.strip() or len(value) > LIMITS[field]
            or any(unicodedata.category(c) in ('Cc', 'Cs') for c in value)
            or (field in REQUIRED and not normalize_search(value))):
        raise ManualEntryError(f'مقدار فیلد {field} معتبر نیست.')
    return value


def validate_entry_data(data):
    """Validate a complete editable-field mapping; returns the cleaned mapping."""
    if not isinstance(data, dict) or set(data) != set(PRESENTATION_EDITABLE_FIELDS):
        raise ManualEntryError('ساختار داده معتبر نیست.')
    cleaned = {}
    for field in PRESENTATION_EDITABLE_FIELDS:
        value = data[field]
        if field == 'package_quantity':
            if value is not None:
                try:
                    if not isinstance(value, Decimal) or not value.is_finite() or value <= 0 or value != value.quantize(Decimal('0.0001')):
                        raise ManualEntryError('مقدار بسته باید مثبت و حداکثر چهار رقم اعشار داشته باشد.')
                except InvalidOperation as exc:
                    raise ManualEntryError('مقدار بسته معتبر نیست.') from exc
            cleaned[field] = value
        elif field == 'published':
            if type(value) is not bool:
                raise ManualEntryError('وضعیت انتشار باید بولی باشد.')
            cleaned[field] = value
        elif field == 'verified_at':
            cleaned[field] = value
        elif field == 'source_url':
            if not isinstance(value, str) or not valid_private_source_url(value):
                raise ManualEntryError('نشانی منبع باید HTTPS معتبر و بدون اطلاعات محرمانه باشد.')
            cleaned[field] = value
        else:
            cleaned[field] = _valid_text(field, value)
    if cleaned['published'] and cleaned['verified_at'] is None:
        raise ManualEntryError('انتشار بدون تاریخ راستی‌آزمایی ممکن نیست.')
    return cleaned


def validate_synonyms(synonyms):
    if synonyms is None:
        return None
    if not isinstance(synonyms, (list, tuple)) or len(synonyms) > MAX_SYNONYMS:
        raise ManualEntryError('فهرست مترادف‌ها معتبر نیست.')
    cleaned, seen = [], set()
    for term in synonyms:
        if not isinstance(term, str):
            raise ManualEntryError('مترادف معتبر نیست.')
        term = term.strip()
        if not term or len(term) > 200 or any(unicodedata.category(c) in ('Cc', 'Cs') for c in term):
            raise ManualEntryError('مترادف معتبر نیست.')
        key = normalize_search(term)
        if len(key) > 200:
            # Normalized length, not raw length, is what the
            # term_normalized column must hold (NFKC expansion).
            raise ManualEntryError('مترادف معتبر نیست.')
        if key and key not in seen:
            seen.add(key)
            cleaned.append(term)
    return cleaned


def _valid_reason(reason):
    if not isinstance(reason, str) or not reason.strip() or len(reason) > MAX_REASON or reason != reason.strip():
        raise ManualEntryError('دلیل ویرایش باید بین ۱ تا ۱۰۰۰ نویسه باشد.')
    return reason


def _save_presentation(presentation, **kwargs):
    """Save, translating the model's overlong-IRC rejection to ManualEntryError.

    The model refuses a presentation whose normalized IRC exceeds its
    80-character lookup column (ValidationError on the derived field). At
    this owner-entry boundary that is a field error the editor can act on,
    like every other ManualEntryError, not an unhandled exception.
    """
    try:
        presentation.save(**kwargs)
    except ValidationError as exc:
        if 'irc_normalized' in exc.message_dict:
            raise ManualEntryError(
                'کد IRC پس از نرمال‌سازی بیش از ۸۰ نویسه می‌شود؛ کد کوتاه‌تری وارد کنید.') from exc
        raise


def _save_guarded(presentation, *, actor, reason, duplicates, acknowledge, **kwargs):
    """Save inside a savepoint, translating the database guard's refusal.

    The trigger refuses an unacknowledged duplicate no matter who writes, so the
    service must (a) tell the database when this write *is* acknowledged and
    (b) translate a refusal into the product's error rather than letting an
    ``IntegrityError`` escape. The savepoint is required: once a statement fails
    inside a transaction, PostgreSQL refuses every later statement until the
    transaction is rolled back to a savepoint.
    """
    irc_normalized = normalize_search(presentation.irc or '')
    duplicate_pks = [item['presentation'].pk for item in duplicates]
    guard = (acknowledging_duplicates(actor=actor, reason=reason, irc_normalized=irc_normalized,
                                      duplicate_pks=duplicate_pks)
             if acknowledge and duplicates else clearing_acknowledgement())
    with guard:
        try:
            with transaction.atomic():
                _save_presentation(presentation, **kwargs)
                return
        except IntegrityError as exc:
            if is_projection_length_violation(exc):
                raise ManualEntryError(
                    'کد IRC پس از نرمال‌سازی بیش از ۸۰ نویسه می‌شود؛ کد کوتاه‌تری وارد کنید.') from exc
            if not is_duplicate_violation(exc):
                raise
    # The guard fired: either the pre-check was raced, or an acknowledged write
    # lost a race to another writer that claimed the identity first. Re-read the
    # duplicates once and retry if the caller acknowledged them.
    fresh = blocking_duplicates({field: getattr(presentation, field)
                                 for field in ('irc', 'name_fa', 'manufacturer', 'strength',
                                               'dosage_form', 'package_description')},
                                exclude_pk=presentation.pk if presentation.pk else None)
    if acknowledge and fresh:
        with acknowledging_duplicates(actor=actor, reason=reason, irc_normalized=irc_normalized,
                                      duplicate_pks=[item['presentation'].pk for item in fresh]):
            try:
                with transaction.atomic():
                    _save_presentation(presentation, **kwargs)
                    return
            except IntegrityError as exc:
                if is_projection_length_violation(exc):
                    raise ManualEntryError(
                        'کد IRC پس از نرمال‌سازی بیش از ۸۰ نویسه می‌شود؛ کد کوتاه‌تری وارد کنید.') from exc
                if not is_duplicate_violation(exc):
                    raise
    if fresh:
        raise DuplicateAcknowledgementRequired(fresh)
    raise ManualEntryError('ثبت رکورد به دلیل تغییر هم‌زمان داده‌ها انجام نشد؛ دوباره تلاش کنید.')


def _lock_identity(cleaned, current=None):
    """Serialize this identity's pre-check + write against peer writers.

    Locks the IRC key (unless blank) and the sellable-package tuple key — the
    two blocking-duplicate identities — plus, for updates, the row's current
    keys. Taken before any row lock (one global lock order). A lock timeout
    or deadlock on acquisition surfaces as ManualEntryError, not a bare
    OperationalError/500. Acknowledged duplicates are unaffected: they
    re-check under the lock after the holder commits, then record and write.
    """
    keys = service_lock_keys(cleaned)
    if current is not None:
        keys += service_lock_keys(current)
    with write_conflict_boundary(ManualEntryError):
        lock_keys(*keys)


def _display(value):
    return None if value is None else str(value)


def _replace_synonyms(presentation, synonyms):
    presentation.synonyms.all().delete()
    # The model bound runs in ``save()``; this path uses ``bulk_create``, so the
    # service checks the same rule before any SQL is sent and keeps the refusal a
    # field error even when the value cannot fit the column.
    for term in synonyms:
        if len(normalize_search(term)) > 200:
            raise ManualEntryError('مترادف پس از نرمال‌سازی بیش از ۲۰۰ نویسه می‌شود.')
    try:
        # bulk_create skips PresentationSynonym.save(), so the model's 200-character
        # bound is not in this path: the database trigger and the service's own
        # validation are. Keep the refusal a field error for the editor.
        PresentationSynonym.objects.bulk_create(
            [PresentationSynonym(presentation=presentation, term=term, term_normalized=normalize_search(term))
             for term in synonyms])
    except IntegrityError as exc:
        if is_synonym_length_violation(exc):
            raise ManualEntryError('مترادف پس از نرمال‌سازی بیش از ۲۰۰ نویسه می‌شود.') from exc
        raise
    presentation.synonyms_text = ' '.join(synonyms)


def _record(editor, presentation, action, changes, reason):
    PresentationRevision.objects.create(presentation=presentation, editor=editor, action=action,
                                        changes=changes, reason=reason)


@transaction.atomic
def create_presentation(*, actor, data, synonyms=(), reason, acknowledge_duplicates=False,
                        session_auth_hash=None):
    """Create one unpublished-by-default record from owner-entered data."""
    require_staff(actor, VIEW, ADD)
    # Re-verify the writer against the database before creating the row; this
    # is a point-in-time check, not durable revocation. ADR 0198 pattern.
    recheck_actor(actor, (VIEW, ADD), session_auth_hash=session_auth_hash)
    cleaned = validate_entry_data(data)
    # Creating an unpublished draft needs add permission; asserting verification
    # or making it public is an edit-level decision and also requires change.
    if cleaned['verified_at'] is not None or cleaned['published']:
        require_staff(actor, VIEW, ADD, CHANGE)
        recheck_actor(actor, (VIEW, ADD, CHANGE), session_auth_hash=session_auth_hash)
    synonyms = validate_synonyms(synonyms)
    reason = _valid_reason(reason)
    _lock_identity(cleaned)
    duplicates = blocking_duplicates(cleaned)
    if duplicates and not acknowledge_duplicates:
        raise DuplicateAcknowledgementRequired(duplicates)
    presentation = ProductPresentation(**cleaned)
    _save_guarded(presentation, actor=actor, reason=reason, duplicates=duplicates,
                  acknowledge=acknowledge_duplicates)
    with clearing_acknowledgement():
        _replace_synonyms(presentation, synonyms)
        if synonyms:
            _save_presentation(presentation, update_fields=['search_text', 'irc_normalized', 'synonyms_text'])
    changes = {field: {'old': None, 'new': _display(cleaned[field])} for field in PRESENTATION_EDITABLE_FIELDS}
    if synonyms:
        changes['synonyms'] = {'old': [], 'new': synonyms}
    if duplicates:
        changes['duplicates_acknowledged'] = {'old': None, 'new': [item['presentation'].pk for item in duplicates]}
    _record(actor, presentation, PresentationRevision.CREATE, changes, reason)
    return presentation


@transaction.atomic
def update_presentation(*, actor, presentation, data, synonyms=None, reason, acknowledge_duplicates=False,
                        session_auth_hash=None):
    """Apply an owner edit, recording only fields that actually changed."""
    require_staff(actor, VIEW, CHANGE)
    recheck_actor(actor, (VIEW, CHANGE), session_auth_hash=session_auth_hash)
    cleaned = validate_entry_data(data)
    synonyms = validate_synonyms(synonyms)
    reason = _valid_reason(reason)
    # Identity keys (old and new) before the row lock: one global lock order
    # for every writer. The bounded pre-read transfers only identity columns.
    current = (ProductPresentation.objects.values('irc', 'name_fa', 'manufacturer',
                                                   'strength', 'dosage_form', 'package_description')
               .filter(pk=presentation.pk).first() or {})
    _lock_identity(cleaned, current=current)
    locked = ProductPresentation.objects.select_for_update().get(pk=presentation.pk)
    duplicates = blocking_duplicates(cleaned, exclude_pk=locked.pk)
    if duplicates and not acknowledge_duplicates:
        raise DuplicateAcknowledgementRequired(duplicates)
    changes = {}
    for field in PRESENTATION_EDITABLE_FIELDS:
        old, new = getattr(locked, field), cleaned[field]
        if old != new:
            changes[field] = {'old': _display(old), 'new': _display(new)}
            setattr(locked, field, new)
    old_synonyms = None
    if synonyms is not None:
        old_synonyms = list(locked.synonyms.values_list('term', flat=True))
        if old_synonyms != synonyms:
            changes['synonyms'] = {'old': old_synonyms, 'new': synonyms}
    if duplicates:
        changes['duplicates_acknowledged'] = {'old': None, 'new': [item['presentation'].pk for item in duplicates]}
    if not changes:
        raise ManualEntryError('هیچ تغییری برای ثبت وجود ندارد.')
    _save_guarded(locked, actor=actor, reason=reason, duplicates=duplicates,
                  acknowledge=acknowledge_duplicates)
    with clearing_acknowledgement():
        if synonyms is not None and old_synonyms != synonyms:
            _replace_synonyms(locked, synonyms)
            _save_presentation(locked, update_fields=['search_text', 'irc_normalized', 'synonyms_text'])
    _record(actor, locked, PresentationRevision.UPDATE, changes, reason)
    return locked


@transaction.atomic
def swap_irc(*, actor, first, second, reason, session_auth_hash=None):
    """Exchange the IRC of two presentations as one acknowledged, audited edit (N-4).

    Swapping two codes is the one legitimate write where the target IRC is *already
    held*: without an acknowledgement the registry would refuse it, and refusing it
    is correct for every other caller. The swap therefore acknowledges itself with a
    reason that names both records, so the evidence row explains why two rows
    momentarily claimed the same identity.

    Two details make the operation honest rather than merely permitted:

    * both rows are locked in primary-key order before anything is written, so two
      concurrent swaps cannot interleave into a half-swapped pair;
    * the acknowledgement is *not* left behind. It is a property of this one write,
      and a permanent token on either claim would exempt that row from the partial
      unique index for ever. The claims are reset to "unacknowledged" at the end,
      which restores the invariant for every later writer — the test suite checks
      that a later unacknowledged duplicate is refused again.

    Both edits record a revision row, so the audit trail names the actor, the reason
    and the exchanged values; the acknowledgement evidence names the transaction.
    """
    require_staff(actor, VIEW, CHANGE)
    recheck_actor(actor, (VIEW, CHANGE), session_auth_hash=session_auth_hash)
    reason = _valid_reason(reason)
    pks = sorted({item.pk for item in (first, second)})
    if len(pks) != 2:
        raise ManualEntryError('جابه‌جایی به دو رکورد متفاوت نیاز دارد.')
    locked = list(ProductPresentation.objects.select_for_update().filter(pk__in=pks).order_by('pk'))
    if len(locked) != 2:
        raise ManualEntryError('رکورد مورد نظر در دسترس نیست.')
    left, right = locked
    left_irc, right_irc = left.irc, right.irc
    if left_irc == right_irc:
        raise ManualEntryError('کدهای IRC این دو رکورد یکسان است.')
    swap_reason = f'{reason} (swap {left.pk}<->{right.pk})'
    with acknowledging_duplicates(actor=actor, reason=swap_reason,
                                  irc_normalized=normalize_search(right_irc),
                                  duplicate_pks=[left.pk, right.pk]):
        for row, new_irc in ((left, right_irc), (right, left_irc)):
            changes = {'irc': {'old': _display(row.irc), 'new': _display(new_irc)}}
            row.irc = new_irc
            # The model recomputes search_text and the IRC projection; the database
            # then re-derives irc_normalized and moves the registry claim itself.
            _save_presentation(row)
            _record(actor, row, PresentationRevision.UPDATE, changes, reason)
    # The acknowledgement covered this transaction only. Clear the token so the
    # partial unique index protects both IRCs again from the next writer.
    with clearing_acknowledgement(), connection.cursor() as cursor:
        cursor.execute('UPDATE catalog_ircholder SET ack_token = NULL WHERE presentation_id = ANY(%s)',
                       [pks])
    return {'first': left.pk, 'second': right.pk, 'irc': {left.pk: right_irc, right.pk: left_irc}}


# One transaction per import: an unexpected failure mid-batch must not leave a
# partially written import behind (validation skips are reported, not raised).
@transaction.atomic
def import_rows(*, actor, rows, source_name, source_url, reason, session_auth_hash=None):
    """Create unpublished records from owner-supplied CSV rows (manual aid).

    Rows with an exact IRC/identity duplicate are skipped and reported, never
    overwritten. Nothing is published and ``verified_at`` stays empty. The whole
    batch runs in one transaction, so an unexpected failure writes no partial
    import.
    """
    require_staff(actor, VIEW, ADD)
    recheck_actor(actor, (VIEW, ADD), session_auth_hash=session_auth_hash)
    reason = _valid_reason(reason)
    # Lock every identity of the batch up front, in sorted order, before the
    # first check, so two overlapping batches cannot deadlock on each other
    # and no peer create/edit can land a duplicate mid-batch. The per-row
    # loop (and its skip reporting order) is unchanged; create_presentation
    # re-takes the same keys in this transaction, which is a no-op.
    rows = list(rows)
    batch_keys = []
    for row in rows:
        if isinstance(row, dict):
            batch_keys += service_lock_keys(row)
    with write_conflict_boundary(ManualEntryError):
        lock_keys(*batch_keys)
    created, skipped = [], []
    for index, row in enumerate(rows, 1):
        data = {field: '' for field in PRESENTATION_EDITABLE_FIELDS}
        data.update({field: row[field] for field in
                     ('name_fa', 'name_en', 'manufacturer', 'strength', 'dosage_form', 'package_description', 'irc')})
        data.update({'source_name': source_name, 'source_url': source_url, 'verified_at': None,
                     'published': False, 'package_quantity': None})
        try:
            cleaned = validate_entry_data(data)
        except ManualEntryError as exc:
            skipped.append({'row': index, 'reason': str(exc)})
            continue
        duplicates = blocking_duplicates(cleaned)
        if duplicates:
            skipped.append({'row': index, 'reason': 'duplicate',
                            'duplicate_of': duplicates[0]['presentation'].pk, 'kind': duplicates[0]['kind']})
            continue
        try:
            presentation = create_presentation(actor=actor, data=cleaned, reason=reason,
                                               session_auth_hash=session_auth_hash)
        except DuplicateAcknowledgementRequired as exc:
            # An exact duplicate committed between this row's pre-check and its
            # write; report it like any other duplicate instead of failing the
            # whole batch. Nothing of this row was written.
            first = exc.duplicates[0]
            skipped.append({'row': index, 'reason': 'duplicate',
                            'duplicate_of': first['presentation'].pk, 'kind': first['kind']})
            continue
        except ManualEntryError as exc:
            # A row the model rejects at save time (e.g. an IRC whose
            # normalization exceeds the lookup column) is a reported skip,
            # like a validation failure, never a batch-killing exception.
            skipped.append({'row': index, 'reason': str(exc)})
            continue
        created.append(presentation.pk)
    return {'created': created, 'skipped': skipped}


__all__ = ['ManualEntryError', 'DuplicateAcknowledgementRequired', 'create_presentation',
           'update_presentation', 'import_rows', 'find_duplicates', 'require_staff',
           'validate_entry_data', 'validate_synonyms', 'VIEW', 'ADD', 'CHANGE']

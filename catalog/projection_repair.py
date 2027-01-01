"""Explicit one-row synthetic projection repair; never validate or publish content."""
import json
import re
import time
import unicodedata
from datetime import datetime
from decimal import Decimal

from django.conf import settings
from django.core import signing
from django.db import IntegrityError, connections
from django.db.models.functions import Substr
from django.utils.crypto import constant_time_compare, salted_hmac

from daroobank.write_conflict_boundary import write_conflict_boundary

from .irc_guard import is_duplicate_violation
from .models import PRESENTATION_SEARCH_FIELDS, ProductPresentation
from .normalization import normalize_search
from .write_locks import lock_irc

MAX_PK = 9_223_372_036_854_775_807
MAX_TOKEN_LENGTH = 512
MAX_SEARCH_LENGTH = 8192
TOKEN_AGE = 600
SALT = 'catalog.synthetic-projection-repair.v1'
DB_ALIAS = 'default'
# Only the historically required display fields must be non-empty; structured
# fields added later (AI-02) are optional and blank on legacy rows.
REQUIRED_FIELDS = {'name_fa', 'manufacturer', 'strength', 'dosage_form', 'package_description'}


class ProjectionRepairError(ValueError):
    """An unavailable, unsafe, invalid or stale repair request."""


class ProjectionRepairConflict(ProjectionRepairError):
    """The database refused the repair because the row is a duplicate claim (N-2).

    A repair never acknowledges a duplicate on its own: the owner decision has to
    name an actor and a reason. The repair is refused as a whole — the transaction
    rolls back, and no revision or acknowledgement row is left behind — and the
    caller is told which decision is missing instead of seeing a raw
    ``IntegrityError``.
    """


def _require_development():
    if not settings.DEBUG:
        raise ProjectionRepairError('Projection repair is restricted to development.')


def _id(value):
    return type(value) is int and 1 <= value <= MAX_PK


def _expected(row):
    for field in PRESENTATION_SEARCH_FIELDS:
        value = row[field]
        max_length = ProductPresentation._meta.get_field(field).max_length
        if (not isinstance(value, str) or len(value) > max_length
                or any(unicodedata.category(c) in ('Cc', 'Cs') for c in value)
                or (field in REQUIRED_FIELDS and not normalize_search(value))):
            return None
    if not isinstance(row['search_text'], str) or len(row['search_text']) > MAX_SEARCH_LENGTH:
        return None
    if not isinstance(row['irc_normalized'], str) or len(row['irc_normalized']) > 80:
        return None
    search = normalize_search(' '.join(row[field] for field in PRESENTATION_SEARCH_FIELDS))
    irc = normalize_search(row['irc'])
    if len(search) > MAX_SEARCH_LENGTH or len(irc) > 80:
        return None
    return {'search_text': search, 'irc_normalized': irc}


def _digest(kind, value):
    return salted_hmac(f'{SALT}.{kind}', value, algorithm='sha256').hexdigest()


def _database_digest():
    db = connections[DB_ALIAS].settings_dict
    # Do not include credentials or expose DB coordinates in the signed payload.
    identity = json.dumps([DB_ALIAS, db.get('ENGINE'), db.get('NAME'), db.get('HOST'), db.get('PORT')],
                          ensure_ascii=True, separators=(',', ':'))
    return _digest('database', identity)


def _json_default(value):
    if isinstance(value, datetime):
        # DjangoJSONEncoder truncates datetimes to milliseconds, losing changes
        # within a millisecond; retain the complete database microsecond value.
        return {'datetime': value.isoformat(timespec='microseconds')}
    if isinstance(value, Decimal):
        # ``package_quantity`` is numeric with four decimals and is non-null on every
        # record the manual-entry flow writes with a stated quantity. Serialise the
        # exact decimal rather than a float, so two previews of the same row hash the
        # same state and no precision is invented into the signed payload.
        return {'decimal': format(value, 'f')}
    raise TypeError('Unexpected snapshot value')


def _state_digest(row, expected):
    state = json.dumps({'row': row, 'expected': expected}, default=_json_default,
                       ensure_ascii=True, sort_keys=True, separators=(',', ':'))
    return _digest('state', state)


# N-2: the database owns ``irc_normalized`` from migration 0012 onwards. This tool
# therefore repairs only the Python-derived ``search_text``; when the two disagree
# about the IRC projection the database is right and the row needs the backfill
# migration, not a synthetic repair.
APP_OWNED_FIELDS = ('search_text',)
DATABASE_OWNED_FIELDS = ('irc_normalized',)


def _changed(row, expected):
    """Fields this tool is allowed to write, that disagree with the derivation."""
    return [field for field in APP_OWNED_FIELDS if row[field] != expected[field]]


def _deferred(row, expected):
    """Fields the database derives itself, that disagree with the derivation."""
    return [field for field in DATABASE_OWNED_FIELDS if row[field] != expected[field]]


def _fetch_row(presentation_id, *, lock=False):
    """Fetch at most one extra projection character to detect oversized data.

    The SQL still has to evaluate the substring; this limits returned text, not
    PostgreSQL's work. For safe lengths the full field remains in the state hash.
    """
    query = ProductPresentation.objects.using(DB_ALIAS).filter(pk=presentation_id)
    if lock:
        query = query.select_for_update()
    fields = [field.attname for field in ProductPresentation._meta.concrete_fields if field.attname != 'search_text']
    row = query.values(*fields, _bounded_search=Substr('search_text', 1, MAX_SEARCH_LENGTH + 1)).first()
    if row is not None:
        row['search_text'] = row.pop('_bounded_search')
    return row


def preview_projection(*, presentation_id):
    """Read a single row; output only fixed statuses, ID, field names and a signed token."""
    _require_development()
    if not _id(presentation_id):
        raise ProjectionRepairError('Invalid presentation.')
    row = _fetch_row(presentation_id)
    if row is None:
        raise ProjectionRepairError('Invalid presentation.')
    expected = _expected(row)
    if expected is None:
        return {'id': presentation_id, 'status': 'unsafe', 'fields': []}
    fields = _changed(row, expected)
    deferred = _deferred(row, expected)
    if not fields:
        # Nothing this tool may write is stale. If the IRC projection is stale the
        # row predates the derived-projection trigger: that is a data repair
        # (``0014``), not a synthetic one, and silently rewriting another module's
        # column from here is exactly the ambiguity N-2 removes.
        result = {'id': presentation_id,
                  'status': 'projection_backfill_required' if deferred else 'consistent',
                  'fields': []}
        if deferred:                      # absent means "nothing deferred", as before
            result['deferred'] = deferred
        return result
    token = signing.dumps({'id': presentation_id, 'state': _state_digest(row, expected),
                           'database': _database_digest()}, salt=SALT)
    result = {'id': presentation_id, 'status': 'needs_repair', 'fields': fields, 'token': token}
    if deferred:
        result['deferred'] = deferred
    return result


def apply_projection(*, presentation_id, token, synthetic_confirmed=False):
    """Recheck signed observation while holding a row lock; change only derived columns."""
    _require_development()
    if (synthetic_confirmed is not True or not _id(presentation_id) or not isinstance(token, str) or not token
            or len(token) > MAX_TOKEN_LENGTH or token.startswith('.')):
        raise ProjectionRepairError('Invalid or stale repair request.')
    try:
        data = signing.loads(token, salt=SALT, max_age=TOKEN_AGE)
        timestamp = signing.b62_decode(token.rsplit(':', 2)[-2])
        if (timestamp > time.time() or not isinstance(data, dict) or set(data) != {'id', 'state', 'database'}
                or type(data['id']) is not int or data['id'] != presentation_id
                or not isinstance(data['state'], str) or not re.fullmatch(r'[0-9a-f]{64}', data['state'])
                or not isinstance(data['database'], str) or not re.fullmatch(r'[0-9a-f]{64}', data['database'])
                or not constant_time_compare(data['database'], _database_digest())):
            raise ProjectionRepairError('Invalid or stale repair request.')
    except (signing.BadSignature, ValueError, TypeError, KeyError, IndexError, OverflowError) as exc:
        raise ProjectionRepairError('Invalid or stale repair request.') from exc
    # DB_ALIAS is deliberately the default database, matching the boundary's
    # transaction. Translate only selected PostgreSQL conflicts after rollback.
    with write_conflict_boundary(ProjectionRepairError):
        # The projection this repair writes is a lookup identity: serialize
        # with every other writer of the same identity, key before row lock
        # (one global order). The bounded pre-read transfers only the raw
        # ``irc`` column; the signed state digest below still rejects the
        # repair if the row changed in between, so this pre-read cannot be
        # stale in a way that writes a projection for a different identity.
        current_irc = (ProductPresentation.objects.using(DB_ALIAS)
                       .filter(pk=presentation_id).values_list('irc', flat=True).first())
        lock_irc(normalize_search(current_irc or ''))
        row = _fetch_row(presentation_id, lock=True)
        if row is None:
            raise ProjectionRepairError('Invalid or stale repair request.')
        expected = _expected(row)
        if expected is None or not constant_time_compare(data['state'], _state_digest(row, expected)):
            raise ProjectionRepairError('Invalid or stale repair request.')
        fields = _changed(row, expected)
        if not fields:
            raise ProjectionRepairError('Invalid or stale repair request.')
        # A deliberate restricted bulk update avoids model validation of unrelated
        # fields and changes no source, identity, publication or provenance field.
        try:
            ProductPresentation.objects.using(DB_ALIAS).filter(pk=presentation_id).update(
                **{field: expected[field] for field in fields})
        except IntegrityError as exc:
            # The registry trigger refuses an unacknowledged duplicate claim. Do not
            # let a driver error escape, and do not acknowledge on the caller's
            # behalf: name the decision that is missing.
            if is_duplicate_violation(exc):
                raise ProjectionRepairConflict(
                    'این رکورد ادعای IRC تکراری بدون تأیید مالک است؛ پیش از ترمیم پروجکشن، '
                    'تکرار باید از مسیر ورود دستی با دلیل تأیید شود.') from exc
            raise
        # The database derives the IRC projection itself (0012); the repair must not
        # report a projection it did not fix. Re-read inside the same transaction.
        verification = _fetch_row(presentation_id)
        if verification is not None:
            recheck = _expected(verification)
            if recheck is None or _changed(verification, recheck):
                raise ProjectionRepairError('پروجکشن پس از ترمیم با مقدار مشتق‌شده هم‌خوان نشد؛ '
                                            'ترمیم بازگردانده شد.')
    result = {'id': presentation_id, 'status': 'repaired', 'fields': fields}
    if _deferred(row, expected):
        result['deferred'] = _deferred(row, expected)
    return result

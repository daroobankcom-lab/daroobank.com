"""Serialize service-layer writers that target the same normalized IRC identity.

AI-01 extended candidate (disposable evidence tree; not an owner-approved
production change). Every manual/import/repair writer takes a transaction-level
PostgreSQL advisory lock keyed on the row's blocking-duplicate identities
(normalized IRC and the sellable-package tuple of ``catalog.duplicates``)
*before* its duplicate pre-check, so the pre-check and the INSERT/UPDATE are
one serialized unit per identity. The tuple key is what serializes blank-IRC
writers, whose blocking identity is the tuple rule. Writers targeting
different identities never block each other, and
the lock is released by the database when the transaction ends (commit,
rollback or session loss). An explicitly owner-acknowledged duplicate remains
creatable: after the holder commits, an acknowledging writer re-checks (and
sees the duplicate), records the acknowledgement, and only then writes.

Lock ordering, which is what keeps this deadlock-free:

* the IRC key is always taken before any row lock on
  ``catalog_productpresentation``;
* multi-value callers (a CSV batch) lock their keys up front in sorted order.

``hashtext`` maps a key onto 32 bits, so two unrelated identities can share a
lock: that only adds serialization, never a missed check, because the
duplicate pre-check still runs under the lock.

**Scope limit (honest):** this protects only the service paths that take the
lock. Model-level ``save()`` (including partial saves), ``bulk_create`` /
queryset ``update()`` and raw SQL bypass it, exactly as they bypass
``blocking_duplicates``. It is not database-wide protection; that requires a
schema/policy decision that is still open (see the AI-01 extended report).
"""
from django.db import DEFAULT_DB_ALIAS, connections

IRC_LOCK_SCOPE = 'daroobank.irc_normalized:'
IDENTITY_LOCK_SCOPE = 'daroobank.identity:'
# The blocking duplicate rule for blank-IRC rows is the exact sellable-package
# identity (see catalog.duplicates.IDENTITY_FIELDS). Blank IRCs are legal and
# common, so they cannot take the IRC key; instead every service writer also
# locks this tuple key. Two writers whose rows would block each other as
# ``identity`` duplicates share the tuple key and serialize; writers whose
# tuples differ never block.
IDENTITY_FIELDS = ('name_fa', 'manufacturer', 'strength', 'dosage_form', 'package_description')


def _lock(cursor, key):
    cursor.execute('SELECT pg_advisory_xact_lock(hashtext(%s))', [key])


def lock_keys(*keys, using=DEFAULT_DB_ALIAS):
    """Lock the given full advisory keys, sorted and de-duplicated."""
    ordered = sorted({key for key in keys if key})
    if not ordered:
        return 0
    with connections[using].cursor() as cursor:
        for key in ordered:
            _lock(cursor, key)
    return len(ordered)


def identity_lock_key(values):
    """Tuple-identity lock key for prospective field *values*."""
    from .normalization import normalize_search
    parts = []
    for field in IDENTITY_FIELDS:
        value = values.get(field, '')
        parts.append(normalize_search(value if isinstance(value, str) else ''))
    return IDENTITY_LOCK_SCOPE + '\x1f'.join(parts)


def service_lock_keys(values):
    """Every lock key a service writer needs for prospective *values*.

    The IRC key (skipped for blank IRCs, whose key would be empty) plus the
    tuple-identity key. Updates additionally pass their current row values so
    the old identity is locked too: a peer cannot claim the old identity
    mid-update, and the key-before-row-lock order is unchanged.
    """
    keys = []
    irc = locked_irc(values)
    if irc:
        keys.append(IRC_LOCK_SCOPE + irc)
    keys.append(identity_lock_key(values))
    return keys


def lock_irc(*values, using=DEFAULT_DB_ALIAS):
    """Lock the given *normalized* IRC values for the rest of the transaction.

    Values are taken in sorted, de-duplicated order and empty values are
    skipped (blank IRCs are legal and common, and must never serialize).
    Returns the number of keys locked.
    """
    keys = sorted({IRC_LOCK_SCOPE + value for value in values if value})
    if not keys:
        return 0
    with connections[using].cursor() as cursor:
        for key in keys:
            _lock(cursor, key)
    return len(keys)


def locked_irc(values):
    """Normalized IRC of prospective field values, for lock call sites."""
    value = values.get('irc', '')
    from .normalization import normalize_search
    return normalize_search(value if isinstance(value, str) else '')

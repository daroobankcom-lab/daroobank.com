"""Serialize service-layer writers that target the same normalized IRC identity.

AI-01 extended candidate (disposable evidence tree; not an owner-approved
production change). Every manual/import/repair writer takes a transaction-level
PostgreSQL advisory lock keyed on the normalized IRC *before* its duplicate
pre-check, so the pre-check and the INSERT/UPDATE are one serialized unit per
identity. Writers targeting different identities never block each other, and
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


def _lock(cursor, key):
    cursor.execute('SELECT pg_advisory_xact_lock(hashtext(%s))', [key])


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

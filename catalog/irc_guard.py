"""Acknowledgement protocol for the database-level IRC identity guard.

The guard itself lives in the database (migration ``0011_irc_acknowledgement_registry``):
``catalog_ircholder`` holds one claim per presentation, with a partial unique
index that allows exactly one *unacknowledged* holder per IRC. The service layer
therefore does not need a lock to be correct — it needs a way to say *this write
is an acknowledged duplicate*, which is what this module provides:

* :func:`acknowledging_duplicates` sets the transaction-local setting
  ``daroobank.irc_ack`` to a token that names the actor and the reason. The
  trigger copies that token into the holder row and into the append-only
  ``catalog_ircacknowledgement`` evidence row.
* :func:`clearing_acknowledgement` sets it to the empty string. Every write that
  is *not* an acknowledged duplicate goes through this, because the setting is
  transaction-local: without an explicit reset, one acknowledged row in a CSV
  batch would authorise every later row of the same batch. That bug is exactly
  the kind this module exists to make impossible.
* :func:`is_duplicate_violation` recognises the guard's refusal so services can
  translate it into the product's own error instead of a raw ``IntegrityError``.
"""
import hashlib
import uuid

from django.db import IntegrityError, connection

ACK_SETTING = 'daroobank.irc_ack'
DUPLICATE_CONSTRAINT = 'catalog_ircholder_single_unacknowledged'


def _set(value):
    """Set the transaction-local acknowledgement setting ('' clears it)."""
    with connection.cursor() as cursor:
        cursor.execute('SELECT set_config(%s, %s, true)', [ACK_SETTING, value])


def make_token(*, actor, reason, irc_normalized, duplicate_pks):
    """A token that identifies the acknowledging actor, reason and targets."""
    digest = hashlib.sha256(
        f'{getattr(actor, "pk", actor)}|{reason}|{irc_normalized}|{sorted(duplicate_pks)}|{uuid.uuid4()}'
        .encode()).hexdigest()[:40]
    return f'ack:{digest}'


class acknowledging_duplicates:
    """Context manager: this transaction may admit a duplicate of ``irc``."""

    def __init__(self, *, actor, reason, irc_normalized, duplicate_pks):
        self.token = make_token(actor=actor, reason=reason,
                                irc_normalized=irc_normalized, duplicate_pks=duplicate_pks)

    def __enter__(self):
        _set(self.token)
        return self.token

    def __exit__(self, *exc_info):
        _set('')
        return False


class clearing_acknowledgement:
    """Context manager: this transaction may **not** admit a duplicate."""

    def __enter__(self):
        _set('')
        return None

    def __exit__(self, *exc_info):
        return False


def is_duplicate_violation(exc):
    """True when ``exc`` is the guard refusing an unacknowledged duplicate.

    Two recognition routes, because they do not always agree: psycopg exposes
    the raised constraint in ``diag.constraint_name`` (the reliable one, since a
    hand-written ``RAISE`` message need not contain the name), while the text
    fallback covers drivers and proxies that only surface a message.
    """
    if not isinstance(exc, IntegrityError):
        return False
    cause = getattr(exc, '__cause__', None)
    diag = getattr(cause, 'diag', None)
    if getattr(diag, 'constraint_name', None) == DUPLICATE_CONSTRAINT:
        return True
    text = ' '.join(str(part) for part in getattr(exc, 'args', ()))
    if cause is not None:
        text += ' ' + str(cause)
    return DUPLICATE_CONSTRAINT in text


SYNONYM_LENGTH_CONSTRAINT = 'catalog_synonym_normalized_length'


def is_synonym_length_violation(exc):
    """True when the database refused an over-long normalized synonym (N-3)."""
    if not isinstance(exc, IntegrityError):
        return False
    cause = getattr(exc, '__cause__', None)
    diag = getattr(cause, 'diag', None)
    if getattr(diag, 'constraint_name', None) == SYNONYM_LENGTH_CONSTRAINT:
        return True
    text = ' '.join(str(part) for part in getattr(exc, 'args', ()))
    if cause is not None:
        text += ' ' + str(cause)
    return SYNONYM_LENGTH_CONSTRAINT in text


PROJECTION_LENGTH_CONSTRAINT = 'catalog_irc_projection_length'


def is_projection_length_violation(exc):
    """True when the database refused an IRC whose projection cannot fit (N-3 analogue)."""
    if not isinstance(exc, IntegrityError):
        return False
    cause = getattr(exc, '__cause__', None)
    diag = getattr(cause, 'diag', None)
    if getattr(diag, 'constraint_name', None) == PROJECTION_LENGTH_CONSTRAINT:
        return True
    text = ' '.join(str(part) for part in getattr(exc, 'args', ()))
    if cause is not None:
        text += ' ' + str(cause)
    return PROJECTION_LENGTH_CONSTRAINT in text

"""Test-only helper: write a duplicate IRC the way a legitimate writer would.

Stage-A-D refuses a second presentation with the same normalized IRC unless the
transaction acknowledges it. Several Stage-A fixtures deliberately create such pairs
(a published and an unpublished row with one code, a candidate/package comparison, an
oversized-row probe). Those fixtures keep their intent — they must still hold two rows
with one IRC — so they acknowledge the duplicate explicitly here instead of the guard
being weakened for tests.

The acknowledgement is not a bypass: it writes the same evidence row a real owner
decision writes, and the context manager clears the setting on exit so a later
assertion in the same transaction cannot be admitted by accident.
"""
from contextlib import contextmanager

from .irc_guard import acknowledging_duplicates
from .normalization import normalize_search as normalize

REASON = 'synthetic test fixture: deliberate duplicate'


@contextmanager
def duplicate_allowed(irc_normalized):
    with acknowledging_duplicates(actor=None, reason=REASON, irc_normalized=irc_normalized,
                                  duplicate_pks=[]):
        yield


@contextmanager
def triggers_disabled():
    """Write the data a superuser (or a pre-guard database) could have written.

    The inspector's job is to spot damaged rows, so its tests have to be able to
    create them. On Stage-A-D no ordinary write can produce a stale projection, so
    the damage is written the only way it still can be: with the row triggers off.
    That needs a superuser session; where the test role is not one, the test skips
    with that reason instead of pretending the state is reachable.
    """
    import unittest

    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute('SELECT rolsuper FROM pg_roles WHERE rolname = current_user')
        if not cursor.fetchone()[0]:
            raise unittest.SkipTest('damaged-row fixtures need a superuser session to disable triggers')
        cursor.execute("SELECT set_config('session_replication_role', 'replica', true)")
    try:
        yield
    finally:
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('session_replication_role', 'origin', true)")


def create_presentation(**values):
    """``ProductPresentation.objects.create`` for fixtures that may repeat a code.

    The acknowledgement is transaction-local, so this helper opens its own atomic
    block: a caller running in autocommit (a worker thread, a plain script) would
    otherwise see PostgreSQL end the implicit transaction — and drop the setting —
    before the ``INSERT``.
    """
    from django.db import transaction

    from .models import ProductPresentation

    with transaction.atomic(), duplicate_allowed(normalize(values.get('irc') or '')):
        return ProductPresentation.objects.create(**values)

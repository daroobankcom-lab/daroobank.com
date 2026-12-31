"""Use normal PostgreSQL behavior with fail-closed synthetic database creation.

The one deliberate addition is the flush wrapper: migration ``0017`` refuses to
truncate ``catalog_ircacknowledgement`` while it holds append-only evidence, and
an explicit ``daroobank.irc_evidence_reset`` setting is required to truncate it
anyway.  Test teardown (``TransactionTestCase``) and ``manage.py flush`` are
exactly such a deliberate reset, so this backend asks for it inside the flush
transaction.  Nothing in the application sets that setting.
"""
from django.db.backends.postgresql.base import DatabaseWrapper as PostgreSQLDatabaseWrapper
from django.db.backends.postgresql.operations import DatabaseOperations as PostgreSQLDatabaseOperations

from .creation import DatabaseCreation

EVIDENCE_RESET_SETTING = 'daroobank.irc_evidence_reset'
EVIDENCE_RESET_ALLOW = 'allow'


class DatabaseOperations(PostgreSQLDatabaseOperations):
    def sql_flush(self, style, tables, *, reset_sequences=False, allow_cascade=False):
        statements = super().sql_flush(
            style, tables, reset_sequences=reset_sequences, allow_cascade=allow_cascade)
        if not statements:
            return statements
        # ``execute_sql_flush`` runs every statement in one transaction, so a
        # transaction-local setting is visible to the TRUNCATE and disappears
        # with it.
        return [
            f"SELECT set_config('{EVIDENCE_RESET_SETTING}', '{EVIDENCE_RESET_ALLOW}', true);",
            *statements,
        ]


class DatabaseWrapper(PostgreSQLDatabaseWrapper):
    creation_class = DatabaseCreation
    ops_class = DatabaseOperations

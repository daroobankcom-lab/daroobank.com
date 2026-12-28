"""Development startup retry window; not a hard timeout for connection or query."""
import os
import sys
import time

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
import django

django.setup()
from django.db import OperationalError, connections


def wait_for_database(timeout=60, interval=2):
    deadline = time.monotonic() + timeout
    first_attempt = True
    while first_attempt or time.monotonic() < deadline:
        first_attempt = False
        try:
            with connections['default'].cursor() as cursor:
                cursor.execute('SELECT 1')
                cursor.fetchone()
            return True
        except OperationalError:
            connections['default'].close()
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return False
            time.sleep(min(interval, remaining))
    return False


ENCODING_QUERY = ("SELECT pg_encoding_to_char(encoding) FROM pg_database "
                  "WHERE datname = current_database()")
UTF8 = 'UTF8'
REFUSAL = """This database was created with the text encoding {encoding}, and DarooBank needs UTF-8.
Persian product names and search terms cannot be stored in a database that is not UTF-8, so the
site would fail on its first Persian record. Nothing has been deleted or changed.

What to do, in order of preference:
  * If this database is empty and you do not need it, you can deliberately recreate its volume:
    `docker compose down -v` deletes that one volume, and the next start creates a UTF-8 database.
    No script runs this for you, and it is the only command here that removes data.
  * If it holds data you want to keep, copy it out before you touch the volume: docs/LOCAL_REVIEW.md
    gives the exact commands, in order, and they are the only ones you need.
  * docs/LOCAL_REVIEW.md, section "If the database was created with the wrong encoding", has the
    same steps with the paths and the checks.

Do not remove a volume that holds records you still need."""


def database_encoding():
    """The text encoding of the database this process is connected to, for example 'UTF8'."""
    with connections['default'].cursor() as cursor:
        cursor.execute(ENCODING_QUERY)
        return cursor.fetchone()[0]


def require_utf8_database():
    """True when the database stores text as UTF-8; otherwise explain and return False.

    A database created by `compose.yaml` is UTF-8. One created by hand, or by an older stack with
    another encoding, is not, and Persian text in it fails with an error that names no cause.
    """
    encoding = database_encoding()
    if encoding == UTF8:
        print('Database encoding: UTF8.')
        return True
    print(REFUSAL.format(encoding=encoding), file=sys.stderr)
    return False


if __name__ == '__main__':
    if not wait_for_database():
        print('PostgreSQL did not become ready during the retry window.', file=sys.stderr)
        sys.exit(1)
    print('PostgreSQL is ready.')
    if not require_utf8_database():
        sys.exit(1)

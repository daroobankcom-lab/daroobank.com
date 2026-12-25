"""Run one check from an uploaded authorized export or an authorized API."""
import hashlib
from functools import partial

from daroobank.bounded_read import read_bounded_bytes

from .checks import (CheckConflict, CheckStopped, complete_check, confirm_access, fail_check, finish_if_duplicate,
                     stage_delivery, start_check)
from .fetch import SourceUnavailable, fetch_with_retry
from .models import MonitoredSource, SourceCheck
from .parsing import MAX_FILE_BYTES, SourceFormatError, parse_csv, parse_json


def _guarded(check, work):
    """Close the check on any failure; an unexpected one is recorded and re-raised."""
    try:
        return work()
    except SourceFormatError as exc:
        return fail_check(check, exc.code, columns=exc.columns)
    except SourceUnavailable as exc:
        return fail_check(check, exc.code, retry_after=exc.retry_after)
    except CheckStopped as exc:
        return fail_check(check, exc.code)
    except CheckConflict:
        raise
    except Exception:
        fail_check(check, 'internal_error')
        raise


def run_file_check(*, actor, source_id, file, expected_total=None, session_auth_hash=None):
    """Compare a file a named person obtained through the authorized channel.

    ``expected_total`` is the entry count the source published beside a file that does not state its own.
    """
    check = start_check(source_id=source_id, actor=actor, session_auth_hash=session_auth_hash,
                        methods=(MonitoredSource.FILE_CSV, MonitoredSource.FILE_JSON))
    if check.state != SourceCheck.RUNNING:
        return check
    source = check.source

    def work():
        try:
            data = read_bounded_bytes(file, limit=MAX_FILE_BYTES)
        except OSError:
            raise SourceFormatError('unreadable_file') from None
        if len(data) > MAX_FILE_BYTES:
            raise SourceFormatError('file_too_large')
        content = hashlib.sha256(data).hexdigest()
        duplicate = finish_if_duplicate(check, content, expected_total=expected_total)
        if duplicate is not None:
            return duplicate
        parse = parse_csv if source.access_method == MonitoredSource.FILE_CSV else parse_json
        delivery = parse(data, source.field_map, source.status_map)
        contradicted = expected_total is not None and delivery.declared_total not in (None, expected_total)
        if delivery.declared_total is None:
            delivery.declared_total = expected_total
        if delivery.cursor or contradicted:
            # A file that says there is more, or states another size, is not a proven complete list.
            stage_delivery(check, delivery, content_sha256=content)
            raise CheckStopped('incomplete_delivery')
        stage_delivery(check, delivery, content_sha256=content)
        return complete_check(check)
    return _guarded(check, work)


def run_api_check(*, source_id, fetch=None):
    """Read every page of an authorized API, resuming after the last stored page.

    Access is confirmed before every request, including each retry of one.
    """
    check = start_check(source_id=source_id, methods=(MonitoredSource.API_JSON,))
    if check.state != SourceCheck.RUNNING:
        return check
    source = check.source
    if fetch is None:
        fetch = partial(fetch_with_retry, before_request=partial(confirm_access, check))

    def work():
        current = check
        while True:
            cursor = current.checkpoint.get('cursor', '')
            if current.checkpoint.get('pages', 0) and not cursor:
                return complete_check(current)
            delivery = parse_json(fetch(source.endpoint_url, cursor), source.field_map, source.status_map)
            current = stage_delivery(current, delivery)
    return _guarded(check, work)

"""Run one check from an uploaded authorized export or an authorized API."""
import hashlib

from daroobank.bounded_read import read_bounded_bytes

from .checks import (CheckConflict, CheckStopped, complete_check, fail_check, finish_if_duplicate, stage_delivery,
                     start_check)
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


def run_file_check(*, actor, source_id, file, session_auth_hash=None):
    """Compare a file a named person obtained through the authorized channel."""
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
        duplicate = finish_if_duplicate(check, content)
        if duplicate is not None:
            return duplicate
        parse = parse_csv if source.access_method == MonitoredSource.FILE_CSV else parse_json
        delivery = parse(data, source.field_map, source.status_map)
        if delivery.cursor:
            # A file that says there is more is not a complete list.
            stage_delivery(check, delivery, content_sha256=content)
            raise CheckStopped('incomplete_delivery')
        stage_delivery(check, delivery, content_sha256=content)
        return complete_check(check)
    return _guarded(check, work)


def run_api_check(*, source_id, fetch=fetch_with_retry):
    """Read every page of an authorized API, resuming after the last stored page."""
    check = start_check(source_id=source_id, methods=(MonitoredSource.API_JSON,))
    if check.state != SourceCheck.RUNNING:
        return check
    source = check.source

    def work():
        current = check
        while True:
            cursor = current.checkpoint.get('cursor', '')
            if current.checkpoint.get('pages', 0) and not cursor:
                return complete_check(current)
            delivery = parse_json(fetch(source.endpoint_url, cursor), source.field_map, source.status_map)
            current = stage_delivery(current, delivery)
    return _guarded(check, work)

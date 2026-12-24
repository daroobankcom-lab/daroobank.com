"""One JSON line per event outside debug, holding no request or record content.

Outside debug Django reports an unhandled error only by e-mail to `ADMINS`, which is
empty here, so a 500 would leave no trace. These lines say what failed and where.

Messages and exception texts can carry a path, a search term, a host header, an address
or a database value. They are never written: only the fixed part of a message, numbers,
the matched route pattern and code locations are.

This module names no destination and records no reads. Collection, retention and access
to the lines are deployment decisions.
"""
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = str(Path(__file__).resolve().parent.parent) + '/'
METHODS = frozenset({'GET', 'HEAD', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'})
PROJECT_FRAMES = 6
LAST_FRAMES = 3
SQLSTATE = re.compile(r'[0-9A-Z]{5}')


class _Withheld:
    """Stands in for a message argument that may hold content."""

    def __str__(self):
        return '-'

    __repr__ = __str__


def _message(record):
    """The fixed part of a message; None when the logger was handed finished text."""
    if not isinstance(record.msg, str) or not isinstance(record.args, tuple) or not record.args:
        return None
    try:
        text = record.msg % tuple(arg if isinstance(arg, int) else _Withheld() for arg in record.args)
    except (TypeError, ValueError):
        return None
    return text if any(character.isalnum() for character in text) else None


def _is_project(path):
    return path.startswith(ROOT) and 'site-packages/' not in path


def _location(path):
    if _is_project(path):
        return path[len(ROOT):]
    return path.rpartition('site-packages/')[2] if 'site-packages/' in path else Path(path).name


def _error(exc):
    frames, project = [], []
    trace = exc.__traceback__
    while trace is not None:
        code = trace.tb_frame.f_code
        frames.append(f'{_location(code.co_filename)}:{trace.tb_lineno} {code.co_name}')
        if _is_project(code.co_filename):
            project.append(len(frames) - 1)
        trace = trace.tb_next
    # Our own code first of all: library frames alone would not say which view failed.
    kept = sorted({*project[-PROJECT_FRAMES:], *range(len(frames))[-LAST_FRAMES:]})
    error = {'type': type(exc).__name__, 'frames': [frames[index] for index in kept]}
    cause = exc.__cause__ or exc.__context__
    if cause is not None:
        error['cause'] = type(cause).__name__
    for candidate in (exc, cause):
        state = getattr(candidate, 'sqlstate', None)
        if isinstance(state, str) and SQLSTATE.fullmatch(state):
            error['sqlstate'] = state
            break
    return error


class EventFormatter(logging.Formatter):
    def format(self, record):
        event = {
            'time': datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec='milliseconds'),
            'level': record.levelname, 'logger': record.name, 'pid': record.process,
            'source': f'{record.module}:{record.lineno}',
        }
        message = _message(record)
        if message is not None:
            event['message'] = message
        status = getattr(record, 'status_code', None)
        if isinstance(status, int):
            event['status'] = status
        request = getattr(record, 'request', None)
        if hasattr(request, 'resolver_match'):
            event['method'] = request.method if request.method in METHODS else 'OTHER'
            # The pattern, such as `products/<int:pk>/`; an unmatched path is not recorded.
            event['route'] = request.resolver_match.route if request.resolver_match else None
        if record.exc_info and isinstance(record.exc_info[1], BaseException):
            event['error'] = _error(record.exc_info[1])
        return json.dumps(event, ensure_ascii=False)


def production_logging():
    """`LOGGING` for every process outside debug, including the server and commands.

    Standard error, because management commands print their reports to standard output.
    """
    events = {'handlers': ['events'], 'propagate': False}
    return {
        'version': 1, 'disable_existing_loggers': False,
        'formatters': {'event': {'()': 'daroobank.log_format.EventFormatter'}},
        'handlers': {'events': {'class': 'logging.StreamHandler', 'formatter': 'event',
                                'stream': 'ext://sys.stderr'}},
        'root': {'handlers': ['events'], 'level': 'WARNING'},
        'loggers': {'django': {**events, 'level': 'WARNING'},
                    'gunicorn.error': {**events, 'level': 'INFO'}},
    }

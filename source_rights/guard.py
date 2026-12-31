"""Point-of-use gate for any future external-source connector.

Every connector must call ``require_use`` immediately before each request (and before
each stored, transformed, cached or displayed item), passing the grants that are
recorded now. The day is read at the moment of the call, so an authorization that
expires or is withdrawn between two requests stops the next one.

No connector is implemented here. ``guarded_fetch`` takes an injected transport and
refuses before calling it unless ``collect`` is in force. The transport is never
supplied by this mission, so no real request can be made from this module.
"""
from datetime import datetime, UTC

from .policy import decide


class SourceNotAuthorized(PermissionError):
    def __init__(self, source_id, action, use_case, reason):
        super().__init__(f'{source_id}: {action} for {use_case} refused ({reason})')
        self.source_id = source_id
        self.action = action
        self.use_case = use_case
        self.reason = reason


def _today(today=None):
    return today if today is not None else datetime.now(UTC).date()


def require_use(source, grants, action, use_case, today=None):
    decision = decide(source, grants, action, use_case, _today(today))
    if not decision.allowed:
        raise SourceNotAuthorized(source.id, action, use_case, decision.reason)
    return decision


def guarded_fetch(source, grants, use_case, request, transport, today=None):
    """Call ``transport(request)`` only if ``collect`` is currently granted for ``use_case``."""
    require_use(source, grants, 'collect', use_case, today)
    return transport(request)

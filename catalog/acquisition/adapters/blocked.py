"""Blocked adapter: records the NFI status and refuses any automated retrieval."""
from ..source_status import SOURCES, AccessStatus
from .base import SourceNotAuthorized


class BlockedNfiAdapter:
    """Does not fetch. Every fetch attempt fails closed with the registry reason."""

    def __init__(self, source_key):
        if source_key not in ('nfi_legacy', 'nfi_current'):
            raise ValueError('unknown NFI source key')
        self.source = SOURCES[source_key]
        if self.source.access_status is not AccessStatus.BLOCKED_NOT_AUTHORIZED:
            raise RuntimeError('This adapter is only for blocked sources.')

    def status(self):
        return {'source': self.source.key, 'url': self.source.url, 'status': self.source.access_status.value,
                'reason': 'No documented AI-04 authorisation for automated collection; no official export located.'}

    def fetch_page(self, *_args, **_kwargs):
        raise SourceNotAuthorized(f'{self.source.key}: automated retrieval is blocked pending AI-04 authorisation.')

    def iter_records(self, *_args, **_kwargs):
        raise SourceNotAuthorized(f'{self.source.key}: automated retrieval is blocked pending AI-04 authorisation.')

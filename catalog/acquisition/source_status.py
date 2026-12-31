"""Source registry and authorisation state. Verified facts only; see docs/AI07_SOURCE_STATUS.md."""
from dataclasses import dataclass
from enum import Enum


class AccessStatus(str, Enum):
    """Access state of a source for automated collection (not a legal opinion)."""
    BLOCKED_NOT_AUTHORIZED = 'blocked_not_authorized'        # no AI-04 decision on file
    OWNER_EXPORT_ONLY = 'owner_export_only'                  # only a file supplied by the owner is accepted
    AUTHORIZED_FOR_COLLECTION = 'authorized_for_collection'  # reserved: needs documented AI-04 decision


@dataclass(frozen=True)
class SourceRecord:
    key: str
    name: str
    url: str
    http_observation: str
    access_status: AccessStatus
    notes: str


SOURCES = {
    'nfi_legacy': SourceRecord(
        key='nfi_legacy', name='NFI (legacy address)', url='https://irc.fda.gov.ir/nfi',
        http_observation='HTTP 500 from the verification tool on 2026-12-31; redirect behaviour not observed.',
        access_status=AccessStatus.BLOCKED_NOT_AUTHORIZED,
        notes='Named as the public search and price-lookup address in IFDA notices (2017, 2022 and later). '
              'Its current operating status is unverified.',
    ),
    'nfi_current': SourceRecord(
        key='nfi_current', name='NFI — national drug information system (current)', url='https://nfi.ttac.ir/',
        http_observation='HTTP 500 from the verification tool on 2026-12-31. Reported as the new official NFI '
                         'address in an IRIB news item dated 2026-11-23 and a mirrored article.',
        access_status=AccessStatus.BLOCKED_NOT_AUTHORIZED,
        notes='Public search by brand name, generic name, ATC, price and IRC is reported by press, not by an '
              'official technical document. No export, API, terms of use or licence was located.',
    ),
    'owner_export': SourceRecord(
        key='owner_export', name='Owner-supplied official export (CSV)', url='',
        http_observation='Not applicable.',
        access_status=AccessStatus.OWNER_EXPORT_ONLY,
        notes='Accepted only with a recorded AI-04 authorisation reference and an explicit source URL.',
    ),
}

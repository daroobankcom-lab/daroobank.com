"""Adapter contract. Adapters read; they never stage, approve or publish."""
from dataclasses import dataclass, field


class SourceNotAuthorized(RuntimeError):
    """Raised before any network or file access when the source has no recorded authorisation."""


class SourceFormatError(ValueError):
    """The source file or payload does not match the documented format."""


@dataclass(frozen=True)
class RawRecord:
    source_record_id: str
    fields: dict
    line: int


@dataclass(frozen=True)
class SourceManifest:
    source_key: str
    source_url: str
    source_revision: str
    declared_total: 'int | None'  # None when the source does not state a verifiable total
    authorization_ref: str
    fields: dict = field(default_factory=dict)

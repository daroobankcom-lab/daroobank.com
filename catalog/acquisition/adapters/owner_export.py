"""Reads a file supplied by the source owner, with a manifest recording the authorisation.

No network access. Refuses to run without an authorisation reference and an HTTPS source URL.
Stable order: sorted by source_record_id so batches are reproducible.
"""
import csv
import io
import json
from pathlib import Path

from ..normalization.text import has_unsafe_control
from .base import RawRecord, SourceFormatError, SourceManifest, SourceNotAuthorized

MAX_BYTES = 5 * 1024 * 1024
MANIFEST_KEYS = {'source_key', 'source_url', 'source_revision', 'declared_total', 'authorization_ref'}
PRODUCT_COLUMNS = ('source_record_id', 'name_fa', 'name_en', 'generic_name', 'manufacturer', 'strength',
                   'dosage_form', 'route', 'package_description', 'package_quantity', 'irc', 'atc_code')
PRICE_COLUMNS = ('amount', 'currency', 'category', 'unit', 'effective_date', 'source_published_date')
REQUIRED_COLUMNS = ('source_record_id',)


def load_manifest(path):
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise SourceFormatError('manifest is unreadable JSON') from exc
    if not isinstance(data, dict) or set(data) != MANIFEST_KEYS:
        raise SourceFormatError('manifest must contain exactly the documented keys')
    if not isinstance(data['authorization_ref'], str) or not data['authorization_ref'].strip():
        raise SourceNotAuthorized('manifest has no AI-04 authorisation reference')
    if data['declared_total'] is not None and (type(data['declared_total']) is not int or data['declared_total'] < 0):
        raise SourceFormatError('declared_total must be a non-negative integer or null')
    return SourceManifest(source_key=data['source_key'], source_url=data['source_url'],
                          source_revision=data['source_revision'], declared_total=data['declared_total'],
                          authorization_ref=data['authorization_ref'].strip())


class OwnerExportAdapter:
    def __init__(self, manifest: SourceManifest, csv_path):
        if not manifest.authorization_ref:
            raise SourceNotAuthorized('authorisation reference is required')
        if not manifest.source_url.startswith('https://') or has_unsafe_control(manifest.source_url):
            raise SourceFormatError('source URL must be an HTTPS URL')
        self.manifest = manifest
        self.csv_path = Path(csv_path)

    def iter_records(self):
        """Yield RawRecord objects in stable order. Raises SourceFormatError on structural drift."""
        try:
            data = self.csv_path.read_bytes()
        except OSError as exc:
            raise SourceFormatError('export file is unreadable') from exc
        if len(data) > MAX_BYTES:
            raise SourceFormatError('export exceeds the size bound')
        try:
            text = data.decode('utf-8-sig')
        except UnicodeDecodeError as exc:
            raise SourceFormatError('export must be UTF-8') from exc
        reader = csv.DictReader(io.StringIO(text, newline=''), strict=True)
        expected = set(PRODUCT_COLUMNS) | set(PRICE_COLUMNS)
        header = set(reader.fieldnames or ())
        missing = [c for c in REQUIRED_COLUMNS if c not in header]
        unknown = header - expected
        if missing or unknown:
            raise SourceFormatError(f'unexpected columns: missing={missing} unknown={sorted(unknown)}')
        rows = []
        try:
            for line, row in enumerate(reader, start=2):
                if None in row or any(v is None for v in row.values()):
                    raise SourceFormatError(f'line {line}: wrong number of fields')
                clean = {k: (v or '').strip() for k, v in row.items()}
                if any(has_unsafe_control(v) for v in clean.values()):
                    raise SourceFormatError(f'line {line}: control characters present')
                if not clean['source_record_id']:
                    raise SourceFormatError(f'line {line}: empty source_record_id')
                rows.append(RawRecord(source_record_id=clean['source_record_id'], fields=clean, line=line))
        except csv.Error as exc:
            raise SourceFormatError('invalid CSV') from exc
        rows.sort(key=lambda r: r.source_record_id)
        yield from rows

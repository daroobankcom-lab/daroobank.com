"""Bounded, strict decoding of authorized files and API pages into canonical rows.

Only mapped columns are kept. Unmapped columns are dropped, but their names are
reported so that a changed source structure is noticed.
"""
import csv
import io
import json
import unicodedata
from dataclasses import dataclass, field

from catalog.normalization import normalize_search

from .registry import CANONICAL_FIELDS, digest

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_ROWS = 50_000
MAX_COLUMNS = 100
LIMITS = {'record_id': 160, 'irc': 80}
DEFAULT_LIMIT = 300


class SourceFormatError(ValueError):
    """A fixed failure code only; never the payload, which may be restricted."""

    def __init__(self, code, columns=()):
        super().__init__(code)
        self.code = code
        self.columns = sorted(columns)


@dataclass
class Delivery:
    rows: list = field(default_factory=list)
    columns: list = field(default_factory=list)
    rejected: int = 0
    declared_total: int | None = None
    cursor: str = ''


def comparable(value):
    """Ignore script, case and spacing variants, but never digits or separators."""
    return normalize_search(value).replace('٫', '.').replace(' ', '')


def comparable_status(fields):
    """Two different unmapped source values must not look like the same status."""
    status = fields.get('status', '')
    return f"unknown:{comparable(fields.get('status_raw', ''))}" if status == 'unknown' else status


def payload_sha256(fields):
    values = {name: comparable(fields.get(name, '')) for name in CANONICAL_FIELDS}
    return digest({**values, 'status': comparable_status(fields)})


def _cell(value):
    if value is None:
        return ''
    if type(value) is int:  # JSON identifiers are sometimes numbers; floats would lose digits.
        return str(value)
    if not isinstance(value, str) or _has_controls(value):
        raise ValueError
    return unicodedata.normalize('NFC', value).strip()


def normalize_row(raw, field_map, status_map):
    """Canonical fields for one row, or None when it cannot be trusted."""
    try:
        fields = {name: _cell(raw.get(column)) for name, column in field_map.items()}
    except ValueError:
        return None
    if any(len(value) > LIMITS.get(name, DEFAULT_LIMIT) for name, value in fields.items()):
        return None
    if not 1 <= len(comparable(fields.get('record_id', ''))) <= LIMITS['record_id'] or not (
            comparable(fields.get('name_fa', '')) or comparable(fields.get('name_en', ''))):
        return None
    if 'status' in fields:
        # An unmapped source value stays "unknown"; it is never read as active or safe.
        fields['status_raw'] = fields['status']
        fields['status'] = status_map.get(normalize_search(fields['status']), 'unknown')
    return fields


def _has_controls(value):
    return any(unicodedata.category(char) in ('Cc', 'Cs') for char in value)


def _check_columns(columns, required):
    if (len(columns) > MAX_COLUMNS or len(set(columns)) != len(columns)
            or any(len(column) > 100 or _has_controls(column) for column in columns)):
        raise SourceFormatError('invalid_columns')
    if not set(required) <= set(columns):
        raise SourceFormatError('missing_columns', columns)


def parse_csv(data, field_map, status_map):
    if len(data) > MAX_FILE_BYTES:
        raise SourceFormatError('file_too_large')
    delivery = Delivery()
    try:
        reader = csv.reader(io.StringIO(data.decode('utf-8-sig'), newline=''), strict=True)
        header = [column.strip() for column in next(reader, [])]
        if not any(header):
            raise SourceFormatError('empty_result')
        _check_columns(header, field_map.values())
        delivery.columns = sorted(header)
        for values in reader:
            if not values:
                continue
            if len(delivery.rows) + delivery.rejected >= MAX_ROWS:
                raise SourceFormatError('too_many_rows')
            row = normalize_row(dict(zip(header, values)), field_map, status_map) if len(values) == len(header) else None
            if row is None:
                delivery.rejected += 1
            else:
                delivery.rows.append(row)
    except (UnicodeDecodeError, csv.Error):
        raise SourceFormatError('invalid_encoding_or_csv') from None
    return delivery


def _reject_constant(_value):
    raise ValueError


def _unique_object(pairs):
    # JSON readers silently keep the last of two equal names, which could drop a whole list of entries.
    found = dict(pairs)
    if len(found) != len(pairs):
        raise ValueError
    return found


def parse_json(data, field_map, status_map):
    """A list of objects, or ``{"records": [...], "total": n, "next": "cursor"}``."""
    if len(data) > MAX_FILE_BYTES:
        raise SourceFormatError('file_too_large')
    try:
        document = json.loads(data.decode('utf-8-sig'), parse_constant=_reject_constant,
                              object_pairs_hook=_unique_object)
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise SourceFormatError('invalid_json') from None
    envelope = {'records': document} if isinstance(document, list) else document
    if not isinstance(envelope, dict) or not isinstance(envelope.get('records'), list):
        raise SourceFormatError('unexpected_structure')
    records, total, cursor = envelope['records'], envelope.get('total'), envelope.get('next')
    if (any(not isinstance(record, dict) for record in records)
            or (total is not None and (type(total) is not int or not 0 <= total <= 2_147_483_647))
            or (cursor is not None
                and (not isinstance(cursor, str) or len(cursor) > 500 or _has_controls(cursor)))):
        raise SourceFormatError('unexpected_structure')
    if len(records) > MAX_ROWS:
        raise SourceFormatError('too_many_rows')
    delivery = Delivery(declared_total=total, cursor=cursor or '')
    if records:
        # Objects may omit empty keys, so one page proves little; the whole delivery's
        # columns are checked again before it is compared.
        columns = sorted({key for record in records for key in record})
        _check_columns(columns, [field_map['record_id']])
        delivery.columns = columns
    for record in records:
        row = normalize_row(record, field_map, status_map)
        if row is None:
            delivery.rejected += 1
        else:
            delivery.rows.append(row)
    return delivery

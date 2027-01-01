"""Explicit quality outcomes. Missing information is never filled with an inferred value."""
from enum import Enum
from urllib.parse import urlsplit

from ..normalization.irc import irc_key, irc_shape_ok
from ..normalization.price import CATEGORIES, UNITS, PriceError, to_rial
from ..normalization.text import has_unsafe_control, search_key


class Quality(str, Enum):
    VALID = 'VALID'
    VALID_WITH_WARNINGS = 'VALID_WITH_WARNINGS'
    INCOMPLETE = 'INCOMPLETE'
    IDENTITY_CONFLICT = 'IDENTITY_CONFLICT'
    PRICE_CONFLICT = 'PRICE_CONFLICT'
    SOURCE_NOT_AUTHORIZED = 'SOURCE_NOT_AUTHORIZED'
    CLINICAL_REVIEW_REQUIRED = 'CLINICAL_REVIEW_REQUIRED'
    REJECTED = 'REJECTED'


REQUIRED_PRODUCT = ('source_record_id', 'name_fa', 'manufacturer', 'strength', 'dosage_form', 'package_description')
# Fields used to stage the record into the existing product-candidate CSV format.
STAGING_PRODUCT_FIELDS = ('source_record_id', 'name_fa', 'name_en', 'manufacturer', 'strength',
                          'dosage_form', 'package_description', 'irc')


def _https(url):
    try:
        p = urlsplit(url)
    except ValueError:
        return False
    return (p.scheme == 'https' and bool(p.netloc) and not p.username and not p.password
            and not p.query and not p.fragment and not has_unsafe_control(url) and url == url.strip())


def validate_product(record, *, source_url, authorized):
    """Return ``(quality, problems, warnings)`` for one official product presentation."""
    problems, warnings = [], []
    if not authorized:
        return Quality.SOURCE_NOT_AUTHORIZED, ['source has no recorded authorisation'], []
    for field in STAGING_PRODUCT_FIELDS + ('generic_name', 'atc_code', 'route'):
        value = record.get(field, '')
        if not isinstance(value, str) or has_unsafe_control(value):
            return Quality.REJECTED, [f'{field} contains invalid characters'], []
    if not _https(source_url):
        return Quality.REJECTED, ['source URL must be a plain HTTPS URL without credentials, query or fragment'], []
    missing = [f for f in REQUIRED_PRODUCT if not search_key(record.get(f, ''))]
    if missing:
        return Quality.INCOMPLETE, [f'missing required field: {f}' for f in missing], []
    if not record.get('irc'):
        warnings.append('IRC missing: identity rests on package fields only')
    elif not irc_shape_ok(record['irc']):
        warnings.append('IRC shape not verified against an official specification; manual review')
    for f in ('name_en', 'generic_name', 'atc_code', 'route', 'package_quantity'):
        if not record.get(f):
            warnings.append(f'{f} not provided by source')
    return (Quality.VALID_WITH_WARNINGS if warnings else Quality.VALID), problems, warnings


def validate_price(row, *, authorized):
    """Validate one price observation row (no approval). Returns ``(quality, problems, rial)``."""
    if not authorized:
        return Quality.SOURCE_NOT_AUTHORIZED, ['source has no recorded authorisation'], None
    problems = []
    if row.get('category') not in CATEGORIES:
        problems.append('price category is not in the source-defined set')
    if row.get('unit') not in UNITS:
        problems.append('unit is not in the declared set')
    if row.get('category') == 'unit' and row.get('unit') == 'package':
        problems.append('unit price cannot be measured per package')
    if not row.get('effective_date'):
        problems.append('effective date not stated by source (left blank; not inferred)')
        # Missing effective date is an incompleteness for review, not a rejection.
    rial = None
    try:
        rial = to_rial(row.get('amount', ''), row.get('currency', ''))
    except PriceError as exc:
        return Quality.REJECTED, [str(exc)], None
    hard = [p for p in problems if 'not stated' not in p]
    if hard:
        return Quality.INCOMPLETE, problems, rial
    if problems:
        return Quality.VALID_WITH_WARNINGS, problems, rial
    return Quality.VALID, [], rial

"""Exact, declared-unit price conversion. No rounding; no guessing of Rial versus Toman."""
from decimal import Decimal, InvalidOperation

from .text import search_key

MAX_RIAL = 9_223_372_036_854_775_807
CATEGORIES = frozenset({'official_consumer', 'retail', 'manufacturer', 'wholesale', 'unit'})
UNITS = frozenset({'package', 'tablet', 'capsule', 'ampoule', 'vial', 'ml'})
CURRENCIES = frozenset({'RIAL', 'TOMAN'})


class PriceError(ValueError):
    pass


def parse_amount(text):
    """Return the original decimal string after mapping digits; reject separators and exponents."""
    if not isinstance(text, str):
        raise PriceError('amount must be text')
    value = search_key(text).replace('٫', '.')
    if not value or len(value) > 50 or not all(c.isdigit() or c == '.' for c in value):
        raise PriceError('amount must be a plain positive decimal')
    try:
        dec = Decimal(value)
    except InvalidOperation as exc:
        raise PriceError('amount is not a decimal') from exc
    if dec <= 0 or dec.as_tuple().exponent < -1:
        raise PriceError('amount must be positive with at most one decimal place')
    if ',' in value:
        raise PriceError('thousands separators are not accepted')
    return value


def to_rial(amount_text, currency):
    """Exact Rial integer. TOMAN is multiplied by ten; remainder that is not whole Rial is rejected."""
    if currency not in CURRENCIES:
        raise PriceError('currency must be explicitly RIAL or TOMAN')
    dec = Decimal(parse_amount(amount_text))
    rial = dec * (10 if currency == 'TOMAN' else 1)
    if rial != rial.to_integral_value():
        raise PriceError('amount does not convert exactly to whole Rial')
    value = int(rial)
    if not 0 < value <= MAX_RIAL:
        raise PriceError('amount outside the supported range')
    return value

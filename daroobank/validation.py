"""Small shared validators for private intake; not evidence or URL fetching."""
import unicodedata
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator


def has_control_or_surrogate(value):
    """Check a string before trimming can hide controls at its boundaries."""
    return any(unicodedata.category(char) in ('Cc', 'Cs') for char in value)


def has_forbidden_multiline_control(value):
    """Permit tab and line breaks, but not other control or surrogate characters."""
    return any(unicodedata.category(c) == 'Cs' or (unicodedata.category(c) == 'Cc' and c not in '\n\r\t')
               for c in value)


def valid_private_source_url(value):
    if (not isinstance(value, str) or not value or len(value) > 200 or value != value.strip()
            or '?' in value or '#' in value
            or any(unicodedata.category(char) in ('Cc', 'Cs') for char in value)):
        return False
    try:
        URLValidator(schemes=['https'])(value)
        parsed = urlsplit(value)
        return parsed.username is None and parsed.password is None and not parsed.query and not parsed.fragment
    except (ValidationError, ValueError, UnicodeError):
        return False


def valid_review_reason(value):
    return (isinstance(value, str) and 12 <= len(value.strip()) <= 1000
            and not has_forbidden_multiline_control(value))


def valid_meaningful_reason(value, *, max_length=1000):
    """Require visible, meaningful text without inventing a minimum length.

    Letters and numbers are the smallest useful justification.  In particular,
    whitespace, zero-width characters, bidi controls, punctuation and symbols
    alone do not become a reviewer explanation merely because they are non-empty.
    Control and surrogate characters are rejected before trimming as elsewhere in
    the staff forms.
    """
    return (isinstance(value, str) and len(value) <= max_length
            and not has_forbidden_multiline_control(value)
            and any(unicodedata.category(char)[0] in 'LN' for char in value))

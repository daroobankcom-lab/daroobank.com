"""Original text is kept verbatim; these helpers only build separate search keys."""
import re
import unicodedata

_DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹', '01234567890123456789')
_CHAR_MAP = str.maketrans({'ي': 'ی', 'ى': 'ی', 'ك': 'ک', 'ة': 'ه'})
_CONTROL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')


def has_unsafe_control(value):
    return bool(_CONTROL.search(value)) or any(unicodedata.category(c) == 'Cs' for c in value)


def search_key(value):
    """Lookup key only: NFKC, Arabic→Persian letters, ASCII digits, no marks/format characters."""
    if not value:
        return ''
    text = unicodedata.normalize('NFKC', value).translate(_DIGITS).translate(_CHAR_MAP).casefold()
    text = text.replace('\u200c', ' ').replace('\u200d', ' ')
    text = ''.join(c for c in text if unicodedata.category(c) not in ('Mn', 'Me', 'Cf'))
    return re.sub(r'\s+', ' ', text).strip()


def has_persian_letters(value):
    return bool(re.search(r'[\u0600-\u06FF]', value or ''))

"""Normalize only for lookup; display values are retained unchanged."""
import re
import unicodedata

_TRANSLATION = str.maketrans('يىك٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹', 'ییک01234567890123456789')
# Persian/Arabic spelling variants that must look up identically: teh
# marbuta and heh-with-yeh variants are written as heh in Persian text, and
# the Arabic tatweel (kashida) is purely presentational.
_VARIANT_TRANSLATION = str.maketrans({'ة': 'ه', 'ۀ': 'ه', 'ة': 'ه'})

def normalize_search(value):
    text = unicodedata.normalize('NFKC', value or '').translate(_TRANSLATION).translate(_VARIANT_TRANSLATION).casefold()
    text = text.replace('\u200c', ' ').replace('\u200d', ' ').replace('\u0640', '')
    text = ''.join(ch for ch in text if unicodedata.category(ch) not in ('Mn', 'Me', 'Cf'))
    return re.sub(r'\s+', ' ', text).strip()

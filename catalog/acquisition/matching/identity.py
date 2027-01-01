"""Identity classification. Only exact rules decide; fuzzy similarity produces suggestions for review.

Outcomes never merge, replace or update an existing product record.
"""
import difflib
from enum import Enum

from ..normalization.irc import irc_key
from ..normalization.text import search_key

PACKAGE_FIELDS = ('manufacturer', 'strength', 'dosage_form', 'route', 'package_description', 'package_quantity')
FUZZY_SUGGESTION_THRESHOLD = 0.90  # suggestion ranking only; never a merge decision


class IdentityOutcome(str, Enum):
    NEW = 'new'                                  # no existing record with this IRC or exact identity
    EXACT_DUPLICATE = 'exact_duplicate'          # same IRC and identical identity fields: no new candidate
    IDENTITY_CONFLICT = 'identity_conflict'      # same IRC but a different manufacturer, strength, form, route or package
    AMBIGUOUS = 'ambiguous'                      # more than one existing record shares the exact identity
    POTENTIAL_DUPLICATE = 'potential_duplicate'  # fuzzy name suggestion only: manual review, no merge


def _identity(record):
    return tuple(search_key(record.get(f, '')) for f in PACKAGE_FIELDS)


def classify(candidate, existing):
    """Compare one candidate against existing records.

    ``candidate`` and each item in ``existing`` are dicts with the product fields
    (``irc``, ``name_fa``, ``manufacturer``, ``strength``, ``dosage_form``, ``route``,
    ``package_description`` and optional ``package_quantity``).
    Returns ``(outcome, matched_records, suggestions)``.
    """
    key = irc_key(candidate.get('irc', ''))
    same_irc = [e for e in existing if key and irc_key(e.get('irc', '')) == key]
    if same_irc:
        exact = [e for e in same_irc if _identity(e) == _identity(candidate)]
        if len(exact) == 1:
            return IdentityOutcome.EXACT_DUPLICATE, exact, []
        if len(exact) > 1:
            return IdentityOutcome.AMBIGUOUS, exact, []
        return IdentityOutcome.IDENTITY_CONFLICT, same_irc, []
    # Fuzzy similarity only matters when no IRC establishes identity. With an IRC and no
    # exact IRC match, the presentation is new: a different strength or form is a different product.
    if key:
        return IdentityOutcome.NEW, [], []
    cand_name = search_key(candidate.get('name_fa', ''))
    suggestions = []
    for e in existing:
        ratio = difflib.SequenceMatcher(None, cand_name, search_key(e.get('name_fa', ''))).ratio() if cand_name else 0
        if ratio >= FUZZY_SUGGESTION_THRESHOLD:
            suggestions.append({'record': e, 'similarity': round(ratio, 3)})
    if suggestions:
        return IdentityOutcome.POTENTIAL_DUPLICATE, [], suggestions
    return IdentityOutcome.NEW, [], []

"""Duplicate detection for manual catalog entry (AI-02).

Detection is advisory evidence for the owner: an exact IRC or exact package
identity match is reported, never silently merged or overwritten. A human
decides whether to proceed, and that decision is recorded in edit history.
"""
from .models import ProductPresentation
from .normalization import normalize_search

MAX_DUPLICATE_CANDIDATES = 50

# Fields that together identify one exact sellable package.
IDENTITY_FIELDS = ('name_fa', 'manufacturer', 'strength', 'dosage_form', 'package_description')


def _normalized(values, field):
    value = values.get(field, '')
    return normalize_search(value if isinstance(value, str) else '')


def find_duplicates(values, *, exclude_pk=None):
    """Return bounded duplicate evidence for prospective field ``values``.

    Each item is ``{'presentation': ..., 'kind': ..., 'fields': (...)}`` where
    kind is ``irc`` (same normalized IRC), ``identity`` (same normalized
    name/manufacturer/strength/form/package) or ``possible`` (same normalized
    name and manufacturer but a differing package identity).
    """
    irc = _normalized(values, 'irc')
    name = _normalized(values, 'name_fa')
    if not irc and not name:
        return []
    base = ProductPresentation.objects.defer('search_text').order_by('pk')
    if exclude_pk is not None:
        base = base.exclude(pk=exclude_pk)
    # Exact IRC matches are the primary identifier, so they take candidate
    # slots first; name-substring candidates fill only the remaining bound.
    # One combined pk-ordered scan could let 50 earlier records that merely
    # contain the name crowd an exact-IRC record out of the bound entirely.
    found = []
    if irc:
        found = list(base.filter(irc_normalized=irc)[:MAX_DUPLICATE_CANDIDATES])
    if name and len(found) < MAX_DUPLICATE_CANDIDATES:
        remaining = MAX_DUPLICATE_CANDIDATES - len(found)
        name_base = base.exclude(pk__in=[candidate.pk for candidate in found]) if found else base
        found = sorted(found + list(name_base.filter(search_text__contains=name)[:remaining]),
                       key=lambda candidate: candidate.pk)
    candidates = found
    manufacturer = _normalized(values, 'manufacturer')
    results = []
    for candidate in candidates:
        if irc and candidate.irc_normalized == irc:
            results.append({'presentation': candidate, 'kind': 'irc', 'fields': ('irc',)})
            continue
        if not name or normalize_search(candidate.name_fa) != name:
            continue
        if manufacturer and normalize_search(candidate.manufacturer) != manufacturer:
            continue
        differing = tuple(field for field in IDENTITY_FIELDS[1:]
                          if _normalized(values, field) != normalize_search(getattr(candidate, field)))
        if not differing:
            results.append({'presentation': candidate, 'kind': 'identity', 'fields': IDENTITY_FIELDS})
        else:
            results.append({'presentation': candidate, 'kind': 'possible', 'fields': differing})
    return results


def blocking_duplicates(values, *, exclude_pk=None):
    """Duplicates that require explicit owner acknowledgement: exact IRC/identity."""
    return [item for item in find_duplicates(values, exclude_pk=exclude_pk) if item['kind'] in ('irc', 'identity')]

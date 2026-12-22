"""Pure comparison rules: which differences matter, and when a delivery is not trustworthy.

Severity and confidence are rule labels documented in docs/SOURCE_INTELLIGENCE.md.
Confidence describes how direct the evidence is, not whether the source is right.
"""
from .parsing import comparable, comparable_status

# Provisional safety limits. Crossing one only holds a check for a person; none of
# them was derived from observed Iranian source data, because none is available yet.
MAX_REJECTED_RATIO = 0.05
MAX_DROP_RATIO = 0.20
MAX_CHANGE_RATIO = 0.30
MIN_ROWS_FOR_RATIO = 5
# One absence can be a publishing glitch; two complete deliveries must agree.
REMOVAL_CONFIRMATIONS = 2

GROUPS = (
    ('registration_changed', ('irc',), 'high'),
    ('brand_changed', ('name_fa', 'name_en', 'brand'), 'medium'),
    ('manufacturer_changed', ('manufacturer', 'license_holder'), 'medium'),
    ('details_changed', ('dosage_form', 'strength', 'package'), 'medium'),
)
SUGGESTED_ACTIONS = {
    'baseline': 'review_unmatched', 'new_entry': 'consider_manual_entry',
    'registration_changed': 'verify_identifier', 'brand_changed': 'verify_record', 'manufacturer_changed': 'verify_record',
    'details_changed': 'verify_record', 'status_changed': 'verify_status', 'removed': 'verify_status',
    'reappeared': 'verify_status', 'catalog_conflict': 'verify_record', 'duplicate_key': 'ask_source',
    'schema_changed': 'review_mapping', 'check_failed': 'retry_or_contact', 'check_held': 'decide_held',
    'access_blocked': 'renew_access',
}


def field_changes(before, after):
    """Yield ``(kind, severity, confidence, {field: [before, after]})`` for meaningful differences.

    Only fields both observations mapped are compared, and a status only when the
    source's own wording changed: editing our mapping is not a source change.
    """
    for kind, names, severity in GROUPS:
        changed = {name: [before.get(name, ''), after.get(name, '')] for name in names
                   if name in before and name in after and comparable(before[name]) != comparable(after[name])}
        if changed:
            # A value that merely disappeared may be an incomplete delivery.
            emptied = all(not comparable(pair[1]) for pair in changed.values())
            yield kind, severity, 'low' if emptied else 'high', changed
    if ('status' in before and 'status' in after and comparable_status(before) != comparable_status(after)
            and comparable(before.get('status_raw', '')) != comparable(after.get('status_raw', ''))):
        new = after.get('status', '')
        severity = 'high' if new in ('suspended', 'withdrawn') else 'medium'
        confidence = 'high' if new in ('active', 'suspended', 'withdrawn') else 'low'
        yield 'status_changed', severity, confidence, {
            'status': [before.get('status', ''), new],
            'status_raw': [before.get('status_raw', ''), after.get('status_raw', '')]}


def identity_key(fields):
    """Attributes that link an old and a new entry when the source changes its own key."""
    name = comparable(fields.get('name_fa', '')) or comparable(fields.get('name_en', ''))
    rest = tuple(comparable(fields.get(key, '')) for key in ('manufacturer', 'strength', 'dosage_form', 'package'))
    return (name, *rest) if name and all(rest[:3]) else None


def hold_reason(*, rows, rejected, present, missing, new, changed, full):
    """A code when the delivery looks wrong as a whole, otherwise an empty string."""
    total = rows + rejected
    if rejected and rejected / total > MAX_REJECTED_RATIO:
        return 'too_many_rejected_rows'
    if present < MIN_ROWS_FOR_RATIO:
        return ''
    if full and missing >= MIN_ROWS_FOR_RATIO and missing / present > MAX_DROP_RATIO:
        return 'unexpected_drop'
    if new + changed >= MIN_ROWS_FOR_RATIO and (new + changed) / present > MAX_CHANGE_RATIO:
        return 'mass_change'
    return ''

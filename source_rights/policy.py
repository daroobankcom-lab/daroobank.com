"""Default-deny policy for external sources.

Five things are kept apart on purpose and are never inferred from one another:

1. the source exists (a registry entry, nothing more);
2. the source is technically accessible (an observation; it grants nothing);
3. collection is legally permitted (an explicit grant for the ``collect`` action);
4. storage, transformation, caching, display and redistribution are permitted
   (each its own action in a grant);
5. the source is authorized for a defined DarooBank use case (a grant that names
   use cases, a validity window, an authority and a documented decision).

Everything is DENY unless a grant explicitly permits the exact action, for the
exact use case, on the exact day the check runs. Robots.txt, terms that were
"checked", reachability, attribution, an informal statement, or a registry
entry are never grants. The module performs no network I/O and no database
access; it is a pure decision function over plain data.

This is a technical control. It does not decide legal questions and does not
constitute legal clearance or clinical approval.
"""
from dataclasses import dataclass, field
from datetime import date
import re

# Actions are separate; a grant names the exact set it permits.
ACTIONS = frozenset({
    'collect',        # fetch or copy from the source
    'store',          # persist source content
    'transform',      # normalize, derive or translate source content
    'cache',          # keep a temporary copy
    'display',        # show source-derived content to a user
    'redistribute',   # publish or license onward
})

# Use cases a grant may name. Free text is refused so grants stay auditable.
USE_CASES = frozenset({
    'internal_reference_research',   # reading for product research, nothing published
    'internal_price_reference',      # price reference shown to staff only
    'public_price_display',          # future public price display (needs AI-05 approval too)
    'clinical_evidence_input',       # evidence for AI-03 review (never auto-approval)
})

# Who may record a decision. A chat message, a verbal statement or an unnamed
# note is not in this set.
DECISION_AUTHORITIES = frozenset({'owner', 'legal_counsel_written'})

DECISION_KINDS = frozenset({'allow', 'withdraw'})

_SHA256 = re.compile(r'^[0-9a-f]{64}$')


@dataclass(frozen=True)
class Grant:
    """One documented decision about one source. Append-only; withdrawal is a new record."""
    source_id: str
    decision: str                    # 'allow' or 'withdraw'
    actions: frozenset = frozenset()
    use_cases: frozenset = frozenset()
    starts_on: date | None = None
    expires_on: date | None = None
    decided_by: str = ''             # a named person or role account
    authority: str = ''              # one of DECISION_AUTHORITIES
    decision_ref: str = ''           # identifier of the written decision record
    evidence_sha256: str = ''        # hash of the stored evidence (terms, letter, licence)
    legal_review_ref: str = ''       # required when the source says legal review is required
    attribution_text: str = ''       # required when the source requires attribution

    def __post_init__(self):
        object.__setattr__(self, 'actions', frozenset(self.actions))
        object.__setattr__(self, 'use_cases', frozenset(self.use_cases))


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str


def _valid_grant(grant, source, today):
    """Return a refusal reason for a single grant, or None when it is structurally usable."""
    if grant.decision not in DECISION_KINDS:
        return 'unknown_decision_kind'
    if grant.source_id != source.id:
        return 'grant_for_another_source'
    if not grant.decided_by.strip():
        return 'decision_has_no_named_decider'
    if grant.authority not in DECISION_AUTHORITIES:
        return 'decision_authority_not_documented'
    if not grant.decision_ref.strip():
        return 'decision_has_no_written_reference'
    if not _SHA256.match(grant.evidence_sha256):
        return 'evidence_hash_missing_or_invalid'
    if grant.starts_on is None or grant.expires_on is None:
        return 'validity_window_missing'
    if grant.starts_on > grant.expires_on:
        return 'validity_window_inverted'
    if not grant.actions <= ACTIONS:
        return 'unknown_action_in_grant'
    if not grant.use_cases <= USE_CASES:
        return 'unknown_use_case_in_grant'
    if source.legal_review_required and not grant.legal_review_ref.strip():
        return 'legal_review_not_recorded'
    if source.attribution_required and not grant.attribution_text.strip():
        return 'attribution_text_missing'
    return None


def decide(source, grants, action, use_case, today):
    """Decide whether one action for one use case is permitted today.

    ``source`` is a registry entry (see ``source_rights.registry``). ``grants`` is
    every recorded grant for that source, in the order recorded. The latest
    ``allow`` or ``withdraw`` record that applies to the requested action wins, so
    a later withdrawal disables an earlier allowance without deleting it.
    """
    if action not in ACTIONS:
        return Decision(False, 'unknown_action')
    if use_case not in USE_CASES:
        return Decision(False, 'unknown_use_case')
    if not isinstance(today, date):
        return Decision(False, 'today_not_a_date')

    relevant = [g for g in grants if g.source_id == source.id]
    if not relevant:
        return Decision(False, 'no_grant_recorded')

    # A malformed allowance or withdrawal fails closed even when it names some other
    # action. An unattributed withdrawal must not silently change a valid grant, so
    # withdrawals are attributed exactly like allowances.
    for grant in relevant:
        if grant.decision in DECISION_KINDS:
            refusal = _valid_grant(grant, source, today)
            if refusal:
                return Decision(False, refusal)

    # Walk newest-first: the first record that names this action decides it.
    for grant in reversed(relevant):
        if action not in grant.actions and grant.decision == 'allow':
            continue
        if grant.decision == 'withdraw':
            if action in grant.actions or not grant.actions:
                return Decision(False, 'authorization_withdrawn')
            continue
        refusal = _valid_grant(grant, source, today)
        if refusal:
            return Decision(False, refusal)
        if today < grant.starts_on:
            return Decision(False, 'authorization_not_started')
        if today > grant.expires_on:
            return Decision(False, 'authorization_expired')
        if use_case not in grant.use_cases:
            return Decision(False, 'use_case_not_granted')
        return Decision(True, 'explicit_grant_in_force')
    return Decision(False, 'action_not_granted')


def authorized_for_any_use(source, grants, today):
    """True only when some action and use case is currently granted. Used for reporting, never for gating."""
    return any(decide(source, grants, a, u, today).allowed for a in ACTIONS for u in USE_CASES)

"""Loader and validator for the external-source registry (``source_rights/registry.json``).

A registry entry records what is known about a source. It never grants anything:
``approved`` is not a field, and approval is derived from grants by
``source_rights.policy.decide``. Unknown keys and unknown enum values are refused so
that a typo cannot silently create a permission.
"""
import json
from dataclasses import dataclass, field
from pathlib import Path

REGISTRY_PATH = Path(__file__).with_name('registry.json')

PLANNED_ROLES = frozenset({'candidate_data_source', 'benchmark_only', 'terminology_only', 'context_only'})
TECHNICAL_STATUSES = frozenset({'unverified', 'unreachable_in_research', 'observed_reachable'})
LEGAL_BASIS = frozenset({'none_recorded'})

REQUIRED_KEYS = frozenset({
    'id', 'name', 'operator', 'official_url', 'terms_url', 'jurisdiction', 'data_categories',
    'planned_role', 'technical_status', 'legal_basis', 'legal_review_required',
    'attribution_required', 'collection_method_documented', 'evidence', 'unresolved_questions',
})
EVIDENCE_KEYS = frozenset({'date_checked', 'check_method', 'snapshot_sha256', 'clause'})


@dataclass(frozen=True)
class Source:
    id: str
    name: str
    operator: str
    official_url: str
    terms_url: str | None
    jurisdiction: str
    data_categories: tuple
    planned_role: str
    technical_status: str
    legal_basis: str
    legal_review_required: bool
    attribution_required: bool
    collection_method_documented: str
    evidence: dict
    unresolved_questions: tuple


def _fail(message):
    raise ValueError(f'source registry: {message}')


def _validate(entry):
    keys = set(entry)
    if keys != REQUIRED_KEYS:
        missing = sorted(REQUIRED_KEYS - keys)
        extra = sorted(keys - REQUIRED_KEYS)
        _fail(f"entry {entry.get('id', '?')!r} keys mismatch: missing={missing} extra={extra}")
    if entry['planned_role'] not in PLANNED_ROLES:
        _fail(f"{entry['id']}: unknown planned_role")
    if entry['technical_status'] not in TECHNICAL_STATUSES:
        _fail(f"{entry['id']}: unknown technical_status")
    if entry['legal_basis'] not in LEGAL_BASIS:
        _fail(f"{entry['id']}: unknown legal_basis")
    for flag in ('legal_review_required', 'attribution_required'):
        if not isinstance(entry[flag], bool):
            _fail(f"{entry['id']}: {flag} must be boolean")
    if set(entry['evidence']) != EVIDENCE_KEYS:
        _fail(f"{entry['id']}: evidence keys mismatch")
    if entry['evidence']['snapshot_sha256'] is not None and len(entry['evidence']['snapshot_sha256']) != 64:
        _fail(f"{entry['id']}: snapshot hash malformed")
    if not entry['unresolved_questions']:
        _fail(f"{entry['id']}: an unreviewed source must list its open questions")


def load(path=REGISTRY_PATH):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    if data.get('schema') != 'source_rights.registry.v1':
        _fail('unknown schema version')
    sources = []
    seen = set()
    for entry in data['sources']:
        _validate(entry)
        if entry['id'] in seen:
            _fail(f"duplicate id {entry['id']}")
        seen.add(entry['id'])
        sources.append(Source(
            id=entry['id'], name=entry['name'], operator=entry['operator'],
            official_url=entry['official_url'], terms_url=entry['terms_url'],
            jurisdiction=entry['jurisdiction'], data_categories=tuple(entry['data_categories']),
            planned_role=entry['planned_role'], technical_status=entry['technical_status'],
            legal_basis=entry['legal_basis'], legal_review_required=entry['legal_review_required'],
            attribution_required=entry['attribution_required'],
            collection_method_documented=entry['collection_method_documented'],
            evidence=dict(entry['evidence']), unresolved_questions=tuple(entry['unresolved_questions']),
        ))
    return {s.id: s for s in sources}

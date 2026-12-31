"""Clinical draft validation. Drafts are never clinically approved by this code.

Maximum outcome is CLINICAL_REVIEW_REQUIRED: AI-03 governance is the only path to review or publication.
"""
import re
from datetime import date
from urllib.parse import urlsplit

from ..normalization.text import has_unsafe_control
from ..validation.quality import Quality

JURISDICTIONS = frozenset({'IR', 'US', 'EU', 'UK', 'CA', 'AU', 'INT'})
EVIDENCE_TYPES = frozenset({'regulatory_label', 'national_guideline', 'systematic_review', 'randomised_trial',
                            'professional_guideline', 'pharmacology_review', 'other'})
AUDIENCES = frozenset({'patient', 'professional'})
# Patient text must not give individual treatment directions. Conservative pattern list; review still required.
PATIENT_DIRECTIVE = re.compile(
    r'(stop taking|start taking|double (your|the) dose|increase (your|the) dose|'
    r'قطع (کنید|مصرف)|شروع (کنید|مصرف)|دوز خود را (افزایش|دو برابر)|مصرف خود را افزایش)', re.IGNORECASE)


def _https(url):
    try:
        p = urlsplit(url)
    except ValueError:
        return False
    return p.scheme == 'https' and bool(p.netloc) and not p.username and not p.password and not has_unsafe_control(url)


def _iso(value):
    try:
        return date.fromisoformat(value) if value else None
    except (TypeError, ValueError):
        return 'invalid'


def validate_reference(ref):
    """Return a list of problems for one reference. Empty list means structurally complete."""
    problems = []
    for field in ('id', 'title', 'organisation', 'url', 'location', 'jurisdiction', 'evidence_type', 'accessed_on'):
        if not str(ref.get(field, '')).strip():
            problems.append(f'reference missing {field}')
    if ref.get('url') and not _https(ref['url']):
        problems.append('reference URL is not a plain HTTPS URL')
    if ref.get('jurisdiction') and ref['jurisdiction'] not in JURISDICTIONS:
        problems.append('unknown jurisdiction')
    if ref.get('evidence_type') and ref['evidence_type'] not in EVIDENCE_TYPES:
        problems.append('unknown evidence type')
    if _iso(ref.get('accessed_on')) in (None, 'invalid'):
        problems.append('access date missing or invalid')
    if ref.get('published_on') and _iso(ref['published_on']) == 'invalid':
        problems.append('publication date invalid')
    if not ref.get('verified_resolves', False):
        problems.append('citation not verified to resolve (unverified citation)')
    if ref.get('identifier') is not None and not str(ref['identifier']).strip():
        problems.append('identifier present but empty')
    return problems


def validate_draft(draft):
    """Validate a structured draft. Returns (quality, problems, review_flags)."""
    problems, flags = [], []
    refs = {r.get('id'): r for r in draft.get('references', [])}
    if draft.get('audience') not in AUDIENCES:
        return Quality.REJECTED, ['unknown audience'], []
    for ref in refs.values():
        problems += [f"{ref.get('id')}: {p}" for p in validate_reference(ref)]
    for sec in draft.get('sections', []):
        sid = sec.get('section_id', '?')
        if sec.get('audience') != draft.get('audience'):
            return Quality.REJECTED, [f'{sid}: section audience differs from draft audience'], []
        if not sec.get('statements'):
            continue
        for st in sec['statements']:
            text = st.get('text', '')
            if has_unsafe_control(text):
                return Quality.REJECTED, [f'{sid}: control characters in statement'], []
            cited = st.get('reference_ids', [])
            if not cited:
                problems.append(f'{sid}: unsupported statement (no reference)')
                continue
            unknown = [c for c in cited if c not in refs]
            if unknown:
                problems.append(f'{sid}: statement cites unknown reference ids')
            if st.get('conflicting_reference_ids'):
                flags.append(f'{sid}: conflicting references require adjudication')
            if st.get('claim_kind') == 'iran_approved_indication':
                if not any(refs.get(c, {}).get('jurisdiction') == 'IR' for c in cited):
                    flags.append(f'{sid}: Iranian approval claimed without an IR-jurisdiction source')
            if draft.get('audience') == 'patient' and PATIENT_DIRECTIVE.search(text):
                flags.append(f'{sid}: patient text contains an individual treatment directive')
            if st.get('off_label'):
                flags.append(f'{sid}: off-label use must be labelled and reviewed')
    if problems:
        return Quality.INCOMPLETE, problems, flags
    # Even a complete, cited draft is only ready for independent clinical review.
    return Quality.CLINICAL_REVIEW_REQUIRED, [], flags

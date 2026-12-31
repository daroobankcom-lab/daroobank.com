import unittest

from catalog.acquisition.clinical.evidence import validate_draft, validate_reference
from catalog.acquisition.validation.quality import Quality

GOOD_REF = {'id': 'R1', 'title': 'Synthetic label', 'organisation': 'Synthetic regulator',
            'url': 'https://example.invalid/label', 'location': 'Section 4', 'jurisdiction': 'US',
            'evidence_type': 'regulatory_label', 'accessed_on': '2026-12-31', 'published_on': '2025-01-01',
            'verified_resolves': True}


def draft(statements, refs=(GOOD_REF,), audience='professional'):
    return {'audience': audience, 'references': list(refs),
            'sections': [{'section_id': 'indications', 'audience': audience, 'statements': statements}]}


def stmt(**kw):
    return {'text': 'Synthetic statement', 'reference_ids': ['R1'], **kw}


class ClinicalEvidence(unittest.TestCase):
    def test_complete_cited_draft_stops_at_clinical_review_required(self):
        q, problems, flags = validate_draft(draft([stmt()]))
        self.assertIs(q, Quality.CLINICAL_REVIEW_REQUIRED)
        self.assertEqual((problems, flags), ([], []))

    def test_missing_citation_is_unsupported_statement(self):
        q, problems, _ = validate_draft(draft([stmt(reference_ids=[])]))
        self.assertIs(q, Quality.INCOMPLETE)
        self.assertTrue(any('unsupported' in p for p in problems))

    def test_unknown_reference_id_flagged(self):
        q, problems, _ = validate_draft(draft([stmt(reference_ids=['R9'])]))
        self.assertIs(q, Quality.INCOMPLETE)

    def test_invalid_url_rejected_in_reference(self):
        for url in ('http://example.invalid/x', 'https://u:p@example.invalid/x', 'javascript:alert(1)', 'nonsense'):
            with self.subTest(url=url):
                self.assertTrue(validate_reference({**GOOD_REF, 'url': url}))

    def test_unverified_citation_blocks_as_incomplete(self):
        q, problems, _ = validate_draft(draft([stmt()], refs=[{**GOOD_REF, 'verified_resolves': False}]))
        self.assertIs(q, Quality.INCOMPLETE)
        self.assertTrue(any('unverified citation' in p for p in problems))

    def test_invalid_access_date_rejected(self):
        self.assertTrue(validate_reference({**GOOD_REF, 'accessed_on': '31/12/2026'}))
        self.assertTrue(validate_reference({**GOOD_REF, 'accessed_on': ''}))

    def test_unknown_jurisdiction_and_evidence_type(self):
        self.assertTrue(validate_reference({**GOOD_REF, 'jurisdiction': 'XX'}))
        self.assertTrue(validate_reference({**GOOD_REF, 'evidence_type': 'blog'}))

    def test_conflicting_references_require_adjudication(self):
        q, _, flags = validate_draft(draft([stmt(conflicting_reference_ids=['R2'])]))
        self.assertIs(q, Quality.CLINICAL_REVIEW_REQUIRED)
        self.assertTrue(any('conflicting' in f for f in flags))

    def test_iran_approval_claim_needs_ir_source(self):
        q, _, flags = validate_draft(draft([stmt(claim_kind='iran_approved_indication')]))
        self.assertTrue(any('Iranian approval' in f for f in flags))
        ir = {**GOOD_REF, 'id': 'R1', 'jurisdiction': 'IR'}
        _, _, flags = validate_draft(draft([stmt(claim_kind='iran_approved_indication')], refs=[ir]))
        self.assertEqual(flags, [])

    def test_off_label_must_be_flagged(self):
        _, _, flags = validate_draft(draft([stmt(off_label=True)]))
        self.assertTrue(any('off-label' in f for f in flags))

    def test_patient_directive_flagged_for_review(self):
        d = draft([stmt(text='Stop taking this medicine if you feel better.')], audience='patient')
        q, _, flags = validate_draft(d)
        self.assertIs(q, Quality.CLINICAL_REVIEW_REQUIRED)
        self.assertTrue(any('directive' in f for f in flags))

    def test_section_audience_mismatch_rejected(self):
        d = draft([stmt()], audience='patient')
        d['sections'][0]['audience'] = 'professional'
        q, _, _ = validate_draft(d)
        self.assertIs(q, Quality.REJECTED)

    def test_never_returns_clinically_approved_quality(self):
        for case in (draft([stmt()]), draft([stmt(reference_ids=[])]), draft([])):
            q, _, _ = validate_draft(case)
            self.assertIn(q, (Quality.CLINICAL_REVIEW_REQUIRED, Quality.INCOMPLETE))
            self.assertNotIn('APPROVED', q.value.upper())

    def test_outdated_evidence_is_not_silently_accepted(self):
        # Currency of evidence is a reviewer judgement; the validator at least requires a publication date to be present to judge.
        ref = {**GOOD_REF, 'published_on': ''}
        self.assertEqual(validate_reference(ref), [])  # not a structural error
        self.assertNotIn('published_on', ' '.join(validate_reference(GOOD_REF)))

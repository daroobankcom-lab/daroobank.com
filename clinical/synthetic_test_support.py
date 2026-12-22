"""Synthetic qualification for tests and the restore drill; never import from application code."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.utils import timezone

from .models import ClinicalReviewerQualification
from .qualifications import latest_entry, record_qualification


def qualify_reviewer(reviewer, *, profession=ClinicalReviewerQualification.PHARMACIST, days=365):
    """Grant through the real service, recorded by a separate synthetic manager account."""
    manager, created = get_user_model().objects.get_or_create(
        username='synthetic-qualification-manager', defaults={'is_staff': True})
    if created:
        manager.set_unusable_password()
        manager.save(update_fields=['password'])
        manager.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='clinical', codename__in=['view_clinicaldraft', 'manage_clinicalqualification']))
        manager = get_user_model().objects.get(pk=manager.pk)
    latest = latest_entry(reviewer.pk)
    return record_qualification(
        actor=manager, reviewer_id=reviewer.pk, profession=profession,
        decision=ClinicalReviewerQualification.RECOGNIZED, basis='بررسی ساختگی صلاحیت فقط برای آزمون.',
        valid_until=timezone.localdate() + timedelta(days=days), expected_entry_id=latest.pk if latest else 0)


SYNTHETIC_REFERENCE = {
    'reference_title': 'منبع ساختگی گزاره', 'reference_url': 'https://example.org/synthetic-statement',
    'reference_location': 'بخش ۴، جدول ۲', 'reference_author': '', 'reference_version': '',
    'reference_published_on': None, 'reference_accessed_on': None, 'relation': 'supports',
}


def statement_payload(**overrides):
    return {'section': 'warning', 'evidence_status': 'verified_finding', 'body': 'متن ساختگی گزاره هشدار.',
            'population': '', 'counterpart': '', 'ai_assisted': False, **overrides}


def make_statement(author, draft, *, citation=None, **overrides):
    """Append one statement, and one citation unless the statement is a gap or `citation` is False."""
    from .evidence import evidence_state
    from .statements import GAPS, add_citation, add_statement
    data = statement_payload(**overrides)
    statement, _created = add_statement(
        actor=author, draft_id=draft.pk, data=data, expected_draft_hash=draft.payload_sha256,
        expected_evidence_hash=evidence_state(draft)['fingerprint'])
    if citation is False or (citation is None and data['evidence_status'] in GAPS):
        return statement, None
    source, _created = add_citation(
        actor=author, statement_id=statement.pk, data={**SYNTHETIC_REFERENCE, **(citation or {})},
        expected_statement_hash=statement.payload_sha256,
        expected_evidence_hash=evidence_state(draft)['fingerprint'])
    return statement, source


def check_citation(reviewer, citation, outcome='confirmed'):
    from .statements import record_citation_check
    latest = citation.checks.first()
    return record_citation_check(
        actor=reviewer, citation_id=citation.pk, outcome=outcome, note='بررسی ساختگی منبع برای آزمون.',
        expected_citation_hash=citation.payload_sha256, expected_check_id=latest.pk if latest else 0)

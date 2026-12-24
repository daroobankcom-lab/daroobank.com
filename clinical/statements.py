"""Typed clinical statements, their citations and independent source checks.

A statement is either a claim or an explicit gap. Claims need text and a supporting citation that a
qualified reviewer opened and confirmed; gaps carry no text, so an unknown can never read as safe.
Nothing here fetches a source or judges medical correctness: it records who asserted and who checked.
"""
import hashlib
import json
from datetime import date, datetime

from django.core.exceptions import PermissionDenied
from django.db.models import Exists, OuterRef

from catalog.normalization import normalize_search
from daroobank.account_checks import current_accounts
from daroobank.actor_recheck import recheck_actor
from daroobank.validation import has_control_or_surrogate, has_forbidden_multiline_control, valid_review_reason
from daroobank.write_conflict_boundary import write_conflict_boundary

from .draft_reads import bounded_draft_own_text, materialize_draft_own_text
from .evidence import ASSERTION_FIELDS, evidence_state, reference_data, serialize, validate_reference
from .models import (ClinicalCitationCheck, ClinicalDraft, ClinicalPublication, ClinicalStatement,
                     ClinicalStatementCitation)
from .qualifications import current_qualification, hold_entries, is_recognition_of, require_qualification
from .services import (ADD, HASH, MAX_PK, REVIEW, VIEW, DraftConflict, DraftError, _valid_draft_for_update,
                       require_staff)

STATEMENT_FIELDS = ('section', 'evidence_status', 'body', 'population', 'counterpart', 'ai_assisted')
MAX_STATEMENTS = 24
MAX_CITATIONS_PER_STATEMENT = 4
MAX_BODY_LENGTH = 1000
MAX_LINEAGE = 50
MAX_LABEL_LENGTH = 200
# Same transfer threshold the staff review pages apply to a stored snapshot.
MAX_FROZEN_JSON_LENGTH = 65_536
SECTIONS = dict(ClinicalStatement.SECTIONS)
STATUSES = dict(ClinicalStatement.EVIDENCE_STATUSES)
OUTCOMES = dict(ClinicalCitationCheck.OUTCOMES)
GAPS = frozenset({ClinicalStatement.NOT_ASSESSED, ClinicalStatement.UNKNOWN})
CLAIMS = frozenset({ClinicalStatement.VERIFIED_FINDING, ClinicalStatement.VERIFIED_NEGATIVE})
DOSAGE_STATUSES = GAPS | {ClinicalStatement.VERIFIED_FINDING}
POPULATION_REQUIRED = frozenset({ClinicalStatement.DOSAGE, ClinicalStatement.SPECIAL_POPULATION})

SECTION_LABELS_FA = {
    ClinicalStatement.INDICATION: 'موارد مصرف',
    ClinicalStatement.CONTRAINDICATION: 'موارد منع مصرف',
    ClinicalStatement.WARNING: 'هشدارها و احتیاط‌ها',
    ClinicalStatement.ADVERSE_EFFECT: 'عوارض جانبی',
    ClinicalStatement.INTERACTION: 'تداخل‌ها',
    ClinicalStatement.DOSAGE: 'مقدار مصرف',
    ClinicalStatement.SPECIAL_POPULATION: 'گروه‌های خاص',
}
STATUS_LABELS_FA = {
    ClinicalStatement.NOT_ASSESSED: 'ارزیابی‌نشده',
    ClinicalStatement.UNKNOWN: 'نامشخص',
    ClinicalStatement.INCOMPLETE_EVIDENCE: 'شواهد ناکافی',
    ClinicalStatement.VERIFIED_FINDING: 'یافته مستند با منبع بررسی‌شده',
    ClinicalStatement.VERIFIED_NEGATIVE: 'یافته منفی مستند با منبع بررسی‌شده',
}
STATUS_NOTICES_FA = {
    ClinicalStatement.NOT_ASSESSED: 'این مورد هنوز ارزیابی نشده است؛ نبود اطلاعات به معنی ایمن بودن نیست.',
    ClinicalStatement.UNKNOWN: 'پاسخ این مورد در منابع بررسی‌شده مشخص نیست؛ نامشخص بودن به معنی ایمن بودن نیست.',
    ClinicalStatement.INCOMPLETE_EVIDENCE: 'شواهد برای نتیجه‌گیری کافی نیست؛ این متن را یافته قطعی تلقی نکنید.',
    ClinicalStatement.VERIFIED_FINDING: 'این یافته فقط در محدوده و گروه ذکرشده، با منبع بررسی‌شده ثبت شده است.',
    ClinicalStatement.VERIFIED_NEGATIVE: 'این یافته منفی فقط در محدوده و گروه ذکرشده معتبر است و قابل تعمیم نیست.',
}
OUTCOME_LABELS_FA = {
    ClinicalCitationCheck.CONFIRMED: 'منبع باز و رابطه در محل ذکرشده تأیید شد',
    ClinicalCitationCheck.MISMATCH: 'منبع باز شد اما محل یا رابطه ذکرشده درست نیست',
    ClinicalCitationCheck.INACCESSIBLE: 'منبع در دسترس نبود',
}
UNSECTIONED_NOTICE_FA = ('این مطلب بخش‌های جداگانه برای موارد مصرف، منع مصرف، هشدارها، عوارض جانبی، تداخل‌ها، مقدار مصرف و '
                         'گروه‌های خاص ندارد؛ نبود این بخش‌ها به معنی ایمن بودن نیست.')
MISSING_SECTION_NOTICE_FA = 'برای این بخش اطلاعاتی ثبت نشده است؛ نبود اطلاعات به معنی ایمن بودن نیست.'


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(',', ':')).encode('utf-8')).hexdigest()


def _id(value):
    return type(value) is int and 1 <= value <= MAX_PK


def _hash(value):
    return isinstance(value, str) and bool(HASH.fullmatch(value))


def _text(value, limit, *, multiline=False):
    return (isinstance(value, str) and value == value.strip() and len(value) <= limit
            and not (has_forbidden_multiline_control(value) if multiline else has_control_or_surrogate(value))
            and (not value or bool(normalize_search(value))))


def validate_statement(data):
    if not isinstance(data, dict) or set(data) != set(STATEMENT_FIELDS):
        raise DraftError('ساختار گزاره معتبر نیست.')
    section, status = data['section'], data['evidence_status']
    if not isinstance(section, str) or section not in SECTIONS:
        raise DraftError('بخش بالینی معتبر نیست.')
    if not isinstance(status, str) or status not in STATUSES:
        raise DraftError('وضعیت شواهد معتبر نیست.')
    if (type(data['ai_assisted']) is not bool or not _text(data['body'], MAX_BODY_LENGTH, multiline=True)
            or not _text(data['population'], MAX_LABEL_LENGTH) or not _text(data['counterpart'], MAX_LABEL_LENGTH)):
        raise DraftError('متن یا مشخصات گزاره معتبر نیست.')
    if status in GAPS and data['body']:
        raise DraftError('برای وضعیت «ارزیابی‌نشده» یا «نامشخص» متن بالینی مجاز نیست.')
    if status not in GAPS and not data['body']:
        raise DraftError('برای این وضعیت شواهد، متن گزاره الزامی است.')
    if section == ClinicalStatement.DOSAGE and status not in DOSAGE_STATUSES:
        raise DraftError('مقدار مصرف فقط به‌صورت یافته مستند یا بدون متن (ارزیابی‌نشده یا نامشخص) ثبت می‌شود.')
    if (section == ClinicalStatement.INTERACTION) != bool(data['counterpart']):
        raise DraftError('طرف مقابل تداخل فقط و همیشه برای بخش تداخل‌ها الزامی است.')
    if section in POPULATION_REQUIRED and not data['population']:
        raise DraftError('برای مقدار مصرف و گروه‌های خاص، گروه بیماران باید مشخص باشد.')


def statement_data(item):
    return {key: getattr(item, key) for key in STATEMENT_FIELDS}


def statement_fingerprint(data, draft_id, draft_hash):
    return digest({'draft_id': draft_id, 'draft_payload_sha256': draft_hash, 'statement': data})


def citation_fingerprint(data, statement_id, statement_hash):
    return digest({'statement_id': statement_id, 'statement_payload_sha256': statement_hash,
                   'reference': serialize(data)})


def check_fingerprint(check):
    return digest({'citation_id': check.citation_id, 'citation_payload_sha256': check.citation_payload_sha256,
                   'outcome': check.outcome, 'note': check.note, 'qualification_id': check.qualification_id,
                   'checked_by_id': check.checked_by_id})


def valid_statement(item, draft):
    try:
        data = statement_data(item)
        validate_statement(data)
        return (item.draft_id == draft.pk and item.draft_payload_sha256 == draft.payload_sha256
                and _id(item.recorded_by_id) and _hash(item.payload_sha256)
                and statement_fingerprint(data, draft.pk, draft.payload_sha256) == item.payload_sha256)
    except (DraftError, TypeError, ValueError, AttributeError):
        return False


def valid_citation(item, statement):
    try:
        data = reference_data(item)
        validate_reference(data)
        return (item.statement_id == statement.pk and item.statement_payload_sha256 == statement.payload_sha256
                and _id(item.recorded_by_id) and _hash(item.payload_sha256)
                and citation_fingerprint(data, statement.pk, statement.payload_sha256) == item.payload_sha256)
    except (DraftError, TypeError, ValueError, AttributeError):
        return False


def valid_check(check, citation):
    return (check.citation_id == citation.pk and check.citation_payload_sha256 == citation.payload_sha256
            and check.outcome in OUTCOMES and valid_review_reason(check.note) and check.note == check.note.strip()
            and _id(check.checked_by_id) and _id(check.qualification_id) and _hash(check.check_sha256)
            and is_recognition_of(check.qualification, check.checked_by_id)
            and check_fingerprint(check) == check.check_sha256)


def lineage_contributor_ids(draft):
    """Everyone who wrote an earlier version or its statements; None when the chain is too long to check.

    Carried statements are re-recorded by whoever revises, so without this the person who first wrote
    a claim could come back as its independent reviewer.
    """
    ancestors, authors, parent_id = [], set(), draft.parent_id
    while parent_id is not None:
        if len(ancestors) == MAX_LINEAGE:
            return None
        ancestors.append(parent_id)
        parent_id, author_id = (ClinicalDraft.objects.using(draft._state.db).filter(pk=parent_id)
                                .values_list('parent_id', 'author_id').get())
        authors.add(author_id)
    if not ancestors:
        return authors
    rows = ClinicalStatement.objects.using(draft._state.db).filter(draft_id__in=ancestors)
    return (authors | set(rows.values_list('recorded_by_id', flat=True))
            | set(rows.filter(citations__isnull=False).values_list('citations__recorded_by_id', flat=True)))


def statement_state(draft, *, lock=False):
    """Load one draft's statements with citations and newest checks, bounded and integrity-checked.

    One query when the draft has no statements. Writers already hold the draft row lock, then lock
    existing statements and citations in PK order, as `evidence_state` does for references.
    """
    queryset = draft.statements.order_by('pk')
    if lock:
        queryset = queryset.select_for_update()
    items = list(queryset[:MAX_STATEMENTS + 1])
    if not items:
        return {'status': 'available', 'items': [], 'entries': [], 'compact': [], 'contributor_ids': set()}
    if len(items) > MAX_STATEMENTS:
        return {'status': 'over_limit'}
    limit = MAX_STATEMENTS * MAX_CITATIONS_PER_STATEMENT
    citations = ClinicalStatementCitation.objects.filter(statement_id__in=[item.pk for item in items]).order_by('pk')
    if lock:
        citations = citations.select_for_update()
    citations = list(citations[:limit + 1])
    if len(citations) > limit:
        return {'status': 'over_limit'}
    checks = {check.citation_id: check for check in ClinicalCitationCheck.objects
              .filter(citation_id__in=[item.pk for item in citations]).select_related('qualification')
              .annotate(earlier_mismatch=Exists(ClinicalCitationCheck.objects.filter(
                  citation_id=OuterRef('citation_id'), pk__lt=OuterRef('pk'),
                  outcome=ClinicalCitationCheck.MISMATCH)))
              .order_by('citation_id', '-pk').distinct('citation_id')} if citations else {}
    by_statement = {item.pk: item for item in items}
    for item in items:
        item.loaded_citations = []
    for citation in citations:
        citation.latest_check = checks.get(citation.pk)
        by_statement[citation.statement_id].loaded_citations.append(citation)
    for item in items:
        if (not valid_statement(item, draft) or len(item.loaded_citations) > MAX_CITATIONS_PER_STATEMENT
                or any(not valid_citation(citation, item)
                       or (citation.latest_check is not None and not valid_check(citation.latest_check, citation))
                       for citation in item.loaded_citations)):
            return {'status': 'invalid'}
    contributors = {item.recorded_by_id for item in items} | {citation.recorded_by_id for citation in citations}
    people = contributors | {check.checked_by_id for check in checks.values()}
    earlier = lineage_contributor_ids(draft)
    if earlier is None:
        return {'status': 'over_limit'}
    accounts = current_accounts(people, using=draft._state.db)
    if set(accounts) != people:
        return {'status': 'invalid'}
    for item in items:
        item.display_recorder = accounts[item.recorded_by_id]
        item.section_label = SECTION_LABELS_FA[item.section]
        item.status_label = STATUS_LABELS_FA[item.evidence_status]
        for citation in item.loaded_citations:
            citation.display_recorder = accounts[citation.recorded_by_id]
            if citation.latest_check is not None:
                citation.latest_check.display_checker = accounts[citation.latest_check.checked_by_id]
                citation.latest_check.outcome_label = OUTCOME_LABELS_FA[citation.latest_check.outcome]
    entries = [freeze(item) for item in items]
    return {'status': 'available', 'items': items, 'entries': entries, 'compact': compact(entries),
            'contributor_ids': contributors | earlier}


def freeze(item):
    """The complete copy a publication keeps; staff IDs stay internal and are never serialized publicly."""
    return {
        'id': item.pk, 'recorded_by_id': item.recorded_by_id, 'payload_sha256': item.payload_sha256,
        'statement': statement_data(item),
        'citations': [{
            'id': citation.pk, 'recorded_by_id': citation.recorded_by_id, 'payload_sha256': citation.payload_sha256,
            'reference': serialize(reference_data(citation)),
            'check': None if citation.latest_check is None else {
                'id': citation.latest_check.pk, 'checked_by_id': citation.latest_check.checked_by_id,
                'outcome': citation.latest_check.outcome,
                'checked_at': citation.latest_check.created_at.isoformat(),
            },
        } for citation in item.loaded_citations],
    }


def compact(entries):
    """IDs, fingerprints, checkers and check outcomes only, small enough to embed in every review snapshot."""
    return [{
        'id': entry['id'], 'recorded_by_id': entry['recorded_by_id'], 'payload_sha256': entry['payload_sha256'],
        'citations': [{
            'id': citation['id'], 'recorded_by_id': citation['recorded_by_id'],
            'payload_sha256': citation['payload_sha256'],
            'check_id': citation['check']['id'] if citation['check'] else None,
            'checked_by_id': citation['check']['checked_by_id'] if citation['check'] else None,
            'outcome': citation['check']['outcome'] if citation['check'] else None,
        } for citation in entry['citations']],
    } for entry in entries]


def contributor_ids(entries):
    """Works on frozen and compact entries alike."""
    return {entry['recorded_by_id'] for entry in entries} | {
        citation['recorded_by_id'] for entry in entries for citation in entry['citations']}


def checker_ids(entries):
    """Frozen entries only; compact ones keep the checker in another place."""
    return {citation['check']['checked_by_id'] for entry in entries for citation in entry['citations']
            if citation['check'] is not None}


def valid_compact(entries):
    """Structurally check a historical review snapshot's statement list."""
    if not isinstance(entries, list) or not 1 <= len(entries) <= MAX_STATEMENTS:
        return False
    for entry in entries:
        if (not isinstance(entry, dict) or set(entry) != {'id', 'recorded_by_id', 'payload_sha256', 'citations'}
                or not _id(entry['id']) or not _id(entry['recorded_by_id']) or not _hash(entry['payload_sha256'])
                or not isinstance(entry['citations'], list) or len(entry['citations']) > MAX_CITATIONS_PER_STATEMENT):
            return False
        for citation in entry['citations']:
            if (not isinstance(citation, dict)
                    or set(citation) != {'id', 'recorded_by_id', 'payload_sha256', 'check_id', 'checked_by_id', 'outcome'}
                    or not _id(citation['id']) or not _id(citation['recorded_by_id'])
                    or not _hash(citation['payload_sha256'])
                    or not ((citation['check_id'] is None and citation['checked_by_id'] is None
                             and citation['outcome'] is None)
                            or (_id(citation['check_id']) and _id(citation['checked_by_id']) and isinstance(citation['outcome'], str)
                                and citation['outcome'] in OUTCOMES))):
                return False
    ids = [entry['id'] for entry in entries]
    return ids == sorted(set(ids))


def publication_problem(entries, interaction_status):
    """Return why this statement set may not be approved or published, or None.

    The same rules run at approval, at publication and on every public read of a frozen snapshot.
    """
    if len(json.dumps(entries, ensure_ascii=False)) > MAX_FROZEN_JSON_LENGTH:
        return 'حجم گزاره‌ها و ارجاع‌های این نسخه از سقف انتشار بیشتر است؛ آن را به مطالب کوچک‌تر تقسیم کنید.'
    if contributor_ids(entries) & checker_ids(entries):
        return 'بررسی‌کننده منبع بعداً در همین نسخه گزاره یا ارجاع ثبت کرده است؛ بررسی مستقل دیگری لازم است.'
    by_subject, interactions = {}, set()
    for entry in entries:
        data, citations = entry['statement'], entry['citations']
        status, label = data['evidence_status'], f'گزاره {entry["id"]}'
        outcomes = [citation['check']['outcome'] if citation['check'] else None for citation in citations]
        relations = [citation['reference']['relation'] for citation in citations]
        if ClinicalCitationCheck.MISMATCH in outcomes:
            return f'{label}: بررسی منبع یکی از ارجاع‌ها نادرستی آن را ثبت کرده است؛ نسخه اصلاحی بدون آن بسازید.'
        if status == ClinicalStatement.NOT_ASSESSED and citations:
            return f'{label}: وضعیت «ارزیابی‌نشده» با داشتن ارجاع سازگار نیست.'
        if status == ClinicalStatement.INCOMPLETE_EVIDENCE and not citations:
            return f'{label}: وضعیت «شواهد ناکافی» به حداقل یک ارجاع نیاز دارد.'
        if status in CLAIMS and not any(
                relation == 'supports' and outcome == ClinicalCitationCheck.CONFIRMED
                for relation, outcome in zip(relations, outcomes)):
            return f'{label}: یافته مستند به حداقل یک ارجاع پشتیبان با بررسی منبع تأییدشده نیاز دارد.'
        if status == ClinicalStatement.VERIFIED_NEGATIVE and 'contradicts' in relations:
            return f'{label}: یافته منفی با وجود ارجاع متناقض قابل تأیید نیست؛ وضعیت «شواهد ناکافی» را به کار ببرید.'
        key = (data['section'], normalize_search(data['counterpart']), normalize_search(data['population']))
        by_subject.setdefault(key, []).append(status)
        if data['section'] == ClinicalStatement.INTERACTION:
            interactions.add(status)
    for (section, _counterpart, _population), statuses in by_subject.items():
        if len(statuses) > 1 and GAPS & set(statuses):
            return f'بخش «{SECTION_LABELS_FA[section]}»: یک مورد هم‌زمان ارزیابی‌نشده یا نامشخص و دارای گزاره دیگر است.'
        if section == ClinicalStatement.INTERACTION and CLAIMS <= set(statuses):
            return 'بخش «تداخل‌ها»: برای یک طرف مقابل، یافته مثبت و منفی هم‌زمان ثبت شده است.'
    if ClinicalStatement.VERIFIED_FINDING in interactions and interaction_status != ClinicalDraft.INTERACTION_KNOWN:
        return 'وضعیت کلی تداخل با گزاره تداخل مستند هم‌خوان نیست.'
    if (interaction_status == ClinicalDraft.INTERACTION_VERIFIED_NONE
            and interactions - {ClinicalStatement.VERIFIED_NEGATIVE}):
        return 'وضعیت کلی «عدم تداخل» با گزاره‌های تداخل ارزیابی‌نشده، نامشخص یا ناکافی هم‌خوان نیست.'
    # A version written as typed statements must show the checked evidence behind its overall status.
    # Versions without any keep the ADR 0243 rule: one supporting supplementary reference.
    if entries and not interactions and interaction_status == ClinicalDraft.INTERACTION_VERIFIED_NONE:
        return 'وضعیت کلی «عدم تداخل» به حداقل یک گزاره منفی مستند در بخش تداخل‌ها نیاز دارد.'
    if (interactions and ClinicalStatement.VERIFIED_FINDING not in interactions
            and interaction_status == ClinicalDraft.INTERACTION_KNOWN):
        return 'وضعیت کلی «تداخل شناخته‌شده» با گزاره‌های بخش تداخل‌ها هم‌خوان نیست؛ یافته مستندی ثبت نشده است.'
    return None


def checker_problem(entries):
    """Return why the source checks behind a new approval or release no longer count, or None.

    Never applied to a stored publication: a colleague's entry ending later does not undo a release.
    """
    checkers = {citation['check']['checked_by_id'] for entry in entries for citation in entry['citations']
                if citation['check'] is not None
                and citation['check']['outcome'] == ClinicalCitationCheck.CONFIRMED}
    if any(current_qualification(pk) is None for pk in sorted(checkers)):
        return 'صلاحیت حرفه‌ای یکی از بررسی‌کنندگان منبع منقضی یا لغو شده است؛ منبع باید دوباره بررسی شود.'
    return None


def valid_frozen(entries, interaction_status, draft_id, draft_hash):
    """Fail closed on any malformed, altered or no-longer-publishable frozen statement list."""
    if not isinstance(entries, list) or len(entries) > MAX_STATEMENTS:
        return False
    try:
        for entry in entries:
            if (not isinstance(entry, dict)
                    or set(entry) != {'id', 'recorded_by_id', 'payload_sha256', 'statement', 'citations'}
                    or not _id(entry['id']) or not _id(entry['recorded_by_id']) or not _hash(entry['payload_sha256'])
                    or not isinstance(entry['citations'], list)
                    or len(entry['citations']) > MAX_CITATIONS_PER_STATEMENT):
                return False
            validate_statement(entry['statement'])
            if statement_fingerprint(entry['statement'], draft_id, draft_hash) != entry['payload_sha256']:
                return False
            for citation in entry['citations']:
                if (not isinstance(citation, dict)
                        or set(citation) != {'id', 'recorded_by_id', 'payload_sha256', 'reference', 'check'}
                        or not _id(citation['id']) or not _id(citation['recorded_by_id'])
                        or not isinstance(citation['reference'], dict)
                        or set(citation['reference']) != set(ASSERTION_FIELDS)):
                    return False
                reference = dict(citation['reference'])
                for key in ('reference_published_on', 'reference_accessed_on'):
                    if reference[key] is not None:
                        reference[key] = date.fromisoformat(reference[key])
                validate_reference(reference)
                if citation_fingerprint(reference, entry['id'], entry['payload_sha256']) != citation['payload_sha256']:
                    return False
                check = citation['check']
                if check is not None:
                    if (not isinstance(check, dict) or set(check) != {'id', 'checked_by_id', 'outcome', 'checked_at'}
                            or not _id(check['id']) or not _id(check['checked_by_id'])
                            or check['outcome'] not in OUTCOMES):
                        return False
                    datetime.fromisoformat(check['checked_at'])
        return publication_problem(entries, interaction_status) is None
    except (DraftError, TypeError, ValueError, KeyError, AttributeError):
        return False


def search_terms(entries):
    """Interaction counterparts and populations only, so the stored search text stays small."""
    return ' '.join(value for entry in entries
                    for value in (entry['statement']['counterpart'], entry['statement']['population']) if value)


def _locked_draft(draft_id):
    try:
        draft = bounded_draft_own_text(ClinicalDraft.objects.select_for_update(of=('self',))).get(pk=draft_id)
    except ClinicalDraft.DoesNotExist as exc:
        raise DraftConflict('پیش‌نویس در دسترس نیست.') from exc
    materialize_draft_own_text(draft)
    if not _valid_draft_for_update(draft):
        raise DraftConflict('پیش‌نویس تغییر کرده یا ناسازگار است.')
    return draft


def _open_evidence(draft, expected_evidence_hash):
    if ClinicalPublication.objects.filter(draft_id=draft.pk).exists():
        raise DraftConflict('این نسخه منتشر شده است؛ برای تغییر گزاره یا ارجاع، نسخه جدید بسازید.')
    state = evidence_state(draft, lock=True)
    if state['status'] != 'available' or state['fingerprint'] != expected_evidence_hash:
        raise DraftConflict('گزاره‌ها یا ارجاع‌ها تغییر کرده یا ناسازگارند؛ صفحه را تازه کنید.')
    return state


def add_statement(*, actor, draft_id, data, expected_draft_hash, expected_evidence_hash, session_auth_hash=None):
    """Append one statement to an unpublished draft version; identical data is an idempotent replay."""
    require_staff(actor, VIEW, ADD)
    validate_statement(data)
    if not _id(draft_id) or not _hash(expected_draft_hash) or not _hash(expected_evidence_hash):
        raise DraftConflict('شناسه پیش‌نویس یا فهرست گزاره‌ها معتبر نیست.')
    with write_conflict_boundary(DraftConflict):
        draft = _locked_draft(draft_id)
        # After the lock, so a permission withdrawn while this write waited for it still counts.
        recheck_actor(actor, (VIEW, ADD), session_auth_hash=session_auth_hash)
        if draft.payload_sha256 != expected_draft_hash:
            raise DraftConflict('پیش‌نویس تغییر کرده یا ناسازگار است.')
        state = _open_evidence(draft, expected_evidence_hash)
        fingerprint = statement_fingerprint(data, draft.pk, draft.payload_sha256)
        existing = next((item for item in state['statement_items'] if item.payload_sha256 == fingerprint), None)
        if existing:
            return existing, False
        if len(state['statement_items']) >= MAX_STATEMENTS:
            raise DraftConflict('سقف ۲۴ گزاره برای این نسخه پر شده است.')
        return ClinicalStatement.objects.create(draft=draft, draft_payload_sha256=draft.payload_sha256,
                                                payload_sha256=fingerprint, recorded_by=actor, **data), True


def add_citation(*, actor, statement_id, data, expected_statement_hash, expected_evidence_hash,
                 session_auth_hash=None):
    """Append one citation to a statement whose draft version is still unpublished."""
    require_staff(actor, VIEW, ADD)
    validate_reference(data)
    if not _id(statement_id) or not _hash(expected_statement_hash) or not _hash(expected_evidence_hash):
        raise DraftConflict('شناسه گزاره یا فهرست ارجاع‌ها معتبر نیست.')
    with write_conflict_boundary(DraftConflict):
        draft_id = ClinicalStatement.objects.filter(pk=statement_id).values_list('draft_id', flat=True).first()
        if draft_id is None:
            raise DraftConflict('گزاره در دسترس نیست.')
        draft = _locked_draft(draft_id)
        recheck_actor(actor, (VIEW, ADD), session_auth_hash=session_auth_hash)
        state = _open_evidence(draft, expected_evidence_hash)
        statement = next((item for item in state['statement_items'] if item.pk == statement_id), None)
        if statement is None or statement.payload_sha256 != expected_statement_hash:
            raise DraftConflict('گزاره تغییر کرده یا ناسازگار است.')
        if statement.evidence_status == ClinicalStatement.NOT_ASSESSED:
            raise DraftError('برای گزاره «ارزیابی‌نشده» ارجاع ثبت نمی‌شود؛ گزاره‌ای با وضعیت مناسب بسازید.')
        fingerprint = citation_fingerprint(data, statement.pk, statement.payload_sha256)
        existing = next((item for item in statement.loaded_citations if item.payload_sha256 == fingerprint), None)
        if existing:
            return existing, False
        if len(statement.loaded_citations) >= MAX_CITATIONS_PER_STATEMENT:
            raise DraftConflict('سقف ۴ ارجاع برای این گزاره پر شده است.')
        return ClinicalStatementCitation.objects.create(
            statement=statement, statement_payload_sha256=statement.payload_sha256,
            payload_sha256=fingerprint, recorded_by=actor, **data), True


def record_citation_check(*, actor, citation_id, outcome, note, expected_citation_hash, expected_check_id,
                          session_auth_hash=None):
    """Record that a qualified, uninvolved reviewer opened the source; allowed after publication too."""
    require_staff(actor, VIEW, REVIEW)
    if (not _id(citation_id) or not isinstance(outcome, str) or outcome not in OUTCOMES
            or not valid_review_reason(note) or not _hash(expected_citation_hash)
            or type(expected_check_id) is not int or not 0 <= expected_check_id <= MAX_PK):
        raise DraftConflict('اطلاعات بررسی منبع معتبر نیست.')
    with write_conflict_boundary(DraftConflict):
        draft_id = (ClinicalStatementCitation.objects.filter(pk=citation_id)
                    .values_list('statement__draft_id', flat=True).first())
        if draft_id is None:
            raise DraftConflict('ارجاع در دسترس نیست.')
        draft = _locked_draft(draft_id)
        state = evidence_state(draft, lock=True)
        if state['status'] != 'available':
            raise DraftConflict('گزاره‌ها یا ارجاع‌ها ناسازگارند؛ بررسی منبع متوقف شد.')
        if actor.pk == draft.author_id or actor.pk in state['contributor_ids']:
            raise PermissionDenied
        hold_entries({actor.pk})
        recheck_actor(actor, (VIEW, REVIEW), session_auth_hash=session_auth_hash)
        qualification = require_qualification(actor)
        citation = next(citation for item in state['statement_items'] for citation in item.loaded_citations
                        if citation.pk == citation_id)
        latest = citation.latest_check
        if citation.payload_sha256 != expected_citation_hash or (latest.pk if latest else 0) != expected_check_id:
            raise DraftConflict('بررسی منبع جدیدی ثبت شده؛ صفحه را تازه کنید.')
        fields = dict(citation=citation, citation_payload_sha256=citation.payload_sha256, outcome=outcome,
                      note=note.strip(), qualification=qualification, checked_by=actor)
        return ClinicalCitationCheck.objects.create(**fields,
                                                    check_sha256=check_fingerprint(ClinicalCitationCheck(**fields)))


def carry_statements(*, actor, parent, child, statement_ids):
    """Copy selected statements into a revision being created in the caller's transaction.

    Source checks are never carried: a revision's evidence has to be checked again. Citations whose
    newest check found a mismatch are dropped rather than repeated.
    """
    if not statement_ids:
        return
    state = statement_state(parent)
    if state['status'] != 'available':
        raise DraftConflict('گزاره‌های نسخه پیشین ناسازگارند؛ انتقال متوقف شد.')
    available = {item.pk: item for item in state['items']}
    if len(set(statement_ids)) != len(statement_ids) or not set(statement_ids) <= set(available):
        raise DraftConflict('گزاره انتخاب‌شده به نسخه پیشین تعلق ندارد.')
    for pk in sorted(statement_ids):
        source = available[pk]
        data = statement_data(source)
        statement = ClinicalStatement.objects.create(
            draft=child, draft_payload_sha256=child.payload_sha256, recorded_by=actor,
            payload_sha256=statement_fingerprint(data, child.pk, child.payload_sha256), **data)
        for citation in source.loaded_citations:
            if citation.latest_check is not None and citation.latest_check.outcome == ClinicalCitationCheck.MISMATCH:
                continue
            reference = reference_data(citation)
            ClinicalStatementCitation.objects.create(
                statement=statement, statement_payload_sha256=statement.payload_sha256, recorded_by=actor,
                payload_sha256=citation_fingerprint(reference, statement.pk, statement.payload_sha256), **reference)


def grouped_sections(entries):
    """Every section in fixed order, including the ones nobody recorded, for staff and public display."""
    grouped = {section: [] for section in SECTIONS}
    for entry in entries:
        data = entry['statement']
        grouped[data['section']].append({
            **data, 'id': entry['id'], 'status_label': STATUS_LABELS_FA[data['evidence_status']],
            'notice': STATUS_NOTICES_FA[data['evidence_status']],
            'has_contradicting_evidence': any(citation['reference']['relation'] == 'contradicts'
                                              for citation in entry['citations']),
            'citations': [{**citation['reference'],
                           'source_checked': (citation['check'] is not None and
                                              citation['check']['outcome'] == ClinicalCitationCheck.CONFIRMED),
                           'checked_at': citation['check']['checked_at'] if citation['check'] else None,
                           'checked_on': (datetime.fromisoformat(citation['check']['checked_at'])
                                          if citation['check'] else None)}
                          for citation in entry['citations']],
        })
    return [{'section': section, 'label': SECTION_LABELS_FA[section], 'recorded': bool(items),
             'notice': '' if items else MISSING_SECTION_NOTICE_FA, 'statements': items}
            for section, items in grouped.items()]

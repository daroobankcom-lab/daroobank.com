"""Source registration, authorization decisions and the gate every check passes.

A registered source has no access by default. A check may read a source only
while the latest authorization is an ``authorize`` decision whose dates cover
today, whose scope still matches the configured access path and whose
underlying source-rights claim is intact and not rejected. The gate records
what named people decided; it does not prove a legal right.
"""
import hashlib
import json
import re
import unicodedata
from datetime import date

from django.core.exceptions import PermissionDenied
from django.utils import timezone

from catalog.normalization import normalize_search
from daroobank.actor_recheck import recheck_actor
from daroobank.validation import has_forbidden_multiline_control, valid_private_source_url, valid_review_reason
from daroobank.write_conflict_boundary import write_conflict_boundary

from ..claim_reads import bounded_claim_notes, materialize_claim_note
from ..models import SourceClaim, SourceClaimReview
from ..services import valid_claim
from .models import MonitoredSource, SourceAuthorization, SourceRegistryChange

VIEW = 'sources.view_sourceintelligence'
MANAGE = 'sources.manage_sourceintelligence'
AUTHORIZE = 'sources.authorize_sourceintelligence'
RUN = 'sources.run_sourceintelligence'
REVIEW = 'sources.review_sourceintelligence'

MAX_PK = 9_223_372_036_854_775_807
MAX_AUTHORIZATION_DAYS = 366
CODE = re.compile(r'[a-z][a-z0-9-]{1,39}')
# The only fields ever retained. Prices and clinical text are deliberately absent.
CANONICAL_FIELDS = ('record_id', 'irc', 'name_fa', 'name_en', 'brand', 'manufacturer', 'license_holder',
                    'dosage_form', 'strength', 'package', 'status')
STATUSES = ('active', 'suspended', 'withdrawn')
CONFIG_FIELDS = ('name', 'authority', 'official_url', 'access_method', 'endpoint_url', 'coverage',
                 'field_map', 'status_map', 'restrictions', 'interval_hours', 'enabled')


class RegistryError(ValueError):
    """Submitted registry or authorization data is not acceptable."""


class RegistryConflict(ValueError):
    """The registry changed, or a concurrent writer won."""


def require_staff(user, *permissions):
    if (user is None or not user.is_authenticated or not user.is_active or not user.is_staff
            or any(not user.has_perm(permission) for permission in permissions)):
        raise PermissionDenied


def digest(value):
    encoded = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(encoded.encode('utf-8')).hexdigest()


def _line(value, limit, *, required=True):
    return (isinstance(value, str) and value == value.strip() and len(value) <= limit
            and not any(unicodedata.category(char) in ('Cc', 'Cs') for char in value)
            and (bool(normalize_search(value)) or (not required and not value)))


def validate_config(data):
    if not isinstance(data, dict) or set(data) != set(CONFIG_FIELDS):
        raise RegistryError('ساختار ثبت منبع معتبر نیست.')
    if not _line(data['name'], 200) or not _line(data['authority'], 200):
        raise RegistryError('نام منبع یا مرجع رسمی معتبر نیست.')
    if not valid_private_source_url(data['official_url']):
        raise RegistryError('نشانی رسمی باید HTTPS و بدون پارامتر یا اطلاعات محرمانه باشد.')
    method = data['access_method']
    if method not in dict(MonitoredSource.METHODS) or data['coverage'] not in dict(MonitoredSource.COVERAGE):
        raise RegistryError('روش دسترسی یا نوع پوشش معتبر نیست.')
    if method == MonitoredSource.API_JSON:
        if not valid_private_source_url(data['endpoint_url']):
            raise RegistryError('برای API مجاز، نشانی HTTPS سرویس بدون پارامتر لازم است.')
    elif data['endpoint_url'] != '':
        raise RegistryError('نشانی سرویس فقط برای روش API ثبت می‌شود.')
    if (not isinstance(data['restrictions'], str) or len(data['restrictions']) > 1000
            or data['restrictions'] != data['restrictions'].strip()
            or has_forbidden_multiline_control(data['restrictions'])):
        raise RegistryError('شرح محدودیت‌ها معتبر نیست.')
    if type(data['interval_hours']) is not int or not 1 <= data['interval_hours'] <= 8784:
        raise RegistryError('فاصله بررسی باید بین ۱ تا ۸۷۸۴ ساعت باشد.')
    if type(data['enabled']) is not bool:
        raise RegistryError('وضعیت فعال بودن معتبر نیست.')
    _validate_maps(data['field_map'], data['status_map'], required=method != MonitoredSource.UNDETERMINED)


def _validate_maps(field_map, status_map, *, required):
    if (not isinstance(field_map, dict) or not set(field_map) <= set(CANONICAL_FIELDS)
            or any(not _line(value, 100) for value in field_map.values())
            or len(set(field_map.values())) != len(field_map)):
        raise RegistryError('نگاشت ستون‌ها معتبر نیست؛ هر ستون فقط یک بار به کار می‌رود.')
    if required and ('record_id' not in field_map or not {'name_fa', 'name_en'} & set(field_map)):
        raise RegistryError('ستون شناسه رکورد و دست‌کم یک ستون نام لازم است.')
    if (not isinstance(status_map, dict) or any(value not in STATUSES for value in status_map.values())
            or any(not _line(key, 100) or key != normalize_search(key) for key in status_map)
            or len(status_map) > 50):
        raise RegistryError('نگاشت وضعیت معتبر نیست.')
    if status_map and 'status' not in field_map:
        raise RegistryError('نگاشت وضعیت بدون ستون وضعیت قابل استفاده نیست.')


def config_of(source):
    return {field: getattr(source, field) for field in CONFIG_FIELDS}


def scope_sha256(source):
    """The authorized read path and retained fields; renaming an external column does not change it."""
    return digest({'official_url': source.official_url, 'access_method': source.access_method,
                   'endpoint_url': source.endpoint_url, 'coverage': source.coverage,
                   'fields': sorted(source.field_map)})


def register_source(*, actor, code, data, reason, session_auth_hash=None):
    require_staff(actor, VIEW, MANAGE)
    if not isinstance(code, str) or not CODE.fullmatch(code):
        raise RegistryError('کد منبع باید با حروف کوچک لاتین، رقم و خط تیره باشد.')
    validate_config(data)
    if not valid_review_reason(reason):
        raise RegistryError('دلیل باید بین ۱۲ تا ۱۰۰۰ نویسه باشد.')
    with write_conflict_boundary(RegistryConflict):
        recheck_actor(actor, (VIEW, MANAGE), session_auth_hash=session_auth_hash, lock=True)
        source, created = MonitoredSource.objects.get_or_create(code=code, defaults={**data, 'registered_by': actor})
        if not created:
            raise RegistryConflict('منبعی با این کد قبلاً ثبت شده است.')
        SourceRegistryChange.objects.create(source=source, action='registered', after=data, reason=reason.strip(),
                                            changed_by=actor)
        return source


def configure_source(*, actor, source_id, data, reason, expected_version, session_auth_hash=None):
    """Change configuration under an optimistic version check, keeping before and after."""
    require_staff(actor, VIEW, MANAGE)
    validate_config(data)
    if not valid_review_reason(reason):
        raise RegistryError('دلیل باید بین ۱۲ تا ۱۰۰۰ نویسه باشد.')
    with write_conflict_boundary(RegistryConflict):
        recheck_actor(actor, (VIEW, MANAGE), session_auth_hash=session_auth_hash, lock=True)
        source = MonitoredSource.objects.select_for_update().get(pk=source_id)
        if source.config_version != expected_version:
            raise RegistryConflict('پیکربندی منبع تغییر کرده است؛ صفحه را تازه کنید.')
        before = config_of(source)
        if before == data:
            raise RegistryError('هیچ تغییری در پیکربندی ثبت نشد.')
        for field, value in data.items():
            setattr(source, field, value)
        source.config_version += 1
        source.save(update_fields=[*CONFIG_FIELDS, 'config_version'])
        changed = [field for field in CONFIG_FIELDS if before[field] != data[field]]
        SourceRegistryChange.objects.create(
            source=source, action='configured', before={field: before[field] for field in changed},
            after={field: data[field] for field in changed}, reason=reason.strip(), changed_by=actor)
        return source


def latest_authorization(source):
    return source.authorizations.order_by('-pk').first()


def _claim_problem(claim, today):
    """A code describing why a claim cannot support checks, or an empty string."""
    if not valid_claim(claim):
        return 'claim_invalid'
    if not (claim.claims_collection and claim.claims_storage):
        return 'claim_scope_missing'
    if (claim.starts_on and claim.starts_on > today) or (claim.expires_on and claim.expires_on < today):
        return 'claim_dates'
    latest = (SourceClaimReview.objects.filter(claim_id=claim.pk).order_by('-pk')
              .values_list('decision', 'claim_payload_sha256').first())
    if latest is None:
        return 'claim_unreviewed'
    if latest != (SourceClaimReview.FURTHER_REVIEW, claim.payload_sha256):
        return 'claim_not_supported'
    return ''


def _load_claim(claim_id):
    claim = bounded_claim_notes(SourceClaim.objects.all()).get(pk=claim_id)
    materialize_claim_note(claim)
    return claim


def decide_authorization(*, actor, source_id, claim_id, decision, reason, starts_on, expires_on,
                         min_interval_minutes, expected_authorization, expected_version, session_auth_hash=None):
    """Append an authorize or revoke decision. The claim's recorder cannot authorize it."""
    require_staff(actor, VIEW, AUTHORIZE)
    if decision not in dict(SourceAuthorization.DECISIONS) or not valid_review_reason(reason):
        raise RegistryError('تصمیم یا دلیل معتبر نیست.')
    with write_conflict_boundary(RegistryConflict):
        recheck_actor(actor, (VIEW, AUTHORIZE), session_auth_hash=session_auth_hash, lock=True)
        source = MonitoredSource.objects.select_for_update().get(pk=source_id)
        latest = latest_authorization(source)
        if (latest.pk if latest else 0) != expected_authorization or source.config_version != expected_version:
            raise RegistryConflict('مجوز یا پیکربندی منبع تغییر کرده است؛ صفحه را تازه کنید.')
        if decision == SourceAuthorization.REVOKE:
            if latest is None or latest.decision == SourceAuthorization.REVOKE:
                raise RegistryError('مجوز فعالی برای لغو وجود ندارد.')
            return SourceAuthorization.objects.create(
                source=source, claim_id=latest.claim_id, decision=decision, reason=reason.strip(),
                scope_sha256=latest.scope_sha256, claim_sha256=latest.claim_sha256, starts_on=latest.starts_on,
                expires_on=latest.expires_on, min_interval_minutes=latest.min_interval_minutes, decided_by=actor)
        if source.access_method == MonitoredSource.UNDETERMINED:
            raise RegistryError('برای منبعی که روش دسترسی مجاز آن نامشخص است مجوز ثبت نمی‌شود.')
        if (type(starts_on) is not date or type(expires_on) is not date or starts_on > expires_on
                or (expires_on - starts_on).days > MAX_AUTHORIZATION_DAYS or expires_on < timezone.localdate()):
            raise RegistryError('بازه مجوز باید تاریخ پایان داشته باشد و حداکثر ۳۶۶ روز باشد.')
        if type(min_interval_minutes) is not int or not 60 <= min_interval_minutes <= 527_040:
            raise RegistryError('حداقل فاصله درخواست‌ها باید بین ۶۰ تا ۵۲۷۰۴۰ دقیقه باشد.')
        try:
            claim = _load_claim(claim_id)
        except SourceClaim.DoesNotExist:
            raise RegistryError('ادعای حقوق منبع پیدا نشد.') from None
        if claim.recorded_by_id == actor.pk:
            raise PermissionDenied
        if claim.source_url != source.official_url:
            raise RegistryError('ادعای انتخاب‌شده برای نشانی رسمی همین منبع ثبت نشده است.')
        if _claim_problem(claim, max(starts_on, timezone.localdate())):
            raise RegistryError('ادعا باید سالم، دارای دامنه جمع‌آوری و ذخیره، در بازه تاریخ و ارجاع‌شده در بازبینی باشد.')
        if claim.expires_on and expires_on > claim.expires_on:
            raise RegistryError('پایان مجوز نمی‌تواند بعد از پایان ادعای مستند باشد.')
        return SourceAuthorization.objects.create(
            source=source, claim=claim, decision=decision, reason=reason.strip(), scope_sha256=scope_sha256(source),
            claim_sha256=claim.payload_sha256, starts_on=starts_on, expires_on=expires_on,
            min_interval_minutes=min_interval_minutes, decided_by=actor)


def check_access(source, today=None):
    """Return ``(authorization, '')`` or ``(latest or None, blocking code)``. Fails closed."""
    today = today or timezone.localdate()
    latest = latest_authorization(source)
    if source.access_method == MonitoredSource.UNDETERMINED:
        return latest, 'access_undetermined'
    if not source.enabled:
        return latest, 'source_disabled'
    if latest is None:
        return None, 'authorization_missing'
    if latest.decision != SourceAuthorization.AUTHORIZE:
        return latest, 'authorization_revoked'
    if latest.starts_on > today:
        return latest, 'authorization_not_started'
    if latest.expires_on < today:
        return latest, 'authorization_expired'
    if latest.scope_sha256 != scope_sha256(source):
        return latest, 'authorization_scope_changed'
    claim = _load_claim(latest.claim_id)
    problem = _claim_problem(claim, today)
    if not problem and claim.payload_sha256 != latest.claim_sha256:
        problem = 'claim_invalid'
    return latest, problem

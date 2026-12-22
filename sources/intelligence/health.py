"""Current source health and due times, derived on read rather than stored."""
from datetime import timedelta

from django.utils import timezone

from .checks import resumable
from .models import MonitoredSource, SourceCheck
from .registry import check_access

EXPIRY_NOTICE_DAYS = 30
SUCCESS = (SourceCheck.APPLIED, SourceCheck.DUPLICATE)
FAILURE = (SourceCheck.FAILED, SourceCheck.PARTIAL, SourceCheck.REFUSED)


def source_health(source, now=None):
    """Describe one source; anything not established is reported as unknown or blocked."""
    now = now or timezone.now()
    authorization, blocked = check_access(source, timezone.localdate(now))
    latest = source.checks.order_by('-pk').first()
    success = source.checks.filter(state__in=SUCCESS).order_by('-pk').first()
    failures = source.checks.filter(state__in=FAILURE, pk__gt=success.pk if success else 0).count()
    due_at = _due_at(source, authorization, latest)
    if blocked:
        status = 'blocked'
    elif source.checks.filter(state=SourceCheck.HELD).exists():
        status = 'held'
    elif success is None:
        status = 'failing' if failures else 'never_checked'
    elif failures:
        status = 'failing'
    elif success.finished_at + timedelta(hours=source.interval_hours) < now:
        status = 'overdue'
    else:
        status = 'healthy'
    return {
        'status': status, 'blocked_code': blocked, 'authorization': authorization, 'latest': latest,
        'last_success': success, 'failures': failures, 'due_at': due_at,
        'expires_soon': bool(not blocked and authorization.expires_on
                             <= timezone.localdate(now) + timedelta(days=EXPIRY_NOTICE_DAYS)),
    }


def _due_at(source, authorization, latest):
    if latest is None:
        return None
    interval = timedelta(hours=source.interval_hours)
    if authorization is not None and latest.state != SourceCheck.REFUSED:
        interval = max(interval, timedelta(minutes=authorization.min_interval_minutes))
    return latest.started_at + interval


def due_api_sources(now=None):
    """API sources a scheduled run should attempt.

    A source that was never authorized is silent. One whose authorization stopped
    working is attempted, so that its refusal is recorded and announced.
    """
    now = now or timezone.now()
    due = []
    for source in MonitoredSource.objects.filter(access_method=MonitoredSource.API_JSON, enabled=True).order_by('pk'):
        authorization, blocked = check_access(source, timezone.localdate(now))
        if authorization is None or blocked == 'authorization_not_started':
            continue
        latest = source.checks.order_by('-pk').first()
        if latest is not None and latest.state == SourceCheck.RUNNING:
            due.append(source)  # start_check refuses a live lease and recovers an expired one.
            continue
        if (latest is None or (not blocked and resumable(latest, now))
                or _due_at(source, authorization, latest) <= now):
            due.append(source)
    return due

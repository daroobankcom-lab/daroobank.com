"""Check lifecycle: gate, stage, compare, apply. The only writer of comparison state.

Rows are staged first and compared only when a delivery is complete, so an
outage or a partial read can never look like removed medicines. Staging a page
and advancing its checkpoint is one transaction, and applying a check is one
transaction, so a crash or a retry repeats no work and duplicates no finding.
"""
from collections import Counter
from datetime import UTC, datetime, timedelta

from django.utils import timezone

from daroobank.actor_recheck import recheck_actor
from daroobank.validation import valid_review_reason
from daroobank.write_conflict_boundary import write_conflict_boundary

from .catalog_match import CatalogIndex, Match
from .detection import (REMOVAL_CONFIRMATIONS, SUGGESTED_ACTIONS, field_changes, hold_reason, identity_key)
from .models import (ExternalRecord, MonitoredSource, SourceCheck, SourceCheckRow, SourceFinding,
                     SourceRegistryChange)
from .parsing import MAX_ROWS, comparable, payload_sha256
from .registry import REVIEW, RUN, VIEW, check_access, digest, require_staff

LEASE = timedelta(minutes=15)
RESUME_WINDOW = timedelta(hours=6)
MAX_ATTEMPTS = 5
MAX_PAGES = 1000
LISTED_KEYS = 20
BATCH = 1000


class CheckConflict(ValueError):
    """Another check holds the source, or this one is no longer the current writer."""


class CheckStopped(Exception):
    """A read must stop: access changed or the delivery contradicts itself."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _last_applied(source):
    return source.checks.filter(state=SourceCheck.APPLIED).order_by('-pk').first()


def _finding(source, check, kind, severity, confidence, evidence, *, episode, record_key=''):
    evidence = {'source_code': source.code, 'official_url': source.official_url, 'check_id': check.pk,
                'observed_at': check.started_at.isoformat(), **evidence}
    return SourceFinding(
        source=source, source_check=check, kind=kind, severity=severity, confidence=confidence, record_key=record_key,
        evidence=evidence, evidence_sha256=digest(evidence), suggested_action=SUGGESTED_ACTIONS[kind],
        dedupe_sha256=digest([source.pk, kind, record_key, episode]), detected_at=timezone.now())


def _save_findings(findings):
    # The unique dedupe key makes a replay or a repeated outage silent.
    SourceFinding.objects.bulk_create(findings, batch_size=BATCH, ignore_conflicts=True)


def _finish(source, check, state, code='', **evidence):
    """Close a check that will not be compared and notify once per episode."""
    check.state, check.failure_code, check.finished_at = state, code, timezone.now()
    check.save(update_fields=['state', 'failure_code', 'finished_at'])
    if state != SourceCheck.HELD and not check.checkpoint.get('cursor'):
        # Only a held check or a resumable read still needs its staged rows.
        check.rows.all().delete()
    if state in (SourceCheck.APPLIED, SourceCheck.DUPLICATE, SourceCheck.DISCARDED):
        return check
    last = _last_applied(source)
    evidence = {'failure_code': code, 'last_applied_check': last.pk if last else None, **evidence}
    if state == SourceCheck.REFUSED:
        episode = [code, check.authorization_id, source.config_version]
        _save_findings([_finding(source, check, 'access_blocked', 'high', 'high', evidence, episode=episode)])
    elif state == SourceCheck.HELD:
        _save_findings([_finding(source, check, 'check_held', 'high', 'medium', evidence, episode=check.pk)])
    else:
        # Same code since the same last good check is the same outage.
        episode = [code, last.pk if last else 0]
        _save_findings([_finding(source, check, 'check_failed', 'high', 'high', evidence, episode=episode)])
    return check


def _schema_finding(source, check, columns, previous):
    before = previous.columns if previous else sorted(source.field_map.values())
    added, removed = sorted(set(columns) - set(before)), sorted(set(before) - set(columns))
    missing = sorted(set(source.field_map.values()) - set(columns))
    return _finding(source, check, 'schema_changed', 'high' if missing else 'medium', 'high',
                    {'added_columns': added, 'removed_columns': removed, 'missing_mapped_columns': missing},
                    episode=[sorted(before), sorted(columns), previous.pk if previous else 0])


def earliest_request(source, authorization):
    """When a new network read may begin: the authorized interval, or later if the source asked for it.

    Refused checks contacted nothing, so they neither count nor reset the wait.
    """
    contacted = source.checks.exclude(state=SourceCheck.REFUSED).order_by('-pk').first()
    if contacted is None or authorization is None or source.access_method != MonitoredSource.API_JSON:
        return None
    asked = datetime.fromtimestamp(contacted.checkpoint.get('retry_at', 0), UTC)
    return max(contacted.started_at + timedelta(minutes=authorization.min_interval_minutes), asked)


def start_check(*, source_id, methods, actor=None, session_auth_hash=None):
    """Open a check, resume a recent interrupted API read, or record a refusal.

    ``actor`` is None only for the scheduled API command, which acts under the
    source authorization rather than a session. A file always needs a person.
    """
    if actor is not None or tuple(methods) != (MonitoredSource.API_JSON,):
        require_staff(actor, VIEW, RUN)
    now = timezone.now()
    check = None
    with write_conflict_boundary(CheckConflict):
        if actor is not None:
            recheck_actor(actor, (VIEW, RUN), session_auth_hash=session_auth_hash, lock=True)
        source = MonitoredSource.objects.select_for_update().get(pk=source_id)
        if source.access_method not in (*methods, MonitoredSource.UNDETERMINED):
            raise CheckConflict('روش دسترسی این منبع با این نوع بررسی سازگار نیست.')
        latest = source.checks.select_for_update().order_by('-pk').first()
        if latest is not None and latest.state == SourceCheck.RUNNING:
            if latest.heartbeat_at > now - LEASE:
                raise CheckConflict('بررسی دیگری برای این منبع در حال اجراست.')
            state = SourceCheck.PARTIAL if latest.checkpoint.get('cursor') else SourceCheck.FAILED
            _finish(source, latest, state, 'interrupted')
        authorization, code = check_access(source)
        if (not code and latest is not None and resumable(latest, now)
                and latest.config_version == source.config_version and latest.authorization_id == authorization.pk):
            latest.state, latest.failure_code, latest.finished_at = SourceCheck.RUNNING, '', None
            latest.attempt += 1
            latest.heartbeat_at = now
            latest.save(update_fields=['state', 'failure_code', 'finished_at', 'attempt', 'heartbeat_at'])
            return latest
        earliest = None if code else earliest_request(source, authorization)
        if earliest is None or earliest <= now:
            check = SourceCheck.objects.create(source=source, authorization=authorization, started_by=actor,
                                               heartbeat_at=now, config_version=source.config_version)
            # An older read can no longer resume, whether or not this one may proceed.
            SourceCheckRow.objects.filter(source_check__source=source).exclude(
                source_check__state=SourceCheck.HELD).delete()
            if code:
                return _finish(source, check, SourceCheck.REFUSED, code)
    if check is None:
        # Raised after commit, so closing an interrupted check above is not rolled back.
        raise CheckConflict('فاصله مجاز بین دو درخواست به این منبع هنوز نگذشته است.')
    return check


def resumable(check, now=None):
    now = now or timezone.now()
    return (check.state in (SourceCheck.PARTIAL, SourceCheck.FAILED) and bool(check.checkpoint.get('cursor'))
            and check.attempt < MAX_ATTEMPTS and check.started_at > now - RESUME_WINDOW
            and check.checkpoint.get('retry_at', 0) <= now.timestamp())


def _own_running(check):
    """Lock source then check, and fence out a writer whose lease was taken over."""
    source = MonitoredSource.objects.select_for_update().get(pk=check.source_id)
    current = SourceCheck.objects.select_for_update().get(pk=check.pk)
    if current.state != SourceCheck.RUNNING or current.attempt != check.attempt:
        raise CheckConflict('این بررسی دیگر نویسنده فعلی منبع نیست.')
    return source, current


def _blocked(source, check):
    """Why a running read must stop, or an empty string. It may use only the decision it opened under."""
    authorization, code = check_access(source)
    if not code and authorization.pk != check.authorization_id:
        return 'authorization_changed'
    if not code and source.config_version != check.config_version:
        return 'configuration_changed'
    return code


def confirm_access(check):
    """Recheck access immediately before one request, and renew the lease."""
    with write_conflict_boundary(CheckConflict):
        source, current = _own_running(check)
        code = _blocked(source, current)
        if code:
            raise CheckStopped(code)
        current.heartbeat_at = timezone.now()
        current.save(update_fields=['heartbeat_at'])


def stage_delivery(check, delivery, *, content_sha256=''):
    """Store one file or page together with the checkpoint that follows it."""
    with write_conflict_boundary(CheckConflict):
        source, current = _own_running(check)
        code = _blocked(source, current)
        if code:
            raise CheckStopped(code)
        position = current.checkpoint
        pages = position.get('pages', 0)
        if pages and delivery.declared_total != current.declared_total:
            raise CheckStopped('source_changed_during_read')
        if current.rows_seen + current.rows_rejected + len(delivery.rows) + delivery.rejected > MAX_ROWS:
            raise CheckStopped('too_many_rows')
        anchor = position.get('anchor', '')
        if delivery.cursor and (pages + 1 >= MAX_PAGES or delivery.cursor in (position.get('cursor'), anchor)):
            raise CheckStopped('pagination_loop')
        if (pages + 1) & pages == 0:
            # Moving the remembered cursor at each power of two finds a loop of any length early.
            anchor = delivery.cursor
        SourceCheckRow.objects.bulk_create([
            SourceCheckRow(source_check=current, ordinal=current.rows_seen + index,
                           record_key=comparable(fields['record_id']), payload_sha256=payload_sha256(fields),
                           fields=fields)
            for index, fields in enumerate(delivery.rows, 1)], batch_size=BATCH)
        current.rows_seen += len(delivery.rows)
        current.rows_rejected += delivery.rejected
        current.columns = sorted(set(current.columns) | set(delivery.columns))
        current.declared_total = delivery.declared_total
        current.checkpoint = {'pages': pages + 1, 'cursor': delivery.cursor, 'anchor': anchor}
        current.content_sha256 = content_sha256
        current.heartbeat_at = timezone.now()
        current.save(update_fields=['rows_seen', 'rows_rejected', 'columns', 'declared_total', 'checkpoint',
                                    'content_sha256', 'heartbeat_at'])
        return current


def fail_check(check, code, *, columns=(), retry_after=None):
    """Record a failure. A read that already stored pages is partial, not empty.

    Only a transient failure passes ``retry_after`` and keeps its cursor.
    """
    with write_conflict_boundary(CheckConflict):
        source, current = _own_running(check)
        if columns:
            _save_findings([_schema_finding(source, current, columns, _last_applied(source))])
        partial = current.checkpoint.get('pages', 0) > 0
        # The wait a source asked for outlives this check, even when no page was stored.
        current.checkpoint = ({**current.checkpoint, 'cursor': ''} if retry_after is None else
                              {**current.checkpoint, 'retry_at': int(timezone.now().timestamp() + retry_after)})
        current.save(update_fields=['checkpoint'])
        return _finish(source, current, SourceCheck.PARTIAL if partial else SourceCheck.FAILED, code,
                       rows_seen=current.rows_seen)


def finish_if_duplicate(check, content_sha256, *, expected_total=None):
    """The same file under the same configuration is the same evidence, not a second observation.

    Stating the total for a file first compared without one adds evidence, so that is compared.
    """
    with write_conflict_boundary(CheckConflict):
        source, current = _own_running(check)
        last = _last_applied(source)
        if last is None or last.content_sha256 != content_sha256 or last.config_version != current.config_version:
            return None
        if last.declared_total is None and expected_total is not None:
            return None
        current.content_sha256 = content_sha256
        current.save(update_fields=['content_sha256'])
        return _finish(source, current, SourceCheck.DUPLICATE)


def complete_check(check):
    """Compare a fully staged delivery and apply it, or hold or fail it as a whole."""
    with write_conflict_boundary(CheckConflict):
        source, current = _own_running(check)
        return _complete(source, current, released=False)


def _complete(source, check, *, released):
    code = _blocked(source, check)
    if released and code == 'authorization_changed':
        code = ''  # Read under the earlier decision and released under a current one that covers the same scope.
    if code:
        return _finish(source, check, SourceCheck.FAILED, code)
    full = source.coverage == MonitoredSource.FULL
    previous = _last_applied(source)
    rows = list(check.rows.order_by('ordinal').values_list('record_key', 'payload_sha256', 'fields'))
    if check.declared_total is not None and check.declared_total != check.rows_seen + check.rows_rejected:
        # The whole read ended but does not add up, so resuming it cannot help.
        check.checkpoint = {**check.checkpoint, 'cursor': ''}
        check.save(update_fields=['checkpoint'])
        return _finish(source, check, SourceCheck.PARTIAL, 'incomplete_delivery', declared_total=check.declared_total,
                       rows_seen=check.rows_seen, rows_rejected=check.rows_rejected)
    if not rows and (full or check.rows_rejected):
        return _finish(source, check, SourceCheck.FAILED, 'no_usable_rows' if check.rows_rejected else 'empty_result')
    if rows and not set(source.field_map.values()) <= set(check.columns):
        _save_findings([_schema_finding(source, check, check.columns, previous)])
        return _finish(source, check, SourceCheck.FAILED, 'missing_columns')
    return _Comparison(source, check, rows, previous, full).run(released)


class _Comparison:
    """One in-transaction comparison of staged rows with the last applied state."""

    def __init__(self, source, check, rows, previous, full):
        self.source, self.check, self.previous, self.full = source, check, previous, full
        self.stored = {record.record_key: record for record in source.records.all()}
        versions = {}
        for key, payload, fields in rows:
            versions.setdefault(key, {})[payload] = fields
        # A key with contradictory rows is seen but not compared: neither version is chosen.
        self.conflicting = {key: sorted(found) for key, found in versions.items() if len(found) > 1}
        self.incoming = {key: next(iter(found.items())) for key, found in versions.items() if len(found) == 1}
        self.new = [key for key in self.incoming if key not in self.stored]
        self.changes = {key: list(field_changes(self.stored[key].fields, fields))
                        for key, (payload, fields) in self.incoming.items()
                        if key in self.stored and self.stored[key].payload_sha256 != payload}
        self.changed = [key for key, found in self.changes.items() if found]
        listed = [record for record in self.stored.values() if record.presence != ExternalRecord.REMOVED]
        self.listed_count = len(listed)
        self.missing = [record.record_key for record in listed if record.record_key not in versions] if full else []
        # Absence means something only when the delivery proves it is whole: it states its size and each
        # of those rows is a different accepted entry. A repeated or rejected row may stand for the missing
        # one, a file cut at a row boundary looks complete, and re-reading one file is one observation.
        self.proves_absence = (full and not check.rows_rejected and check.declared_total == len(versions)
                               and not (self._same_content() and previous.declared_total is not None))
        self.findings = []

    def run(self, released):
        check = self.check
        check.new_count, check.changed_count, check.missing_count = len(self.new), len(self.changed), len(self.missing)
        if not released:
            repeated = (self.source.checks.filter(state=SourceCheck.APPLIED, content_sha256=check.content_sha256)
                        .exclude(pk=self.previous.pk).exists() if check.content_sha256 and self.previous else False)
            code = 'older_content' if repeated and not self._same_content() else hold_reason(rows=check.rows_seen, rejected=check.rows_rejected, present=self.listed_count,
                               missing=len(self.missing), new=len(self.new), changed=len(self.changed), full=self.full)
            if code:
                check.save(update_fields=['new_count', 'changed_count', 'missing_count'])
                return _finish(self.source, check, SourceCheck.HELD, code, listed_before=self.listed_count,
                               new=len(self.new), changed=len(self.changed), missing=len(self.missing),
                               rejected=check.rows_rejected)
        self.catalog = CatalogIndex()
        self._delivery_findings()
        renamed = self._apply_new()
        self._apply_existing()
        self._apply_missing(renamed)
        _save_findings(self.findings)
        if not check.content_sha256:
            check.content_sha256 = digest(sorted((key, payload) for key, (payload, _fields) in self.incoming.items()))
        check.save(update_fields=['new_count', 'changed_count', 'missing_count', 'content_sha256'])
        # Superseded or applied staging is not evidence: findings and records keep what matters.
        self.source.checks.filter(state=SourceCheck.HELD, pk__lt=check.pk).update(
            state=SourceCheck.DISCARDED, failure_code='superseded')
        SourceCheckRow.objects.filter(source_check__source=self.source).delete()
        return _finish(self.source, check, SourceCheck.APPLIED)

    def _same_content(self):
        return bool(self.previous and self.check.content_sha256
                    and self.previous.content_sha256 == self.check.content_sha256)

    def _add(self, kind, severity, confidence, evidence, *, episode, record_key=''):
        self.findings.append(_finding(self.source, self.check, kind, severity, confidence, evidence,
                                      episode=episode, record_key=record_key))

    def _delivery_findings(self):
        previous, columns = self.previous, set(self.check.columns)
        if previous is not None and columns:
            before = set(previous.columns)
            # A short incremental delivery may simply omit columns.
            if columns - before or (self.full and before - columns):
                self.findings.append(_schema_finding(self.source, self.check, self.check.columns, previous))
        if self.conflicting:
            keys = sorted(self.conflicting)
            self._add('duplicate_key', 'medium', 'high', {'count': len(keys), 'record_keys': keys[:LISTED_KEYS]},
                      episode=self.conflicting)

    def _apply_new(self):
        """Create state for unseen keys and link a changed source key to the entry it replaced."""
        linked, matches = self._linked_keys(), {}
        records = []
        for key in self.new:
            payload, fields = self.incoming[key]
            matches[key] = match = self.catalog.match(fields)
            records.append(ExternalRecord(source=self.source, record_key=key, payload_sha256=payload, fields=fields,
                                          catalog_match=match.category, first_check=self.check, last_check=self.check,
                                          changed_check=self.check))
        ExternalRecord.objects.bulk_create(records, batch_size=BATCH)
        if self.previous is None:
            # Everything is "new" to an empty baseline; one summary replaces thousands of alerts.
            counts = Counter(match.category for match in matches.values())
            unmatched = sorted(key for key, match in matches.items() if match.category == 'none')
            self._add('baseline', 'low', 'high', {
                'entries': len(self.new), 'matches': dict(sorted(counts.items())),
                'unmatched_sample': unmatched[:LISTED_KEYS]}, episode=self.check.pk)
            return {}
        for key in self.new:
            payload, fields = self.incoming[key]
            match, old = matches[key], linked.get(key)
            evidence = {'record': fields, 'catalog': match.as_evidence()}
            if old is not None:
                self._add('registration_changed', 'high', 'medium', {
                    **evidence, 'basis': 'attribute_link', 'before': self.stored[old].fields,
                    'changes': {'record_id': [self.stored[old].fields.get('record_id', ''), fields['record_id']]}},
                    episode=[payload, self.stored[old].payload_sha256, self.stored[old].changed_check_id], record_key=key)
            elif match.category == 'conflict':
                self._conflict(key, payload, fields, match)
            elif match.category != 'identifier':
                direct = match.category == 'none' and bool(comparable(fields.get('irc', '')))
                confidence = 'high' if direct else 'medium' if match.category == 'none' else 'low'
                self._add('new_entry', 'medium', confidence, {
                    **evidence, 'basis': 'no_catalog_match' if match.category == 'none' else 'possible_catalog_match'},
                    episode=[payload, 0], record_key=key)
        return {old: key for key, old in linked.items()}

    def _linked_keys(self):
        """New key -> replaced key, only when the attributes identify exactly one of each."""
        def unique(pairs):
            groups = {}
            for identity, key in pairs:
                if identity is not None:
                    groups.setdefault(identity, []).append(key)
            return {identity: keys[0] for identity, keys in groups.items() if len(keys) == 1}
        if not self.proves_absence:
            return {}
        gone = unique((identity_key(self.stored[key].fields), key) for key in self.missing)
        fresh = unique((identity_key(self.incoming[key][1]), key) for key in self.new)
        return {fresh[identity]: gone[identity] for identity in fresh.keys() & gone.keys()}

    def _conflict(self, key, payload, fields, match):
        self._add('catalog_conflict', 'medium', 'medium', {'record': fields, 'catalog': match.as_evidence(),
                                                           'basis': 'shared_identifier'},
                  episode=[payload, match.as_evidence()], record_key=key)

    def _apply_existing(self):
        updated, seen, categories = [], [], {}
        for key, (payload, fields) in self.incoming.items():
            record = self.stored.get(key)
            if record is None:
                continue
            seen.append(record.pk)
            match = self.catalog.match(fields)
            removed = record.presence == ExternalRecord.REMOVED
            episode = [payload, record.payload_sha256, record.changed_check_id]
            if self.changes.get(key):
                for kind, severity, confidence, changes in self.changes[key]:
                    old = self.catalog.match(record.fields) if kind == 'registration_changed' else Match('none')
                    self._add(kind, severity, confidence, {
                        'record': fields, 'before': record.fields, 'changes': changes, 'catalog': match.as_evidence(),
                        'previous_catalog': old.as_evidence(),
                        'basis': 'direct_value' if confidence == 'high' else 'value_missing_or_unmapped'},
                        episode=episode, record_key=key)
                if match.category == 'conflict':
                    self._conflict(key, payload, fields, match)
            if removed:
                self._add('reappeared', 'low', 'high', {'record': fields, 'catalog': match.as_evidence()},
                          episode=episode, record_key=key)
            if (record.fields != fields or record.presence != ExternalRecord.PRESENT
                    or record.missing_checks or record.catalog_match != match.category):
                if self.changes.get(key) or removed:
                    record.changed_check = self.check
                record.payload_sha256, record.fields, record.catalog_match = payload, fields, match.category
                record.presence, record.missing_checks = ExternalRecord.PRESENT, 0
                updated.append(record)
        ExternalRecord.objects.bulk_update(updated, ['payload_sha256', 'fields', 'catalog_match', 'presence',
                                                     'missing_checks', 'changed_check'], batch_size=BATCH)
        for start in range(0, len(seen), BATCH):
            ExternalRecord.objects.filter(pk__in=seen[start:start + BATCH]).update(last_check=self.check)

    def _apply_missing(self, renamed):
        if not self.proves_absence:
            return
        updated = []
        for key in self.missing:
            record = self.stored[key]
            record.missing_checks += 1
            if key in renamed or record.missing_checks >= REMOVAL_CONFIRMATIONS:
                if key not in renamed:
                    self._add('removed', 'medium', 'medium', {
                        'before': record.fields, 'catalog': self.catalog.match(record.fields).as_evidence(),
                        'last_seen_check': record.last_check_id, 'absent_checks': record.missing_checks,
                        'basis': 'repeated_absence'}, episode=[record.payload_sha256, record.changed_check_id],
                        record_key=key)
                record.presence, record.changed_check = ExternalRecord.REMOVED, self.check
            else:
                record.presence = ExternalRecord.MISSING
            updated.append(record)
        ExternalRecord.objects.bulk_update(updated, ['presence', 'missing_checks', 'changed_check'], batch_size=BATCH)


def decide_held(*, actor, check_id, decision, reason, session_auth_hash=None):
    """Apply or discard a held check. Applying still compares and alerts; it publishes nothing."""
    require_staff(actor, VIEW, REVIEW)
    if decision not in ('release', 'discard') or not valid_review_reason(reason):
        raise CheckConflict('تصمیم یا دلیل معتبر نیست.')
    with write_conflict_boundary(CheckConflict):
        recheck_actor(actor, (VIEW, REVIEW), session_auth_hash=session_auth_hash, lock=True)
        source_id = SourceCheck.objects.values_list('source_id', flat=True).get(pk=check_id)
        source = MonitoredSource.objects.select_for_update().get(pk=source_id)
        check = SourceCheck.objects.select_for_update().get(pk=check_id)
        if check.state != SourceCheck.HELD:
            raise CheckConflict('این بررسی دیگر در انتظار تصمیم نیست.')
        if source.checks.filter(state=SourceCheck.RUNNING).exists():
            raise CheckConflict('بررسی دیگری در حال اجراست؛ پس از پایان آن دوباره تلاش کنید.')
        code = check.failure_code
        if decision == 'discard':
            _finish(source, check, SourceCheck.DISCARDED, code)
        else:
            check = _complete(source, check, released=True)
        SourceRegistryChange.objects.create(
            source=source, source_check=check, action='hold_released' if decision == 'release' else 'hold_discarded',
            before={'state': SourceCheck.HELD, 'code': code}, after={'state': check.state, 'code': check.failure_code},
            reason=reason.strip(), changed_by=actor)
        return check



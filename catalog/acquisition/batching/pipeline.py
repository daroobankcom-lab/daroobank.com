"""Per-record processing, conflict finalisation and resumable five-record batches.

Never approves, publishes or merges. Output is staging files and a checkpoint only.
"""
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from ..adapters.base import SourceFormatError
from ..matching.identity import IdentityOutcome, PACKAGE_FIELDS, classify
from ..normalization.irc import irc_key
from ..normalization.price import parse_amount  # noqa: F401  (re-exported for callers)
from ..validation.quality import Quality, STAGING_PRODUCT_FIELDS, validate_price, validate_product
from . import checkpoint as cp

DEFAULT_BATCH_SIZE = 5
PRICE_FIELDS = ('amount', 'currency', 'category', 'unit', 'effective_date', 'source_published_date')
PRICE_CSV = ('source_record_id', 'irc', 'manufacturer', 'strength', 'dosage_form', 'package_description',
             'amount', 'currency', 'category', 'unit', 'effective_date', 'source_published_date')
PRODUCT_OK = (Quality.VALID, Quality.VALID_WITH_WARNINGS)
PRICE_OK = (Quality.VALID, Quality.VALID_WITH_WARNINGS)


def payload_sha256(fields):
    return hashlib.sha256(json.dumps(fields, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()


def _product_from(fields):
    return {k: fields.get(k, '') for k in STAGING_PRODUCT_FIELDS + ('generic_name', 'atc_code', 'route', 'package_quantity')}


def process_record(raw, *, source_url, authorized, existing_products, duplicate_ids):
    """Classify one raw record. Pure: no writes. Returns a JSON-serialisable result dict."""
    fields = raw.fields
    sha = payload_sha256(fields)
    product = _product_from(fields)
    result = {'source_record_id': raw.source_record_id, 'line': raw.line, 'payload_sha256': sha,
              'product': product, 'product_quality': None, 'product_problems': [], 'product_warnings': [],
              'identity_outcome': None, 'matched_source_record_ids': [], 'suggestions': [],
              'price': None, 'price_quality': None, 'price_problems': [], 'rial': None,
              'clinical_status': 'not_started'}
    if raw.source_record_id in duplicate_ids:
        result.update(identity_outcome=IdentityOutcome.IDENTITY_CONFLICT.value,
                      product_quality=Quality.IDENTITY_CONFLICT.value,
                      product_problems=['source_record_id appears more than once in the export'])
        return result
    quality, problems, warnings = validate_product(product, source_url=source_url, authorized=authorized)
    result.update(product_quality=quality.value, product_problems=problems, product_warnings=warnings)
    if quality in PRODUCT_OK:
        outcome, matched, suggestions = classify(product, existing_products)
        result['identity_outcome'] = outcome.value
        result['matched_source_record_ids'] = [m.get('source_record_id') or f"catalog:{m.get('irc', '')}" for m in matched]
        result['suggestions'] = [{'source_record_id': s['record'].get('source_record_id') or f"catalog:{s['record'].get('irc', '')}",
                                  'similarity': s['similarity']} for s in suggestions]
        if outcome in (IdentityOutcome.IDENTITY_CONFLICT, IdentityOutcome.AMBIGUOUS):
            result['product_quality'] = Quality.IDENTITY_CONFLICT.value
    if any(fields.get(f) for f in PRICE_FIELDS):
        price_row = {k: fields.get(k, '') for k in PRICE_FIELDS}
        pq, pproblems, rial = validate_price(price_row, authorized=authorized)
        result.update(price=price_row, price_quality=pq.value, price_problems=pproblems, rial=rial)
    return result


def finalize_price_conflicts(results):
    """Same product identity, category, unit, currency and effective date with different amounts → conflict.

    Both observations are kept and flagged; nothing is chosen between them.
    """
    groups = {}
    for r in results:
        if r.get('price') and r.get('price_quality') in ('VALID', 'VALID_WITH_WARNINGS'):
            p = r['price']
            key = (irc_key(r['product']['irc']), *(r['product'][f] for f in PACKAGE_FIELDS),
                   p['category'], p['unit'], p['currency'], p['effective_date'])
            groups.setdefault(key, []).append(r)
    for members in groups.values():
        if len({m['rial'] for m in members}) > 1:
            for m in members:
                m['price_quality'] = Quality.PRICE_CONFLICT.value
                m['price_problems'] = list(m['price_problems']) + ['conflicting amounts for the same effective date']
    return results


def _safe_name(key):
    return hashlib.sha256(key.encode('utf-8')).hexdigest()


def _write_outputs(staging, state, records_dir):
    staging = Path(staging)
    results = []
    for entry in state['processed'].values():
        results.append(json.loads((records_dir / (_safe_name(entry['key']) + '.json')).read_text(encoding='utf-8')))
    results.sort(key=lambda r: (r['source_record_id'], r['payload_sha256']))
    finalize_price_conflicts(results)
    product_rows, price_rows, review = [], [], []
    for r in results:
        pq = r['product_quality']
        # Stage new presentations and fuzzy suggestions (both reviewed by a person, never merged).
        # Exact duplicates are only counted; identity conflicts and ambiguous matches are held back.
        stageable = r['identity_outcome'] in (IdentityOutcome.NEW.value, IdentityOutcome.POTENTIAL_DUPLICATE.value)
        if pq in ('VALID', 'VALID_WITH_WARNINGS') and stageable:
            product_rows.append({k: r['product'].get(k, '') for k in STAGING_PRODUCT_FIELDS})
        # A price observation may attach to an already-known presentation (exact duplicate) because
        # historical observations are kept. Conflicting or ambiguous identity holds the price back too.
        price_identity_ok = r['identity_outcome'] in (IdentityOutcome.NEW.value,
                                                      IdentityOutcome.POTENTIAL_DUPLICATE.value,
                                                      IdentityOutcome.EXACT_DUPLICATE.value)
        if (r.get('price') and r['price_quality'] in ('VALID', 'VALID_WITH_WARNINGS')
                and pq in ('VALID', 'VALID_WITH_WARNINGS') and price_identity_ok):
            price_rows.append({'source_record_id': r['source_record_id'], **{k: r['product'].get(k, '') for k in ('irc', 'manufacturer', 'strength', 'dosage_form', 'package_description')},
                               **{k: r['price'][k] for k in PRICE_FIELDS if k in ('amount', 'currency', 'category', 'unit', 'effective_date', 'source_published_date')}})
        identity_clean = r['identity_outcome'] in (None, IdentityOutcome.NEW.value, IdentityOutcome.EXACT_DUPLICATE.value)
        price_clean = (not r.get('price')) or r['price_quality'] == 'VALID'
        if pq != 'VALID' or not identity_clean or not price_clean:
            review.append({'source_record_id': r['source_record_id'], 'line': r['line'],
                           'product_quality': pq, 'price_quality': r['price_quality'],
                           'identity_outcome': r['identity_outcome'],
                           'problems': r['product_problems'] + r['price_problems'],
                           'warnings': r['product_warnings'], 'suggestions': r['suggestions']})
    staging.mkdir(parents=True, exist_ok=True)
    with open(staging / 'product_candidates.csv', 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=STAGING_PRODUCT_FIELDS)
        w.writeheader()
        w.writerows(product_rows)
    with open(staging / 'price_candidates.csv', 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=PRICE_CSV, extrasaction='ignore')
        w.writeheader()
        w.writerows(price_rows)
    with open(staging / 'review_queue.jsonl', 'w', encoding='utf-8') as fh:
        for item in review:
            fh.write(json.dumps(item, ensure_ascii=False, sort_keys=True) + '\n')
    counts = Counter(r['product_quality'] for r in results)
    report = {'processed': len(results), 'product_quality': dict(sorted(counts.items())),
              'identity_outcome': dict(sorted(Counter(r['identity_outcome'] or 'not_evaluated' for r in results).items())),
              'price_quality': dict(sorted(Counter(r['price_quality'] for r in results if r.get('price')).items())),
              'staged_product_candidates': len(product_rows), 'staged_price_candidates': len(price_rows),
              'review_queue': len(review), 'clinical_drafts_prepared': 0,
              'source': state['source'], 'declared_total': state['source']['declared_total'],
              'coverage': ('verifiable' if state['source']['declared_total'] is not None else 'not measurable')}
    (staging / 'run_report.json').write_text(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=1), encoding='utf-8')
    return report


def run_batches(*, adapter, checkpoint_path, staging_dir, batch_size=DEFAULT_BATCH_SIZE, max_batches=1,
                external_products=(), stop_after_records=None):
    """Process up to ``max_batches`` batches. Resumes an open batch; never reprocesses a finished record."""
    if batch_size != DEFAULT_BATCH_SIZE:
        raise ValueError('the pilot batch size is fixed at 5 presentations')
    manifest = adapter.manifest
    manifest_dict = {'source_key': manifest.source_key, 'source_url': manifest.source_url,
                     'source_revision': manifest.source_revision, 'declared_total': manifest.declared_total,
                     'authorization_ref': manifest.authorization_ref}
    state = cp.load(checkpoint_path, manifest_dict, batch_size)
    records_dir = Path(staging_dir) / 'records'
    records_dir.mkdir(parents=True, exist_ok=True)
    raw = list(adapter.iter_records())
    if manifest.declared_total is not None and manifest.declared_total != len(raw):
        raise SourceFormatError('record count differs from the declared total; run stopped before staging')
    ids = Counter(r.source_record_id for r in raw)
    duplicate_ids = {k for k, v in ids.items() if v > 1}
    by_key = {}
    for r in raw:
        by_key[cp.record_key(r.source_record_id, payload_sha256(r.fields))] = r
    processed_now = 0
    batches_run = 0
    # Accepted, unique presentations so far: identity checks see earlier records in the same run.
    accepted = list(external_products) + [dict(json.loads((records_dir / (_safe_name(e['key']) + '.json')).read_text(encoding='utf-8'))['product'],
                     source_record_id=e['source_record_id'])
                for e in state['processed'].values()
                if e.get('identity_outcome') == IdentityOutcome.NEW.value
                and e.get('product_quality') in ('VALID', 'VALID_WITH_WARNINGS')]
    failures = state['failures']
    failed_this_run = set()  # a record that fails is retried by the next run, not in a loop here
    while batches_run < max_batches:
        open_batch = state['batches'][-1] if state['batches'] and state['batches'][-1]['status'] == 'open' else None
        if open_batch is None:
            pending = [k for k in by_key if k not in state['processed'] and k not in failed_this_run]
            if not pending:
                break
            open_batch = {'batch_no': len(state['batches']) + 1, 'status': 'open', 'items': pending[:batch_size]}
            state['batches'].append(open_batch)
            cp.save(checkpoint_path, state)
        for key in open_batch['items']:
            if key in state['processed']:
                continue
            if stop_after_records is not None and processed_now >= stop_after_records:
                raise KeyboardInterrupt('simulated interruption for resume testing')
            raw_record = by_key[key]
            try:
                result = process_record(raw_record, source_url=manifest.source_url, authorized=_authorized(adapter),
                                        existing_products=accepted, duplicate_ids=duplicate_ids)
            except Exception as exc:  # per-record isolation; never echo source values
                f = failures.setdefault(key, {'attempts': 0, 'last_error': ''})
                f['attempts'] += 1
                f['last_error'] = type(exc).__name__
                failed_this_run.add(key)
                cp.save(checkpoint_path, state)
                continue
            (records_dir / (_safe_name(key) + '.json')).write_text(
                json.dumps({'key': key, **result}, ensure_ascii=False, sort_keys=True, indent=1), encoding='utf-8')
            state['processed'][key] = {'key': key, 'batch_no': open_batch['batch_no'],
                                       'source_record_id': result['source_record_id'],
                                       'product_quality': result['product_quality'],
                                       'identity_outcome': result['identity_outcome'],
                                       'price_quality': result['price_quality']}
            failures.pop(key, None)
            if result['identity_outcome'] == IdentityOutcome.NEW.value and result['product_quality'] in ('VALID', 'VALID_WITH_WARNINGS'):
                accepted.append(dict(result['product'], source_record_id=result['source_record_id']))
            processed_now += 1
            cp.save(checkpoint_path, state)
        open_batch['status'] = 'complete'
        cp.save(checkpoint_path, state)
        batches_run += 1
    report = _write_outputs(staging_dir, state, records_dir)
    report['discovered'] = len(by_key)
    report['processed_total'] = len(state['processed'])
    report['pending'] = len(by_key) - len(state['processed'])
    report['failures'] = len(failures)
    report['batches_completed'] = sum(1 for b in state['batches'] if b['status'] == 'complete')
    report['last_checkpoint_batch'] = state['batches'][-1]['batch_no'] if state['batches'] else 0
    (Path(staging_dir) / 'run_report.json').write_text(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=1), encoding='utf-8')
    return report


def _authorized(adapter):
    return bool(getattr(adapter.manifest, 'authorization_ref', ''))

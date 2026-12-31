import json
import unittest
from pathlib import Path

from catalog.acquisition.adapters.base import SourceFormatError
from catalog.acquisition.adapters.owner_export import OwnerExportAdapter, load_manifest
from catalog.acquisition.batching import checkpoint as cp
from catalog.acquisition.batching import pipeline

from .helpers import FIXTURE, make_manifest, workdir


def adapter_for(directory, csv_path=FIXTURE, **overrides):
    manifest = load_manifest(make_manifest(Path(directory) / 'manifest.json', **overrides))
    return OwnerExportAdapter(manifest, csv_path)


class FiveRecordBatches(unittest.TestCase):
    def setUp(self):
        self.dir = Path(workdir())
        self.ckpt = self.dir / 'state' / 'checkpoint.json'
        self.staging = self.dir / 'staging'

    def run_once(self, **kwargs):
        return pipeline.run_batches(adapter=adapter_for(self.dir), checkpoint_path=self.ckpt,
                                    staging_dir=self.staging, **kwargs)

    def test_first_batch_is_exactly_five_records_and_checkpointed(self):
        report = self.run_once(max_batches=1)
        state = json.loads(self.ckpt.read_text(encoding='utf-8'))
        self.assertEqual(len(state['batches']), 1)
        self.assertEqual(len(state['batches'][0]['items']), 5)
        self.assertEqual(state['batches'][0]['status'], 'complete')
        self.assertEqual(report['processed_total'], 5)
        self.assertEqual(report['pending'], 2)
        self.assertEqual(report['coverage'], 'verifiable')

    def test_second_run_resumes_without_reprocessing(self):
        self.run_once(max_batches=1)
        before = self.ckpt.read_text(encoding='utf-8')
        report = self.run_once(max_batches=1)
        self.assertEqual(report['processed_total'], 7)
        self.assertEqual(report['pending'], 0)
        state = json.loads(self.ckpt.read_text(encoding='utf-8'))
        self.assertEqual([len(b['items']) for b in state['batches']], [5, 2])
        self.assertNotEqual(before, self.ckpt.read_text(encoding='utf-8'))

    def test_rerun_after_complete_is_idempotent(self):
        self.run_once(max_batches=5)
        first = (self.staging / 'product_candidates.csv').read_text(encoding='utf-8')
        state_first = self.ckpt.read_text(encoding='utf-8')
        report = self.run_once(max_batches=5)
        self.assertEqual(report['pending'], 0)
        self.assertEqual(first, (self.staging / 'product_candidates.csv').read_text(encoding='utf-8'))
        self.assertEqual(state_first, self.ckpt.read_text(encoding='utf-8'))

    def test_interrupted_batch_resumes_without_duplication(self):
        with self.assertRaises(KeyboardInterrupt):
            self.run_once(max_batches=1, stop_after_records=3)
        state = json.loads(self.ckpt.read_text(encoding='utf-8'))
        self.assertEqual(len(state['processed']), 3)
        self.assertEqual(state['batches'][-1]['status'], 'open')
        report = self.run_once(max_batches=5)
        self.assertEqual(report['processed_total'], 7)
        state = json.loads(self.ckpt.read_text(encoding='utf-8'))
        keys = [k for b in state['batches'] for k in b['items']]
        self.assertEqual(len(keys), len(set(keys)))  # no record appears in two batches
        self.assertEqual(len(state['processed']), 7)

    def test_changed_revision_refuses_to_resume_silently(self):
        self.run_once(max_batches=1)
        other = adapter_for(self.dir, source_revision='synthetic-r2')
        with self.assertRaises(cp.CheckpointError):
            pipeline.run_batches(adapter=other, checkpoint_path=self.ckpt, staging_dir=self.staging)

    def test_declared_total_mismatch_stops_before_staging(self):
        adapter = adapter_for(self.dir, declared_total=99)
        with self.assertRaises(SourceFormatError):
            pipeline.run_batches(adapter=adapter, checkpoint_path=self.ckpt, staging_dir=self.staging)
        self.assertFalse((self.staging / 'product_candidates.csv').exists())

    def test_batch_size_fixed_at_five(self):
        with self.assertRaises(ValueError):
            self.run_once(batch_size=3)

    def test_partial_source_failure_is_recorded_and_retryable(self):
        original = pipeline.process_record
        calls = {'n': 0}

        def flaky(raw, **kw):
            if raw.source_record_id == 'SYN-0002':
                calls['n'] += 1
                raise RuntimeError('simulated transient fault with source value 150')
            return original(raw, **kw)

        pipeline.process_record = flaky
        try:
            report = self.run_once(max_batches=5)
        finally:
            pipeline.process_record = original
        state = json.loads(self.ckpt.read_text(encoding='utf-8'))
        self.assertEqual(calls['n'], 1)
        self.assertEqual(report['failures'], 1)
        self.assertEqual(state['failures'][next(k for k in state['failures'])]['last_error'], 'RuntimeError')
        self.assertNotIn('150', json.dumps(state['failures'], ensure_ascii=False))  # no echoed source values
        self.assertEqual(report['pending'], 1)
        # Retry succeeds without duplicating the other records.
        report = self.run_once(max_batches=5)
        self.assertEqual(report['failures'], 0)
        self.assertEqual(report['processed_total'], 7)

    def test_complete_vs_incomplete_classification(self):
        report = self.run_once(max_batches=1)
        self.assertEqual(report['pending'], 2)
        self.assertNotEqual(report['pending'], 0)
        report = self.run_once(max_batches=5)
        self.assertEqual(report['pending'], 0)

    def test_duplicate_source_record_id_flagged_not_staged(self):
        csv_path = Path(self.dir) / 'dup.csv'
        header = FIXTURE.read_text(encoding='utf-8').splitlines()[0]
        row = FIXTURE.read_text(encoding='utf-8').splitlines()[1]
        csv_path.write_text('\n'.join([header, row, row.replace('SYN1001', 'SYN7777')]) + '\n', encoding='utf-8')
        adapter = adapter_for(self.dir, csv_path=csv_path, declared_total=2)
        pipeline.run_batches(adapter=adapter, checkpoint_path=self.ckpt, staging_dir=self.staging)
        staged = (self.staging / 'product_candidates.csv').read_text(encoding='utf-8')
        self.assertNotIn('SYN-0001', staged)
        review = (self.staging / 'review_queue.jsonl').read_text(encoding='utf-8')
        self.assertIn('appears more than once', review)

    def test_outputs_contain_no_approval_or_publication_fields(self):
        self.run_once(max_batches=5)
        text = ''.join(p.read_text(encoding='utf-8') for p in self.staging.glob('*') if p.is_file())
        for forbidden in ('"approved"', '"published"', 'publish_allowed": true', 'approved_price'):
            self.assertNotIn(forbidden, text)
        report = json.loads((self.staging / 'run_report.json').read_text(encoding='utf-8'))
        self.assertEqual(report['clinical_drafts_prepared'], 0)

    def test_external_duplicate_of_catalog_record_not_restaged(self):
        existing = [{'irc': 'SYN1001', 'name_fa': 'فرآورده آزمایشی الف', 'manufacturer': 'ManufacturerOne',
                     'strength': '10 mg', 'dosage_form': 'tablet', 'route': 'oral',
                     'package_description': 'جعبه ۳۰ عددی', 'package_quantity': '30'}]
        report = pipeline.run_batches(adapter=adapter_for(self.dir), checkpoint_path=self.ckpt,
                                      staging_dir=self.staging, max_batches=5, external_products=existing)
        staged = (self.staging / 'product_candidates.csv').read_text(encoding='utf-8')
        self.assertNotIn('SYN-0001', staged)
        self.assertEqual(report['failures'], 0)  # a silent per-record failure would hide the duplicate
        self.assertEqual(report['identity_outcome'].get('exact_duplicate'), 1)  # counted, not re-staged

    def test_checkpoint_write_is_atomic_replace(self):
        self.run_once(max_batches=1)
        self.assertFalse(self.ckpt.with_suffix('.json.tmp').exists())


class StagingPolicy(unittest.TestCase):
    def setUp(self):
        self.dir = Path(workdir())

    def test_potential_duplicate_is_staged_for_review_but_conflicts_held(self):
        report = pipeline.run_batches(adapter=adapter_for(self.dir), checkpoint_path=self.dir / 'cp.json',
                                      staging_dir=self.dir / 'out', max_batches=5)
        staged = (self.dir / 'out' / 'product_candidates.csv').read_text(encoding='utf-8')
        self.assertIn('SYN-0005', staged)          # fuzzy suggestion: staged, reviewed, never merged
        self.assertNotIn('SYN-0004', staged)       # same IRC, different package: held back
        review = (self.dir / 'out' / 'review_queue.jsonl').read_text(encoding='utf-8')
        self.assertIn('SYN-0004', review)
        self.assertIn('SYN-0007', review)
        self.assertEqual(report['staged_product_candidates'], 5)

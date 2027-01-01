import csv
import json
import unittest
from pathlib import Path

from catalog.acquisition.batching import pipeline
from catalog.acquisition.adapters.owner_export import OwnerExportAdapter, load_manifest

from .helpers import make_manifest, workdir

HEADER = ('source_record_id,name_fa,name_en,generic_name,manufacturer,strength,dosage_form,route,'
          'package_description,package_quantity,irc,atc_code,amount,currency,category,unit,effective_date,'
          'source_published_date')


def run(rows, directory=None):
    d = Path(directory or workdir())
    csv_path = d / 'prices.csv'
    csv_path.write_text('\n'.join([HEADER] + rows) + '\n', encoding='utf-8')
    manifest = load_manifest(make_manifest(d / 'm.json', declared_total=len(rows)))
    report = pipeline.run_batches(adapter=OwnerExportAdapter(manifest, csv_path), checkpoint_path=d / 'cp.json',
                                  staging_dir=d / 'out', max_batches=5)
    return report, d / 'out', d


BASE = 'S{n},فرآورده,Syn,G,M1,10 mg,tablet,oral,جعبه ۳۰,30,{irc},X00,{amount},{cur},official_consumer,package,{eff},2025-12-01'


class PricingPipeline(unittest.TestCase):
    def test_observation_staged_but_never_approved(self):
        _, out, _ = run([BASE.format(n=1, irc='SYN91001', amount='120', cur='TOMAN', eff='2026-01-01')])
        with (out / 'price_candidates.csv').open(encoding='utf-8') as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['amount'], '120')
        self.assertEqual(rows[0]['currency'], 'TOMAN')
        self.assertNotIn('status', rows[0])

    def test_currency_ambiguity_not_staged(self):
        report, out, _ = run([BASE.format(n=1, irc='SYN91001', amount='120', cur='', eff='2026-01-01')])
        self.assertEqual(report['staged_price_candidates'], 0)
        review = (out / 'review_queue.jsonl').read_text(encoding='utf-8')
        self.assertIn('currency must be explicitly', review)

    def test_missing_effective_date_stays_blank(self):
        _, out, _ = run([BASE.format(n=1, irc='SYN91001', amount='120', cur='TOMAN', eff='')])
        with (out / 'price_candidates.csv').open(encoding='utf-8') as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(rows[0]['effective_date'], '')

    def test_old_and_new_observations_both_kept_no_overwrite(self):
        rows = [BASE.format(n=1, irc='SYN9001', amount='120', cur='TOMAN', eff='2026-01-01'),
                BASE.format(n=2, irc='SYN9001', amount='150', cur='TOMAN', eff='2026-06-01')]
        report, out, _ = run(rows)
        self.assertEqual(report['staged_price_candidates'], 2)
        self.assertEqual(report['price_quality'].get('PRICE_CONFLICT'), None)

    def test_same_effective_date_different_amount_is_conflict(self):
        rows = [BASE.format(n=1, irc='SYN9001', amount='120', cur='TOMAN', eff='2026-01-01'),
                BASE.format(n=2, irc='SYN9001', amount='130', cur='TOMAN', eff='2026-01-01')]
        report, out, _ = run(rows)
        self.assertEqual(report['price_quality'].get('PRICE_CONFLICT'), 2)
        review = (out / 'review_queue.jsonl').read_text(encoding='utf-8')
        self.assertIn('conflicting amounts', review)

    def test_unauthorized_source_stages_nothing(self):
        from catalog.acquisition.adapters.base import SourceNotAuthorized
        d = Path(workdir())
        with self.assertRaises(SourceNotAuthorized):
            load_manifest(make_manifest(d / 'm.json', authorization_ref=''))

    def test_no_threshold_or_anomaly_constant_invented(self):
        source = Path(pipeline.__file__).read_text(encoding='utf-8') + Path(
            pipeline.__file__).parent.parent.joinpath('validation', 'quality.py').read_text(encoding='utf-8')
        for word in ('ANOMALY', 'THRESHOLD_PERCENT', 'change_percent', 'approve_price', 'publish('):
            self.assertNotIn(word, source)

    def test_no_automatic_publication_path(self):
        _, out, _ = run([BASE.format(n=1, irc='SYN91001', amount='120', cur='TOMAN', eff='2026-01-01')])
        report = json.loads((out / 'run_report.json').read_text(encoding='utf-8'))
        self.assertEqual(report['staged_price_candidates'], 1)
        self.assertNotIn('published', json.dumps(report).lower().replace('published_', ''))

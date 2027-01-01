"""What a delivery may and may not be reported as; every row is synthetic."""
import io
import re
from pathlib import Path

from django.test import SimpleTestCase, TestCase

from catalog.models import ProductPresentation

from .intelligence.checks import CheckConflict, decide_held
from .intelligence.models import ExternalRecord, SourceCheck, SourceCheckRow, SourceFinding
from .intelligence.runner import run_file_check
from .test_intelligence_support import REASON, IntelligenceFixture, entries, entry, json_file

CATALOG_SOURCE = {'source_name': 'ثبت دستی ساختگی', 'source_url': 'https://catalog.example.test/'}


class AdvisoryBoundaryTests(SimpleTestCase):
    def test_only_the_match_module_reads_the_catalog_and_nothing_writes_it(self):
        modules = {path.name: path.read_text(encoding='utf-8')
                   for path in (Path(__file__).parent / 'intelligence').glob('*.py')}
        self.assertIn('checks.py', modules)
        for name, text in modules.items():
            with self.subTest(module=name):
                imports = re.findall(r'(?:from|import) (?:catalog|pricing|clinical)[^\n]*', text)
                allowed = {'from catalog.normalization import normalize_search'}
                if name == 'catalog_match.py':
                    allowed = {'from catalog.models import ProductPresentation'}
                    self.assertNotRegex(text, r'\.(save|create|update|delete|bulk_\w+|get_or_create|update_or_create)\(')
                self.assertLessEqual(set(imports), allowed)
                # No indirect route around the import rule either.
                self.assertNotRegex(text, r'get_model\(|import_module|__import__|\.cursor\(|\.raw\(|RawSQL|\.extra\(|call_command')


class DetectionTests(IntelligenceFixture, TestCase):
    def check(self, records, source=None, **envelope):
        return run_file_check(actor=self.admin, source_id=(source or self.source).pk, file=json_file(records, **envelope))

    def applied(self, records, **envelope):
        check = self.check(records, **envelope)
        self.assertEqual((check.state, check.failure_code), (SourceCheck.APPLIED, ''))
        return check

    def kinds(self, check):
        return sorted(check.findings.values_list('kind', flat=True))

    def test_first_check_is_one_baseline_and_not_thousands_of_new_medicines(self):
        check = self.applied(entries(12))
        self.assertEqual(self.kinds(check), ['baseline'])
        self.assertEqual(check.findings.get().evidence['matches'], {'none': 12})
        self.assertEqual(self.source.records.count(), 12)
        self.assertFalse(SourceCheckRow.objects.exists())

    def test_new_entry_is_reported_once_with_evidence_and_never_becomes_a_medicine(self):
        self.applied(entries(10))
        check = self.applied(entries(11))
        finding = check.findings.get()
        self.assertEqual((finding.kind, finding.confidence, finding.suggested_action),
                         ('new_entry', 'high', 'consider_manual_entry'))
        self.assertEqual(finding.evidence['record']['name_fa'], 'داروی ساختگی 11')
        self.assertEqual(finding.evidence['official_url'], self.source.official_url)
        self.assertEqual(self.kinds(self.applied(list(reversed(entries(11))))), [])
        self.assertFalse(ProductPresentation.objects.exists())

    def test_entry_already_in_the_catalog_is_not_reported_as_new(self):
        product = ProductPresentation.objects.create(
            name_fa='داروی ساختگی 11', manufacturer='سازنده الف', strength='10 mg', dosage_form='قرص',
            irc=f'{11:016d}', package_description='30', **CATALOG_SOURCE)
        before = ProductPresentation.objects.filter(pk=product.pk).values().get()
        self.applied(entries(10))
        self.assertEqual(self.kinds(self.applied(entries(11))), [])
        conflicting = [*entries(11), entry(12, irc=f'{11:016d}', strength='20 mg')]
        finding = self.applied(conflicting).findings.get()
        self.assertEqual(finding.kind, 'catalog_conflict')
        self.assertEqual(finding.evidence['catalog']['presentation_ids'], [product.pk])
        self.assertEqual(ProductPresentation.objects.filter(pk=product.pk).values().get(), before)

    def test_similar_name_only_lowers_the_confidence_of_a_new_entry(self):
        ProductPresentation.objects.create(name_fa='داروی ساختگی 11', manufacturer='سازنده دیگر', strength='5 mg',
                                           dosage_form='شربت', package_description='1', **CATALOG_SOURCE)
        self.applied(entries(10))
        finding = self.applied(entries(11)).findings.get()
        self.assertEqual((finding.kind, finding.confidence), ('new_entry', 'low'))
        self.assertEqual(finding.evidence['catalog']['category'], 'possible')

    def test_each_kind_of_meaningful_change_is_reported_separately(self):
        for changes, kind in (({'irc': '9' * 16}, 'registration_changed'), ({'name': 'نام تازه'}, 'brand_changed'),
                              ({'maker': 'سازنده ب'}, 'manufacturer_changed'), ({'pack': '60'}, 'details_changed'),
                              ({'state': 'suspended'}, 'status_changed')):
            with self.subTest(kind=kind):
                source = self.make_source(kind.replace('_', '-'))
                self.check(entries(10), source)
                changed = entries(10)
                changed[0].update(changes)
                check = self.check(changed, source)
                self.assertEqual(self.kinds(check), [kind])
                evidence = check.findings.get().evidence
                self.assertTrue(evidence['changes'])
                self.assertEqual(evidence['before']['record_id'], 'R-1')

    def test_script_case_spacing_and_order_variants_are_not_changes(self):
        first = [entry(1, name='داروی كبدي', maker='ABC Pharma', strength='10 mg'), *entries(6)[1:]]
        self.applied(first)
        variant = [*entries(6)[1:], entry(1, name='داروی  کبدی', maker='abc pharma', strength='۱۰mg')]
        check = self.applied(variant)
        self.assertEqual((self.kinds(check), check.changed_count), ([], 0))

    def test_decimal_and_digit_differences_are_never_normalized_away(self):
        self.applied([entry(1, strength='1.0 mg')])
        self.assertEqual(self.kinds(self.applied([entry(1, strength='10 mg')])), ['details_changed'])

    def test_value_that_only_disappeared_has_low_confidence(self):
        self.applied([entry(1)])
        self.assertEqual(self.applied([entry(1, maker='')]).findings.get().confidence, 'low')

    def test_unmapped_status_is_unknown_and_not_active(self):
        self.applied([entry(1)])
        finding = self.applied([entry(1, state='در دست بررسی')]).findings.get()
        self.assertEqual((finding.kind, finding.confidence), ('status_changed', 'low'))
        self.assertEqual(finding.evidence['changes']['status'], ['active', 'unknown'])

    def test_removal_needs_two_different_complete_deliveries(self):
        self.applied(entries(10))
        check = self.applied(entries(9), total=9)
        self.assertEqual(self.kinds(check), [])
        self.assertEqual(self.source.records.get(record_key='r-10').presence, ExternalRecord.MISSING)
        self.assertEqual(self.check(entries(9), total=9).state, SourceCheck.DUPLICATE)
        self.assertEqual(self.source.records.get(record_key='r-10').missing_checks, 1)
        check = self.applied(list(reversed(entries(9))), total=9)
        self.assertEqual(self.kinds(check), ['removed'])
        self.assertEqual(check.findings.get().evidence['before']['record_id'], 'R-10')
        check = self.applied([*reversed(entries(10))])
        self.assertEqual(self.kinds(check), ['reappeared'])

    def test_delivery_without_a_stated_total_never_confirms_a_removal(self):
        self.applied(entries(40))
        for count in (36, 35, 34):  # Each could be a file cut at a row boundary.
            check = self.applied(entries(count))
            self.assertEqual((check.missing_count, self.kinds(check)), (40 - count, []))
        self.assertFalse(self.source.records.exclude(presence=ExternalRecord.PRESENT, missing_checks=0).exists())
        # The total may be stated for the same file later, and then the file counts once.
        for _attempt in range(2):
            check = run_file_check(actor=self.admin, source_id=self.source.pk, file=json_file(entries(34)), expected_total=34)
        self.assertEqual(check.state, SourceCheck.DUPLICATE)
        self.assertEqual(set(self.source.records.filter(presence='missing').values_list('missing_checks', flat=True)), {1})

    def test_total_stated_by_a_person_must_agree_with_the_file(self):
        self.applied(entries(10))
        for envelope, expected in (({}, 10), ({'total': 9}, 10)):
            check = run_file_check(actor=self.admin, source_id=self.source.pk, file=json_file(entries(9), **envelope),
                                   expected_total=expected)
            self.assertEqual((check.state, check.failure_code), (SourceCheck.PARTIAL, 'incomplete_delivery'))
        self.assertFalse(SourceCheckRow.objects.exists())
        self.assertFalse(self.source.records.exclude(missing_checks=0).exists())

    def test_repeated_row_cannot_stand_in_for_a_skipped_entry(self):
        self.applied(entries(40))
        for repeated in (1, 2):  # Forty rows as declared, but entry 40 was skipped while pages shifted.
            check = self.applied([*entries(39), entry(repeated)], total=40)
            self.assertEqual((check.missing_count, self.kinds(check)), (1, []))
        self.assertEqual(self.source.records.get(record_key='r-40').missing_checks, 0)

    def test_unproven_absence_does_not_link_a_new_key_to_an_old_entry(self):
        self.applied(entries(40))
        check = self.applied([*entries(39), entry(41, name=''), entry(40, id='NEW')], total=41)
        self.assertEqual(self.kinds(check), ['new_entry'])
        self.assertEqual(self.source.records.get(record_key='r-40').presence, ExternalRecord.PRESENT)

    def test_same_file_under_a_changed_configuration_does_not_confirm_a_removal(self):
        self.applied(entries(10))
        self.applied(entries(9), total=9)
        self.reconfigure(self.source, interval_hours=24)
        self.assertEqual(self.kinds(self.applied(entries(9), total=9)), [])
        self.assertEqual(self.source.records.get(record_key='r-10').missing_checks, 1)

    def test_rejected_row_is_not_evidence_that_its_entry_was_removed(self):
        self.applied(entries(40))
        for order in (1, -1):
            check = self.applied([*entries(39), entry(40, name='')][::order], total=40)
            self.assertEqual((check.rows_rejected, self.kinds(check)), (1, []))
        self.assertEqual(self.source.records.get(record_key='r-40').presence, ExternalRecord.PRESENT)

    def test_incremental_delivery_never_implies_removal(self):
        source = self.make_source('incremental', coverage='incremental')
        self.assertEqual(self.check(entries(10), source).state, SourceCheck.APPLIED)
        for number in (1, 2, 3):
            check = self.check([entry(number, pack=str(number))], source)
            self.assertEqual((check.state, self.kinds(check)), (SourceCheck.APPLIED, ['details_changed']))
        self.assertFalse(source.records.exclude(presence=ExternalRecord.PRESENT).exists())

    def test_changed_source_key_is_linked_instead_of_reported_as_new_plus_removed(self):
        self.applied(entries(10))
        check = self.applied([entry(1, id='NEW-1', irc='8' * 16), *entries(10)[1:]], total=10)
        finding = check.findings.get()
        self.assertEqual((finding.kind, finding.confidence), ('registration_changed', 'medium'))
        self.assertEqual(finding.evidence['changes'], {'record_id': ['R-1', 'NEW-1']})
        self.assertEqual(self.source.records.get(record_key='r-1').presence, ExternalRecord.REMOVED)

    def test_identical_duplicate_rows_collapse_and_conflicting_ones_choose_neither(self):
        self.applied(entries(10))
        check = self.applied([*entries(10), entry(1), entry(2, maker='سازنده ب')])
        finding = check.findings.get()
        self.assertEqual((finding.kind, finding.evidence['record_keys']), ('duplicate_key', ['r-2']))
        self.assertEqual(self.source.records.get(record_key='r-2').fields['manufacturer'], 'سازنده الف')

    def test_schema_change_is_reported_and_a_lost_mapped_column_stops_comparison(self):
        self.applied(entries(10))
        check = self.applied([{**row, 'extra': 'x'} for row in entries(10)])
        finding = check.findings.get()
        self.assertEqual((finding.kind, finding.severity, finding.evidence['added_columns']),
                         ('schema_changed', 'medium', ['extra']))
        broken = [{('company' if key == 'maker' else key): value for key, value in row.items()} for row in entries(10)]
        check = self.check(broken)
        self.assertEqual((check.state, check.failure_code), (SourceCheck.FAILED, 'missing_columns'))
        finding = check.findings.get(kind='schema_changed')
        self.assertEqual((finding.severity, finding.evidence['missing_mapped_columns']), ('high', ['maker']))
        self.assertEqual(self.source.records.get(record_key='r-1').fields['manufacturer'], 'سازنده الف')

    def test_mapping_another_column_is_not_reported_as_a_change_at_the_source(self):
        fields = {key: value for key, value in self.source.field_map.items() if key != 'manufacturer'}
        source = self.make_source('mapped', field_map=fields)
        self.assertEqual(self.check(entries(10), source).state, SourceCheck.APPLIED)
        self.reconfigure(source, field_map={**fields, 'manufacturer': 'maker'},
                         status_map={'active': 'withdrawn'})
        self.authorize(source)
        check = self.check(entries(10), source)
        self.assertEqual((check.state, self.kinds(check)), (SourceCheck.APPLIED, []))
        self.assertEqual(source.records.first().fields['manufacturer'], 'سازنده الف')

    def test_empty_or_short_delivery_is_not_mass_removal(self):
        self.applied(entries(20))
        for records, envelope, state, code in (
                ([], {}, SourceCheck.FAILED, 'empty_result'),
                (entries(19), {'total': 20}, SourceCheck.PARTIAL, 'incomplete_delivery'),
                (entries(19), {'next': 'more'}, SourceCheck.PARTIAL, 'incomplete_delivery'),
                (entries(5), {}, SourceCheck.HELD, 'unexpected_drop'),
                ([entry(n, maker='دیگر') for n in range(1, 21)], {}, SourceCheck.HELD, 'mass_change'),
                ([entry(n, name='') if n < 5 else entry(n) for n in range(1, 21)], {}, SourceCheck.HELD,
                 'too_many_rejected_rows')):
            with self.subTest(code=code):
                check = self.check(records, **envelope)
                self.assertEqual((check.state, check.failure_code), (state, code))
                self.assertFalse(set(self.kinds(check)) - {'check_failed', 'check_held'})
        self.assertEqual(self.source.records.filter(presence=ExternalRecord.PRESENT, missing_checks=0).count(), 20)

    def test_older_file_is_held_and_not_read_as_changes_back(self):
        self.applied(entries(10))
        self.applied(entries(11))
        check = self.check(entries(10))
        self.assertEqual((check.state, check.failure_code), (SourceCheck.HELD, 'older_content'))

    def test_held_check_waits_for_a_person_and_can_be_released_or_discarded(self):
        self.applied(entries(20))
        held = self.check([entry(n, maker='دیگر') for n in range(1, 21)])
        decided = decide_held(actor=self.admin, check_id=held.pk, decision='release', reason=REASON)
        self.assertEqual(decided.state, SourceCheck.APPLIED)
        self.assertEqual(decided.findings.filter(kind='manufacturer_changed').count(), 20)
        with self.assertRaises(CheckConflict):
            decide_held(actor=self.admin, check_id=held.pk, decision='release', reason=REASON)
        held = self.check(entries(3))
        decided = decide_held(actor=self.admin, check_id=held.pk, decision='discard', reason=REASON)
        self.assertEqual((decided.state, self.source.records.filter(presence='present').count()),
                         (SourceCheck.DISCARDED, 20))
        self.assertFalse(SourceCheckRow.objects.exists())
        self.assertEqual(list(self.source.changes.values_list('action', flat=True)),
                         ['hold_discarded', 'hold_released', 'registered'])

    def test_csv_and_malformed_files(self):
        source = self.make_source('csv', access_method='file_csv')
        header = 'id,irc,name,maker,form,strength,pack,state'
        cases = ((f'{header}\nR-1,123,نام,سازنده,قرص,10,30,active\n'.encode('utf-8-sig'), 'applied', ''),
                 (b'\xff\xfe', 'failed', 'invalid_encoding_or_csv'), (b'', 'failed', 'empty_result'),
                 (header.encode(), 'failed', 'empty_result'), (b'id,id\n1,1\n', 'failed', 'invalid_columns'),
                 (b'<html>maintenance</html>', 'failed', 'missing_columns'))
        for data, state, code in cases:
            with self.subTest(code=code or state):
                check = run_file_check(actor=self.admin, source_id=source.pk, file=io.BytesIO(data))
                self.assertEqual((check.state, check.failure_code), (state, code))
        for data, code in ((b'{', 'invalid_json'), (b'{"records": [{"id": "1"}], "records": []}', 'invalid_json'),
                           (b'[{"id": "1", "id": "2", "name": "x"}]', 'invalid_json'), (b'{"a": 1}', 'unexpected_structure'),
                           (b'[' * 100_000, 'invalid_json')):
            check = run_file_check(actor=self.admin, source_id=self.source.pk, file=io.BytesIO(data))
            self.assertEqual((check.state, check.failure_code), ('failed', code))

    def test_non_json_constants_and_duplicate_keys_are_not_records(self):
        for data in (b'[{"id": NaN}]', b'[{"id": Infinity}]', b'[{"id": "1", "id": "2"}]'):
            with self.subTest(data=data):
                check = run_file_check(actor=self.admin, source_id=self.source.pk, file=io.BytesIO(data))
                self.assertEqual((check.state, check.failure_code), ('failed', 'invalid_json'))

    def test_repeated_failure_is_one_notification_until_the_source_recovers(self):
        self.applied(entries(10))
        for _attempt in range(3):
            self.check([])
        failures = SourceFinding.objects.filter(kind='check_failed')
        self.assertEqual((self.source.checks.filter(state='failed').count(), failures.count()), (3, 1))
        self.applied(entries(11))
        self.check([])
        self.assertEqual(failures.count(), 2)

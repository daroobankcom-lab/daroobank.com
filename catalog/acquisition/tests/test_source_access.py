import unittest

from catalog.acquisition.adapters.base import SourceFormatError, SourceNotAuthorized
from catalog.acquisition.adapters.blocked import BlockedNfiAdapter
from catalog.acquisition.adapters.owner_export import OwnerExportAdapter, load_manifest
from catalog.acquisition.source_status import SOURCES, AccessStatus

from .helpers import FIXTURE, SOURCE_URL, make_manifest, workdir
from pathlib import Path


class BlockedSources(unittest.TestCase):
    def test_nfi_addresses_recorded_and_blocked(self):
        self.assertEqual(SOURCES['nfi_legacy'].url, 'https://irc.fda.gov.ir/nfi')
        self.assertEqual(SOURCES['nfi_current'].url, 'https://nfi.ttac.ir/')
        for key in ('nfi_legacy', 'nfi_current'):
            self.assertIs(SOURCES[key].access_status, AccessStatus.BLOCKED_NOT_AUTHORIZED)

    def test_blocked_adapter_fails_closed_before_any_access(self):
        adapter = BlockedNfiAdapter('nfi_current')
        with self.assertRaises(SourceNotAuthorized):
            adapter.fetch_page('https://nfi.ttac.ir/?q=x')
        with self.assertRaises(SourceNotAuthorized):
            list(adapter.iter_records())
        self.assertEqual(adapter.status()['status'], 'blocked_not_authorized')

    def test_unknown_key_rejected(self):
        with self.assertRaises(ValueError):
            BlockedNfiAdapter('other')


class OwnerExport(unittest.TestCase):
    def test_manifest_without_authorization_refused(self):
        path = make_manifest(Path(workdir()) / 'm.json', authorization_ref='   ')
        with self.assertRaises(SourceNotAuthorized):
            load_manifest(path)

    def test_manifest_with_unexpected_keys_refused(self):
        p = Path(workdir()) / 'm.json'
        p.write_text('{"source_key":"owner_export"}', encoding='utf-8')
        with self.assertRaises(SourceFormatError):
            load_manifest(p)

    def test_non_https_source_refused(self):
        manifest = load_manifest(make_manifest(Path(workdir()) / 'm.json', source_url='http://example.invalid/x'))
        with self.assertRaises(SourceFormatError):
            OwnerExportAdapter(manifest, FIXTURE)

    def test_fixture_parses_stable_order_with_persian_and_english_names(self):
        manifest = load_manifest(make_manifest(Path(workdir()) / 'm.json'))
        rows = list(OwnerExportAdapter(manifest, FIXTURE).iter_records())
        self.assertEqual([r.source_record_id for r in rows], sorted(r.source_record_id for r in rows))
        self.assertEqual(len(rows), 7)
        self.assertEqual(rows[0].fields['name_fa'], 'فرآورده آزمایشی الف')
        self.assertEqual(rows[0].fields['name_en'], 'Synthetic A')
        self.assertEqual(rows[0].fields['atc_code'], 'X00AA01')

    def test_unexpected_column_is_format_drift(self):
        p = Path(workdir()) / 'drift.csv'
        p.write_text('source_record_id,unexpected\nS1,x\n', encoding='utf-8')
        adapter = OwnerExportAdapter(load_manifest(make_manifest(Path(workdir()) / 'm.json')), p)
        with self.assertRaises(SourceFormatError):
            list(adapter.iter_records())

    def test_control_character_in_export_rejected(self):
        p = Path(workdir()) / 'ctrl.csv'
        p.write_bytes('source_record_id,name_fa\nS1,\x07bad\n'.encode('utf-8'))
        adapter = OwnerExportAdapter(load_manifest(make_manifest(Path(workdir()) / 'm.json')), p)
        with self.assertRaises(SourceFormatError):
            list(adapter.iter_records())

    def test_missing_file_is_source_failure(self):
        adapter = OwnerExportAdapter(load_manifest(make_manifest(Path(workdir()) / 'm.json')), '/nonexistent/x.csv')
        with self.assertRaises(SourceFormatError):
            list(adapter.iter_records())

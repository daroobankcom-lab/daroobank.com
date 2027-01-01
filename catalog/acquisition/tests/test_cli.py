import contextlib
import io
import json
import unittest
from pathlib import Path

from catalog.acquisition import cli

from .helpers import FIXTURE, make_manifest, workdir


class Cli(unittest.TestCase):
    def test_status_writes_blocked_nfi_entries(self):
        root = Path(workdir())
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(['--root', str(root), 'status']), 0)
        rows = json.loads((root / 'source_status.json').read_text(encoding='utf-8'))
        blocked = [r for r in rows if r['status'] == 'blocked_not_authorized']
        self.assertEqual({r['source'] for r in blocked}, {'nfi_legacy', 'nfi_current'})

    def test_run_without_authorization_is_blocked_exit_3(self):
        root = Path(workdir())
        manifest = make_manifest(root / 'm.json', authorization_ref='')
        with contextlib.redirect_stderr(io.StringIO()) as err:
            code = cli.main(['--root', str(root), 'run', '--manifest', str(manifest), '--csv', str(FIXTURE)])
        self.assertEqual(code, 3)
        self.assertIn('BLOCKED', err.getvalue())
        self.assertFalse((root / 'checkpoint.json').exists())

    def test_run_and_inspect_round_trip(self):
        root = Path(workdir())
        manifest = make_manifest(root / 'm.json')
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cli.main(['--root', str(root), 'run', '--manifest', str(manifest),
                                       '--csv', str(FIXTURE), '--max-batches', '1']), 0)
        report = json.loads(out.getvalue())
        self.assertEqual(report['processed_total'], 5)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cli.main(['--root', str(root), 'inspect'])
        self.assertEqual(json.loads(out.getvalue())['open_batch'], None)

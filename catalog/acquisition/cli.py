"""Command line for the AI-07 pipeline. Local files only; no network access.

  python -m catalog.acquisition.cli status
  python -m catalog.acquisition.cli run --manifest M.json --csv export.csv [--max-batches N]
  python -m catalog.acquisition.cli inspect

Outputs go to .cache/acquisition/ (git-ignored). Nothing is written to the database.
"""
import argparse
import json
import sys
from pathlib import Path

from .adapters.base import SourceFormatError, SourceNotAuthorized
from .adapters.blocked import BlockedNfiAdapter
from .adapters.owner_export import OwnerExportAdapter, load_manifest
from .batching import checkpoint as cp
from .batching.pipeline import DEFAULT_BATCH_SIZE, run_batches
from .source_status import SOURCES

DEFAULT_ROOT = Path('.cache/acquisition')


def cmd_status(args):
    rows = []
    for key in ('nfi_legacy', 'nfi_current'):
        rows.append(BlockedNfiAdapter(key).status())
    rows.append({'source': 'owner_export', 'url': '', 'status': SOURCES['owner_export'].access_status.value,
                 'reason': 'Available only with a manifest carrying an AI-04 authorisation reference.'})
    out = Path(args.root) / 'source_status.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=1, sort_keys=True), encoding='utf-8')
    print(json.dumps(rows, ensure_ascii=False, indent=1))
    return 0


def cmd_run(args):
    root = Path(args.root)
    try:
        manifest = load_manifest(args.manifest)
        adapter = OwnerExportAdapter(manifest, args.csv)
        report = run_batches(adapter=adapter, checkpoint_path=root / 'checkpoint.json',
                             staging_dir=root / 'staging', batch_size=DEFAULT_BATCH_SIZE,
                             max_batches=args.max_batches)
    except SourceNotAuthorized as exc:
        print(f'BLOCKED: {exc}', file=sys.stderr)
        return 3
    except (SourceFormatError, cp.CheckpointError) as exc:
        print(f'STOPPED: {exc}', file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=1, sort_keys=True))
    return 0


def cmd_inspect(args):
    path = Path(args.root) / 'checkpoint.json'
    if not path.exists():
        print('no checkpoint yet')
        return 0
    state = json.loads(path.read_text(encoding='utf-8'))
    summary = {'source': state['source'], 'batches': len(state['batches']),
               'open_batch': next((b['batch_no'] for b in state['batches'] if b['status'] == 'open'), None),
               'processed': len(state['processed']), 'failures': len(state['failures']),
               'declared_total': state['source']['declared_total'],
               'coverage': 'verifiable' if state['source']['declared_total'] is not None else 'not measurable'}
    print(json.dumps(summary, ensure_ascii=False, indent=1, sort_keys=True))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog='catalog.acquisition')
    parser.add_argument('--root', default=str(DEFAULT_ROOT))
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('status')
    run = sub.add_parser('run')
    run.add_argument('--manifest', required=True)
    run.add_argument('--csv', required=True)
    run.add_argument('--max-batches', type=int, default=1)
    sub.add_parser('inspect')
    args = parser.parse_args(argv)
    return {'status': cmd_status, 'run': cmd_run, 'inspect': cmd_inspect}[args.command](args)


if __name__ == '__main__':
    raise SystemExit(main())

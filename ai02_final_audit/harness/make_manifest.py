#!/usr/bin/env python3
"""Regenerate MANIFEST.txt and SHA256SUMS.txt over the evidence bundle.

    python3 make_manifest.py [root]

The manifest is deliberately plain text and deterministic: paths relative to the bundle root,
sorted, with the byte count and the first twelve hex characters of the sha256. SHA256SUMS.txt
holds the full digest in the format `sha256sum -c` reads, with paths carrying the bundle prefix
so it can be checked from the repository root.
"""
import datetime
import hashlib
import sys
from pathlib import Path

BUNDLE = Path(__file__).resolve().parent.parent
OUTPUTS = {'MANIFEST.txt', 'SHA256SUMS.txt'}


def files(root):
    for path in sorted(root.rglob('*')):
        if path.is_file() and '__pycache__' not in path.parts:
            relative = path.relative_to(root).as_posix()
            if relative not in OUTPUTS:
                yield path, relative


def main():
    root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else BUNDLE
    rows, sums, total = [], [], 0
    for path, relative in files(root):
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        total += len(data)
        rows.append(f'{len(data):<8} {digest[:12]} {relative}')
        sums.append(f'{digest}  {root.name}/{relative}')
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    (root / 'MANIFEST.txt').write_text(
        'AI-02 Stage-A-D evidence manifest\n'
        f'generated {stamp}\n'
        f'root: {root.name}/\n\n'
        'bytes    sha256       path\n'
        + '\n'.join(rows)
        + f'\n\nfiles: {len(rows)}\ntotal bytes: {total}\n')
    (root / 'SHA256SUMS.txt').write_text('\n'.join(sums) + '\n')
    print(f'{len(rows)} files, {total} bytes, written to {root}')


if __name__ == '__main__':
    main()

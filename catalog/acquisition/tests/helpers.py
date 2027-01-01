import json
import os
import tempfile
from pathlib import Path

FIXTURE = Path(__file__).parent / 'fixtures' / 'SYNTHETIC_owner_export.csv'
SOURCE_URL = 'https://example.invalid/synthetic-owner-export'  # reserved name: never a real source


def make_manifest(path, **overrides):
    data = {'source_key': 'owner_export', 'source_url': SOURCE_URL, 'source_revision': 'synthetic-r1',
            'declared_total': 7, 'authorization_ref': 'SYNTHETIC-TEST-ONLY'}
    data.update(overrides)
    Path(path).write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    return path


def workdir():
    return tempfile.mkdtemp(prefix='ai07-test-')

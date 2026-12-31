"""Atomic JSON checkpoint. Written after every record so an interruption loses at most one record's work."""
import json
import os
from pathlib import Path

SCHEMA = 1


class CheckpointError(RuntimeError):
    pass


def record_key(source_record_id, payload_sha256):
    return f'{source_record_id}|{payload_sha256}'


def empty_state(manifest_dict, batch_size):
    return {'schema': SCHEMA, 'source': manifest_dict, 'batch_size': batch_size,
            'batches': [], 'processed': {}, 'failures': {}}


def load(path, manifest_dict, batch_size):
    p = Path(path)
    if not p.exists():
        return empty_state(manifest_dict, batch_size)
    try:
        state = json.loads(p.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise CheckpointError('checkpoint is unreadable; do not overwrite it, inspect it manually') from exc
    if state.get('schema') != SCHEMA:
        raise CheckpointError('unsupported checkpoint schema')
    if state.get('source') != manifest_dict:
        raise CheckpointError('source manifest or revision changed since this checkpoint; start a new run '
                              'or reconcile before resuming (see the runbook)')
    if state.get('batch_size') != batch_size:
        raise CheckpointError('batch size differs from the checkpoint')
    return state


def save(path, state):
    """Write to a temporary file, fsync, then atomically replace."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + '.tmp')
    data = json.dumps(state, ensure_ascii=False, sort_keys=True, indent=1)
    with open(tmp, 'w', encoding='utf-8') as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, p)

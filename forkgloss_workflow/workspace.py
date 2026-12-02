"""Local project checkpoints. Authored context is separate from executable decisions."""
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

from forkgloss import evaluate, require, shape, text
from .notes import check_document, fenced

VERSION = 'workspace-checkpoint/0.1'
MAX_BYTES = 2 * 1024 * 1024
MAX_FILES = 64
SHA256 = re.compile(r'[0-9a-f]{64}')


def canonical(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False,
                      sort_keys=True, separators=(',', ':')).encode('utf-8')


def _unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), 'duplicate JSON field')
    return result


def _constant(value):
    raise ValueError(f'invalid JSON constant: {value}')


def read_json(path):
    """Read bounded UTF-8 JSON without ambiguous duplicate keys or non-finite values."""
    with Path(path).open('rb') as stream:
        data = stream.read(MAX_BYTES + 1)
    require(len(data) <= MAX_BYTES, 'checkpoint or input exceeds 2 MiB')
    return json.loads(data.decode('utf-8-sig'), object_pairs_hook=_unique,
                      parse_constant=_constant)


def project_root(repo):
    root = Path(repo).resolve(strict=True)
    require(root.is_dir(), 'repository must be a directory')
    return root


def _linked(path):
    return path.is_symlink() or getattr(path, 'is_junction', lambda: False)()


def _relative(name):
    text(name)
    require('\\' not in name and ':' not in name and '\x00' not in name,
            'use a repository-relative path with forward slashes')
    parts = name.split('/')
    require(all(part and part not in ('.', '..') for part in parts),
            'invalid repository-relative path')
    require(all(part == part.rstrip(' .') for part in parts),
            'path components must not end with a dot or space')
    require(not any(part.casefold() in ('.git', '.forkgloss') for part in parts),
            'cannot snapshot Git metadata or Forkgloss state')
    return parts


def _file_digest(root, name):
    path = root
    for part in _relative(name):
        path = path / part
        require(not _linked(path), f'linked evidence path is not supported: {name}')
    require(path.is_file(), f'evidence file is missing or not regular: {name}')
    require(path.resolve(strict=True).is_relative_to(root), 'evidence path leaves repository')
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _state_dir(root, *, create=False):
    state = root / '.forkgloss'
    require(not _linked(state), '.forkgloss must not be a symlink or junction')
    # resolve also detects directory junctions on Python 3.11 / Windows, where
    # Path.is_junction is unavailable. Keep state at the exact bound location.
    require(state.resolve() == state, '.forkgloss must not redirect checkpoint storage')
    if create:
        state.mkdir(exist_ok=True)
    require(not state.exists() or state.is_dir(), '.forkgloss must be a directory')
    return state


def _validate(checkpoint, root):
    shape(checkpoint, 'version goal summary next_steps files document')
    require(checkpoint['version'] == VERSION, 'unsupported checkpoint version')
    text(checkpoint['goal'])
    text(checkpoint['summary'])
    require(type(checkpoint['next_steps']) is list and len(checkpoint['next_steps']) <= 64,
            'next_steps must be a list of at most 64 strings')
    for step in checkpoint['next_steps']:
        text(step)
    files = checkpoint['files']
    require(type(files) is dict and len(files) <= MAX_FILES,
            'files must contain at most 64 explicit paths')
    for name, digest in files.items():
        _relative(name)
        require(type(digest) is str and SHA256.fullmatch(digest), 'invalid file sha256')
    document = checkpoint['document']
    checked_document = check_document(document, root) if document is not None else None
    require(len(canonical(checkpoint)) <= MAX_BYTES - 256, 'checkpoint exceeds 2 MiB')
    return checked_document


def _load(root):
    target = _state_dir(root) / 'checkpoint.json'
    require(not _linked(target), 'checkpoint must not be a symlink or junction')
    if not target.exists():
        return None, None
    record = read_json(target)
    shape(record, 'revision checkpoint')
    revision = record['revision']
    require(type(revision) is str and SHA256.fullmatch(revision), 'invalid checkpoint revision')
    actual = hashlib.sha256(canonical(record['checkpoint'])).hexdigest()
    require(actual == revision, 'checkpoint checksum mismatch')
    return record, _validate(record['checkpoint'], root)


def _report(record, root, checked_document=None):
    if record is None:
        return {'status': 'no_checkpoint'}
    checkpoint = record['checkpoint']
    changed = []
    for name, digest in checkpoint['files'].items():
        try:
            matches = _file_digest(root, name) == digest
        except (OSError, ValueError, RuntimeError):
            matches = False
        if not matches:
            changed.append(name)
    document = checkpoint['document']
    decision = None
    semantic_files = {}
    if document is not None:
        # Resume can reuse the current load. Save must check again after writing.
        if checked_document is None:
            checked_document = check_document(document, root)
        pack, decision = checked_document
        semantic_files = pack['files']
        if decision is not None and decision['status'] == 'review_evidence':
            changed.extend(decision['files'])
        if decision is None:
            choice = pack['selection']
            decision = ({'status': 'open_decision', 'question': pack['question']}
                        if choice is None else {'status': 'recorded_selection', 'selection': choice})
    return {
        'status': 'review_evidence' if changed else 'ready',
        'revision': record['revision'],
        'checkpoint': checkpoint,
        'changed_files': sorted(set(changed)),
        'decision_status': decision,
        'evidence': ('review_evidence' if changed else
                     'verified' if checkpoint['files'] or semantic_files else 'no_files_declared'),
    }


def resume_checkpoint(repo):
    """Reload saved context and audit current bytes; ready does not authorize any action."""
    root = project_root(repo)
    record, checked_document = _load(root)
    return _report(record, root, checked_document)


def save_checkpoint(repo, *, goal, summary, next_steps, files, document=None,
                    expected_revision=None):
    """Snapshot named files, retaining any executable decision's original evidence pins.

    None means create only. Updates require the revision returned by the last read.
    Only the fixed project-local checkpoint is replaced; saved commands are never run.
    """
    root = project_root(repo)
    require(type(files) is list and len(files) <= MAX_FILES,
            'files must be a list of at most 64 explicit paths')
    for name in files:
        _relative(name)
    require(len(files) == len(set(files)), 'duplicate evidence path')
    require(expected_revision is None or
            (type(expected_revision) is str and SHA256.fullmatch(expected_revision)),
            'invalid expected_revision')
    checkpoint = {
        'version': VERSION, 'goal': goal, 'summary': summary, 'next_steps': next_steps,
        'files': {name: _file_digest(root, name) for name in files}, 'document': document,
    }
    _validate(checkpoint, root)
    # Copy caller-owned data before persisting or returning it.
    checkpoint = json.loads(canonical(checkpoint))
    revision = hashlib.sha256(canonical(checkpoint)).hexdigest()
    record = {'revision': revision, 'checkpoint': checkpoint}
    encoded = canonical(record) + b'\n'
    state = _state_dir(root, create=True)
    lock = state / 'write.lock'
    require(not _linked(lock), 'workspace lock must not be a symlink or junction')
    try:
        fd = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as exc:
        raise ValueError('workspace write already in progress; inspect .forkgloss/write.lock before retrying') from exc
    temporary = None
    try:
        with os.fdopen(fd, 'w', encoding='ascii') as stream:
            stream.write(str(os.getpid()))
        current, _ = _load(root)
        current_revision = current['revision'] if current else None
        require(current_revision == expected_revision,
                'checkpoint revision conflict; resume first and pass its expected_revision')
        with tempfile.NamedTemporaryFile(mode='wb', prefix='.checkpoint-', suffix='.tmp',
                                         dir=state, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, state / 'checkpoint.json')
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        lock.unlink(missing_ok=True)
    return _report(record, root)


def evaluate_checkpoint(repo, inputs):
    """Evaluate a saved decision only while both progress and decision evidence match."""
    report = resume_checkpoint(repo)
    if report['status'] == 'no_checkpoint':
        return report
    if report['status'] == 'review_evidence':
        return {'status': 'review_evidence', 'files': report['changed_files'],
                'revision': report['revision']}
    document = report['checkpoint']['document']
    if document is None:
        return {'status': 'no_decision', 'revision': report['revision']}
    pack = document['handoff'] if document['version'] == 'local-draft/0.1' else document
    return {'revision': report['revision'], **evaluate(pack, inputs, repo)}


def render_checkpoint(report):
    """Generate a readable view from the audited record; this is not an import format."""
    if report['status'] == 'no_checkpoint':
        return '# Forkgloss handoff\n\nNo checkpoint has been saved for this project.\n'
    checkpoint = report['checkpoint']
    parts = ['# Forkgloss handoff', f"Status: `{report['status']}`",
             f"Revision: `{report['revision']}`", '## Goal', fenced(checkpoint['goal']),
             '## Saved progress', fenced(checkpoint['summary']), '## Next steps']
    parts.append(fenced('\n'.join(f'{i}. {step}' for i, step in enumerate(checkpoint['next_steps'], 1)))
                 if checkpoint['next_steps'] else 'No next steps recorded.')
    checked = set(checkpoint['files'])
    document = checkpoint['document']
    if document is not None:
        handoff = document['handoff'] if document['version'] == 'local-draft/0.1' else document
        checked.update(handoff['files'])
    parts.append('## Files checked')
    if checked:
        parts += ['Only declared files were checked.', fenced('\n'.join(sorted(checked)))]
    else:
        parts.append('No files were declared. No project files were checked.')
    if report['changed_files']:
        parts += ['## Files to review', fenced('\n'.join(report['changed_files']))]
    parts += ['## Evidence', f"Evidence: `{report['evidence']}`",
              'Progress and next steps are authored context. Matching bytes do not prove correctness or permission.']
    if report['decision_status'] is not None:
        parts += ['## Decision state', fenced(json.dumps(report['decision_status'],
                   ensure_ascii=False, indent=2), 'json')]
    if document is not None:
        parts += ['## Saved executable decision', fenced(json.dumps(document,
                   ensure_ascii=False, indent=2), 'json')]
    return '\n\n'.join(parts) + '\n'

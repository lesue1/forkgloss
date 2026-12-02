"""Exercise saved task state as a receiving assistant would consume it."""
import copy
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from forkgloss_workflow.workspace import (
    evaluate_checkpoint, render_checkpoint, resume_checkpoint, save_checkpoint,
)


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


class WorkspaceFlow(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name) / '项目 with spaces'
        self.repo.mkdir()
        self.task_file = self.repo / '记录 空格.txt'
        self.task_file.write_bytes('尚未决定预算。\r\n'.encode('utf-8'))
        self.document = read_json(ROOT / 'examples/headers.handoff.json')
        for name in self.document['files']:
            target = self.repo / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / 'examples/repo' / name, target)
        self.fields = {
            'goal': '继续处理预算与头部开销',
            'summary': '实现完成，等待明确解释。 🐟',
            'next_steps': ['重放第二个输入', '保留用户尚未决定的两种解释'],
            'files': ['记录 空格.txt'],
        }

    def save(self, **changes):
        return save_checkpoint(self.repo, **{**self.fields, **changes})

    def test_markdown_discloses_unchanged_task_files(self):
        (self.repo / 'package.json').write_bytes(b'{}')
        self.save(files=['package.json'], summary='The project runs CI on pull requests.')
        note = render_checkpoint(resume_checkpoint(self.repo))
        self.assertIn('Evidence: `verified`', note)
        self.assertIn('## Files checked', note)
        self.assertIn('```text\npackage.json\n```', note)
        self.assertNotIn('## Files to review', note)

    def test_markdown_includes_files_declared_only_by_a_decision_or_draft(self):
        revision = None
        for document in (self.document, read_json(ROOT / 'examples/stagger/local-draft.json')):
            with self.subTest(version=document['version']):
                saved = self.save(files=[], document=document, expected_revision=revision)
                revision = saved['revision']
                note = render_checkpoint(resume_checkpoint(self.repo))
                files_section = note.split('## Files checked\n', 1)[1].split('\n## ', 1)[0]
                self.assertIn('```text\nmore_itertools/more.py\n```', files_section)

    def test_markdown_separates_full_scope_from_files_to_review(self):
        self.save(files=[self.task_file.name, 'more_itertools/more.py'], document=self.document)
        self.task_file.write_bytes(b'Updated after the handoff')
        note = render_checkpoint(resume_checkpoint(self.repo))
        scope = note.split('## Files checked\n', 1)[1].split('\n## ', 1)[0]
        review = note.split('## Files to review\n', 1)[1].split('\n## ', 1)[0]
        self.assertIn('```text\nmore_itertools/more.py\n记录 空格.txt\n```', scope)
        self.assertEqual(scope.count('more_itertools/more.py'), 1)
        self.assertIn('记录 空格.txt', review)
        self.assertNotIn('more_itertools/more.py', review)

    def test_empty_project_and_task_only_roundtrip(self):
        self.assertEqual(resume_checkpoint(self.repo)['status'], 'no_checkpoint')
        self.assertEqual(evaluate_checkpoint(self.repo, {})['status'], 'no_checkpoint')
        report = self.save()
        self.assertEqual(report['status'], 'ready')
        recovered = resume_checkpoint(self.repo)
        self.assertEqual(recovered['revision'], report['revision'])
        self.assertEqual(recovered['changed_files'], [])
        self.assertEqual(recovered['evidence'], 'verified')
        checkpoint = recovered['checkpoint']
        self.assertEqual(checkpoint['version'], 'workspace-checkpoint/0.1')
        self.assertEqual(checkpoint['goal'], self.fields['goal'])
        self.assertEqual(checkpoint['summary'], self.fields['summary'])
        self.assertEqual(checkpoint['next_steps'], self.fields['next_steps'])
        self.assertIsNone(checkpoint['document'])
        self.assertEqual(checkpoint['files'], {
            '记录 空格.txt': hashlib.sha256(self.task_file.read_bytes()).hexdigest(),
        })
        self.assertEqual(evaluate_checkpoint(self.repo, {})['status'], 'no_decision')
        canonical = json.dumps(checkpoint, ensure_ascii=False, allow_nan=False,
                               sort_keys=True, separators=(',', ':')).encode('utf-8')
        self.assertEqual(recovered['revision'], hashlib.sha256(canonical).hexdigest())

    def test_no_files_does_not_claim_verified_evidence(self):
        report = self.save(files=[])
        self.assertEqual(report['evidence'], 'no_files_declared')
        self.assertEqual(resume_checkpoint(self.repo)['evidence'], 'no_files_declared')
        self.assertIn('No project files were checked.', render_checkpoint(report))

    def test_saved_decision_evaluates_without_selecting_an_interpretation(self):
        original = copy.deepcopy(self.document)
        self.save(document=self.document)
        report = resume_checkpoint(self.repo)
        self.assertEqual(report['checkpoint']['document'], original)
        self.assertIsNone(report['checkpoint']['document']['selection'])
        result = evaluate_checkpoint(self.repo, {'sizes': [4, 4], 'header': 2, 'cap': 10})
        self.assertEqual(result['status'], 'ask')
        self.assertEqual(result['outcomes'], {'per_batch': True, 'per_item': False})
        self.assertEqual(self.document, original)

    def test_task_file_change_and_removal_block_evaluation(self):
        self.save(document=self.document)
        self.task_file.write_bytes(b'changed after handoff')
        for missing in (False, True):
            with self.subTest(missing=missing):
                if missing:
                    self.task_file.unlink()
                report = resume_checkpoint(self.repo)
                self.assertEqual(report['status'], 'review_evidence')
                self.assertEqual(report['evidence'], 'review_evidence')
                self.assertIn('记录 空格.txt', report['changed_files'])
                self.assertEqual(evaluate_checkpoint(self.repo, {
                    'sizes': [4, 4], 'header': 2, 'cap': 10,
                })['status'], 'review_evidence')

    def test_stale_semantic_evidence_is_saved_without_repinning(self):
        original = copy.deepcopy(self.document)
        name = next(iter(self.document['files']))
        (self.repo / name).write_bytes(b'new code, old interpretation')
        saved = self.save(document=self.document)
        self.assertEqual(saved['status'], 'review_evidence')
        resumed = resume_checkpoint(self.repo)
        self.assertEqual(resumed['status'], 'review_evidence')
        self.assertEqual(resumed['evidence'], 'review_evidence')
        self.assertEqual(resumed['checkpoint']['document'], original)
        self.assertEqual(resumed['decision_status']['status'], 'review_evidence')
        self.assertEqual(evaluate_checkpoint(self.repo, {
            'sizes': [4, 4], 'header': 2, 'cap': 10,
        })['status'], 'review_evidence')
        self.assertEqual(self.document, original)

    def test_draft_assumption_remains_distinct_from_user_selection(self):
        draft = read_json(ROOT / 'examples/stagger/local-draft.json')
        self.save(document=draft)
        report = resume_checkpoint(self.repo)
        self.assertEqual(report['checkpoint']['document'], draft)
        self.assertIsNone(report['checkpoint']['document']['handoff']['selection'])
        self.assertEqual(report['decision_status']['status'], 'awaiting_user')
        result = evaluate_checkpoint(self.repo, draft['witness']['input'])
        self.assertEqual(result['status'], 'ask')
        self.assertEqual(result['outcomes'], draft['witness']['outcomes'])

    def test_compare_and_swap_preserves_unseen_progress(self):
        first = self.save()
        with self.assertRaises((ValueError, OSError)):
            self.save(summary='overwrite without reading')
        second = self.save(summary='reviewed next step', expected_revision=first['revision'])
        self.assertNotEqual(first['revision'], second['revision'])
        with self.assertRaises((ValueError, OSError)):
            self.save(summary='stale writer', expected_revision=first['revision'])
        self.assertEqual(resume_checkpoint(self.repo)['revision'], second['revision'])
        self.assertEqual(resume_checkpoint(self.repo)['checkpoint']['summary'], 'reviewed next step')

    def test_two_writers_cannot_both_replace_the_same_revision(self):
        initial = self.save()
        barrier = threading.Barrier(2)

        def update(label):
            barrier.wait(timeout=10)
            try:
                return ('saved', self.save(summary=label, expected_revision=initial['revision']))
            except (ValueError, OSError) as exc:
                return ('conflict', str(exc))

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(update, ['assistant one', 'assistant two']))
        self.assertEqual(sorted(item[0] for item in results), ['conflict', 'saved'])
        winner = next(item[1] for item in results if item[0] == 'saved')
        self.assertEqual(resume_checkpoint(self.repo)['revision'], winner['revision'])
        # The losing writer must not leave a lock that prevents a later valid save.
        self.save(summary='continued after race', expected_revision=winner['revision'])

    def test_checkpoint_tampering_is_rejected(self):
        self.save(document=self.document)
        path = self.repo / '.forkgloss/checkpoint.json'
        value = read_json(path)
        value['checkpoint']['summary'] = 'changed outside save'
        path.write_text(json.dumps(value), encoding='utf-8')
        for call in (lambda: resume_checkpoint(self.repo),
                     lambda: evaluate_checkpoint(self.repo, {})):
            with self.assertRaises(ValueError):
                call()

    def test_failed_save_preserves_previous_checkpoint(self):
        initial = self.save()
        path = self.repo / '.forkgloss/checkpoint.json'
        original = path.read_bytes()
        outside = Path(self.temp.name) / 'outside.txt'
        outside.write_text('do not read as project evidence', encoding='utf-8')
        invalid = [
            {'goal': '  '}, {'next_steps': ['']},
            {'files': ['../outside.txt']}, {'files': [str(outside)]},
            {'files': ['..\\outside.txt']}, {'files': ['.forkgloss/checkpoint.json']},
            {'files': ['missing.txt']}, {'document': {'version': 'bogus'}},
        ]
        for changes in invalid:
            with self.subTest(changes=changes):
                with self.assertRaises((ValueError, OSError)):
                    self.save(expected_revision=initial['revision'], **changes)
                self.assertEqual(path.read_bytes(), original)
        self.save(summary='valid after failed saves', expected_revision=initial['revision'])

    def test_evidence_symlink_cannot_escape_project(self):
        self.save()
        outside = Path(self.temp.name) / 'outside.txt'
        outside.write_bytes(self.task_file.read_bytes())
        self.task_file.unlink()
        try:
            self.task_file.symlink_to(outside)
        except OSError as exc:
            self.skipTest(f'symlink creation unavailable: {exc}')
        report = resume_checkpoint(self.repo)
        self.assertEqual(report['status'], 'review_evidence')
        self.assertIn('记录 空格.txt', report['changed_files'])

    def test_state_directory_symlink_cannot_redirect_writes(self):
        outside = Path(self.temp.name) / 'outside-state'
        outside.mkdir()
        try:
            (self.repo / '.forkgloss').symlink_to(outside, target_is_directory=True)
        except OSError as exc:
            self.skipTest(f'symlink creation unavailable: {exc}')
        with self.assertRaises((ValueError, OSError)):
            self.save()
        self.assertEqual(list(outside.iterdir()), [])

    def test_windows_metadata_aliases_cannot_be_snapshotted(self):
        initial = self.save()
        checkpoint = self.repo / '.forkgloss/checkpoint.json'
        original = checkpoint.read_bytes()
        # Win32 normalizes a trailing dot/space differently when it is the final
        # path component versus an intermediate directory. Create the canonical
        # target there; on POSIX create the literal name to avoid a missing-file
        # error concealing a validation failure. Reject the supplied spelling in
        # both cases, before any file is read.
        for component in ('.git.', '.git ', '.forkgloss.', '.forkgloss '):
            with self.subTest(component=component):
                directory = self.repo / (component.rstrip(' .') if os.name == 'nt' else component)
                directory.mkdir(exist_ok=True)
                (directory / 'probe.txt').write_bytes(b'metadata must not be evidence')
                with self.assertRaisesRegex(ValueError, 'must not end with a dot or space'):
                    self.save(files=[f'{component}/probe.txt'],
                              expected_revision=initial['revision'])
                self.assertEqual(checkpoint.read_bytes(), original)

    @unittest.skipUnless(os.name == 'nt', 'Windows junction semantics')
    def test_windows_state_junction_cannot_redirect_writes(self):
        outside = Path(self.temp.name) / 'outside-state'
        outside.mkdir()
        link = self.repo / '.forkgloss'
        created = subprocess.run(['cmd', '/d', '/c', 'mklink', '/J', str(link), str(outside)],
                                 capture_output=True)
        if created.returncode != 0:
            self.skipTest(f'junction creation unavailable: {created.stderr!r}')
        with self.assertRaises((ValueError, OSError)):
            self.save()
        self.assertEqual(list(outside.iterdir()), [])


    def test_resume_checks_each_evidence_policy_once_per_call(self):
        from unittest.mock import patch

        name = next(iter(self.document['files']))
        target = self.repo / name
        original = target.read_bytes()
        open_file = Path.open
        opens = []

        def count_open(path, *args, **kwargs):
            if path == target:
                opens.append(path)
            return open_file(path, *args, **kwargs)

        selected = {**self.document, 'selection': {'id': 'per_batch', 'statement': 'Per batch.'}}
        draft = read_json(ROOT / 'examples/stagger/local-draft.json')
        revision = None
        for document, expected in [(self.document, 'open_decision'),
                                   (selected, 'recorded_selection'), (draft, 'awaiting_user')]:
            with self.subTest(document=expected):
                target.write_bytes(original)
                revision = self.save(files=[name], document=document,
                                     expected_revision=revision)['revision']
                for content, changed in [(original, False), (b'new evidence', True), (original, False)]:
                    target.write_bytes(content)
                    opens.clear()
                    with patch.object(Path, 'open', count_open):
                        result = resume_checkpoint(self.repo)
                    self.assertEqual(result['status'], 'review_evidence' if changed else 'ready')
                    self.assertEqual(result['changed_files'], [name] if changed else [])
                    self.assertEqual(result['decision_status']['status'],
                                     'review_evidence' if changed else expected)
                    # Task and decision paths have distinct resolution rules.
                    self.assertLessEqual(len(opens), 2)

    def test_save_reports_decision_drift_after_checkpoint_write(self):
        from unittest.mock import patch

        name = next(iter(self.document['files']))
        replace = os.replace

        def finish_write(source, target):
            replace(source, target)
            (self.repo / name).write_bytes(b'edited while saving')

        with patch.object(os, 'replace', finish_write):
            result = self.save(files=[], document=self.document)
        self.assertEqual(result['status'], 'review_evidence')
        self.assertEqual(result['changed_files'], [name])
        self.assertEqual(result['decision_status'], {'status': 'review_evidence', 'files': [name]})


if __name__ == '__main__':
    unittest.main()

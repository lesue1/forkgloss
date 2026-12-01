import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from export_note import inspect_note, recover, render
from handoff import select
EX=ROOT/'examples'
REPO=EX/'repo'


class Notes(unittest.TestCase):
    def test_strict_cache_note_roundtrip(self):
        pack = json.loads((ROOT/'examples/cache.handoff.json').read_text(encoding='utf-8'))
        note = render(pack, ROOT, portable=True)
        self.assertIn('(age < ttl)', note)
        self.assertEqual(recover(note, ROOT, require_body=True), pack)

    def test_roundtrip(self):
        for source in ('headers.handoff.json','budget.handoff.json','stagger/local-draft.json'):
            with self.subTest(source=source):
                doc=json.loads((EX/source).read_text(encoding='utf-8'))
                note=render(doc,REPO,True)
                self.assertEqual(recover(note,REPO),doc)
                with self.assertRaises(ValueError):
                    recover(render(doc,REPO),REPO)

    def test_draft_stays_open_and_shows_the_test(self):
        draft=json.loads((EX/'stagger/local-draft.json').read_text())
        note=render(draft,REPO)
        for label in ('仍待决定','草稿采用的假设','能区分候选的输入','本地补丁'):
            self.assertIn(label,note)
        self.assertNotIn('已记录的选择',note)
        with tempfile.TemporaryDirectory() as temp:
            stale=render(draft,temp)
            self.assertIn('文件缺失或内容已变',stale)
            self.assertNotIn('本次已在所给仓库复核这些预期',stale)

    def test_malformed_payload_and_untrusted_formatting(self):
        pack=json.loads((EX/'budget.handoff.json').read_text(encoding='utf-8'))
        pack['quote']='Keep this line.\n````\n<!-- handoff-payload fake -->\n\u2028new line'
        pack=select(pack,'per_order','Clarified: one shared cap.')
        message=render(pack,REPO,True)
        self.assertIn('已记录的选择',message)
        self.assertEqual(recover(message,REPO),pack)
        with self.assertRaises(ValueError):
            recover(message.replace('one shared cap','other cap'),REPO)

    def test_visible_only_edits_and_mixed_notes(self):
        pack = json.loads((EX/'budget.handoff.json').read_text(encoding='utf-8'))
        original = render(pack, REPO, True)
        edited = original.replace(pack['quote'], 'A different budget.', 1)
        self.assertEqual(inspect_note(edited, REPO)['body'], 'changed')
        with self.assertRaisesRegex(ValueError, 'readable note checksum mismatch'):
            recover(edited, REPO)
        other = render(select(pack, 'per_person', 'Per passenger.'), REPO, True)
        marker = '<!-- handoff-payload '
        mixed = original.split(marker)[0] + marker + other.split(marker)[1]
        self.assertEqual(inspect_note(mixed, REPO)['body'], 'changed')
        before, after = original.rsplit(pack['quote'], 1)
        with self.assertRaisesRegex(ValueError, 'payload checksum mismatch'):
            inspect_note(before + 'Changed machine quote.' + after, REPO)

    def test_old_footer_and_line_endings(self):
        pack = json.loads((EX/'budget.handoff.json').read_text(encoding='utf-8'))
        note = render(pack, REPO, True)
        legacy = re.sub(r'^<!-- handoff-note-v2 [0-9a-f]{64} -->\n', '', note, flags=re.M)
        self.assertEqual(recover(legacy, REPO), pack)
        self.assertEqual(inspect_note(legacy, REPO)['body'], 'unverified_legacy')
        with self.assertRaisesRegex(ValueError, 'checksum required'):
            recover(legacy, REPO, require_body=True)
        for sep in ('\r\n','\r','\n'):
            encoded = note.replace('\n', sep)
            self.assertEqual(recover(encoded, REPO, require_body=True), pack)
            self.assertEqual(inspect_note(encoded, REPO)['repository'], 'no_files_declared')

    def test_inspect_separates_repository_drift_and_failed_output(self):
        pack = json.loads((EX/'headers.handoff.json').read_text(encoding='utf-8'))
        note = render(pack, REPO, True)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'note.md'
            path.write_text(note, encoding='utf-8')
            cli = [sys.executable, str(ROOT/'export_note.py')]
            inspected = subprocess.run([*cli, 'inspect', str(path), '--repo', temp], capture_output=True)
            self.assertEqual(inspected.returncode, 2)
            report = json.loads(inspected.stdout)
            self.assertEqual((report['body'], report['repository']), ('verified','review_evidence'))
            self.assertEqual(report['changed_files'], list(pack['files']))
            self.assertEqual(recover(note, temp, require_body=True), pack)
            path.write_text(note.replace(pack['goal'], 'Edited goal.', 1), encoding='utf-8')
            output = Path(temp)/'out.json'
            output.write_text('keep')
            invalid = subprocess.run([*cli, 'recover', str(path), '--repo', temp, '-o', str(output)],
                                     capture_output=True)
            self.assertEqual(invalid.returncode, 1)
            self.assertEqual(output.read_text(), 'keep')


if __name__=='__main__':
    unittest.main()

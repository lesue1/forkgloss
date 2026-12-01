import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from export_note import recover, render
from handoff import select
EX=ROOT/'examples'
REPO=EX/'repo'


class Notes(unittest.TestCase):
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


if __name__=='__main__':
    unittest.main()

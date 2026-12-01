import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TRIAL = ROOT/'next-trial'
sys.path.insert(0,str(TRIAL))
spec=importlib.util.spec_from_file_location('reciprocal_score',TRIAL/'local_score.py')
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
from local_transfer import FIELDS, options, reader_prompt, writer_prompt
from receiver import jsonlines, read_lines


class Transfer(unittest.TestCase):
    def test_sender_and_receiver_prompt_boundaries(self):
        case={'issue':1268,'probe':'future question','options':['x','y','z']}
        self.assertEqual(options(case),['x','z','y'])
        self.assertNotIn(case['probe'],writer_prompt('summarize','source body','json'))
        note='  exact whitespace\n> note\n'
        reader=reader_prompt(case,note)
        self.assertIn(note,reader)
        self.assertNotIn('source body',reader)
        self.assertNotIn('[No handoff supplied.]',reader_prompt(case,''))
        self.assertIn('[No handoff supplied.]',reader_prompt(case,None))
        self.assertIsNone(module.choice('B'))
        self.assertEqual(module.choice('"B"'),'B')

    def test_budgets_and_transfer_integrity(self):
        self.assertFalse(module.note_stats('word '*56,'prose')['within_budget'])
        valid=json.dumps(dict.fromkeys(FIELDS,'yes'))
        self.assertEqual(module.note_stats(valid,'json'),{'words':4,'within_budget':True,'valid_four_field_json':True})
        self.assertFalse(module.note_stats('[]','json')['valid_four_field_json'])
        rows=read_lines(TRIAL/'local-responses.jsonl')
        row=next(r for r in rows if r['stage']=='reader' and r['form']=='prose')
        row['note_sha256']='0'*64
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'altered.jsonl'
            path.write_text(jsonlines(rows),encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'differs from writer'):
                module.score(path)


if __name__=='__main__':
    unittest.main()

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from draft import pack_draft, read_json, review
from handoff import select

CASE = ROOT/'examples/stagger'
REPO = ROOT/'examples/repo'
PACK = read_json(CASE/'handoff.json')
DRAFT = read_json(CASE/'local-draft.json')
WITNESS = read_json(CASE/'witness.json')


class DraftWorkflow(unittest.TestCase):
    def compare(self, draft, repo, decision, expected, code):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'draft.json'
            path.write_text(json.dumps(draft))
            python=[sys.executable,str(ROOT/'draft.py'),'check',str(path),'--repo',str(repo)]
            node=['node',str(ROOT/'draft-check.mjs'),str(path),str(repo)]
            if decision is not None:
                selected=path.with_name('decision.json')
                selected.write_text(json.dumps(decision))
                python+=['--decision',str(selected)]
                node.append(str(selected))
            for cmd in [python,node]:
                output=subprocess.run(cmd,capture_output=True,text=True)
                self.assertEqual(output.returncode,code,output.stderr)
                if expected:
                    self.assertEqual(json.loads(output.stdout),expected)
                else:
                    self.assertTrue(output.stderr)

    def test_creation_preserves_open_handoff(self):
        generated=pack_draft(PACK,'first_column',DRAFT['assumption']['reason'],WITNESS,
                             (CASE/'first-column.patch').read_bytes().decode(),REPO)
        self.assertEqual(generated,DRAFT)
        self.assertIsNone(generated['handoff']['selection'])
        self.assertIsNot(generated['handoff'],PACK)

    def test_unresolved(self):
        out={'status':'awaiting_user','assumed':'first_column','question':PACK['question']}
        self.compare(DRAFT,REPO,None,out,2)
        self.compare(DRAFT,REPO,PACK,out,2)

    def test_agree_and_reverse(self):
        for choice,status,value,code in [('first_column','ready_for_review',False,0),
                                         ('all_columns','revise_draft',True,2)]:
            selected=select(PACK,choice,'Test clarification for '+choice)
            out=dict(status=status,assumed='first_column',chosen=choice,witness_expected=value,
                     statement=selected['selection']['statement'])
            self.compare(DRAFT,REPO,selected,out,code)

    def test_against_stale_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.compare(DRAFT,tmp,select(PACK,'first_column','Test choice.'),
                         {'status':'review_evidence','files':list(PACK['files'])},2)

    def test_detects_corrupt_text_and_outcomes(self):
        damaged=copy.deepcopy(DRAFT);damaged['patch']['text']+='changed'
        self.compare(damaged,REPO,None,None,1)
        damaged=copy.deepcopy(DRAFT);damaged['witness']['outcomes']['first_column']=0
        self.compare(damaged,REPO,None,None,1)

    def test_rejects_irrelevant_example(self):
        damaged=copy.deepcopy(DRAFT);damaged['witness']['input']['row']=1
        self.compare(damaged,REPO,None,None,1)
        with self.assertRaises(ValueError):
            pack_draft(PACK,'first_column','reason',damaged['witness']['input'],'patch',REPO)

    def test_unrelated_selection(self):
        wrong=select(PACK,'first_column','Test choice.');wrong['quote']='Different source.'
        self.compare(DRAFT,REPO,wrong,None,1)

    def test_contradictory_assumption_state(self):
        wrong=copy.deepcopy(DRAFT);wrong['handoff']=select(PACK,'first_column','Test choice.')
        self.compare(wrong,REPO,None,None,1)


if __name__=='__main__':
    unittest.main()

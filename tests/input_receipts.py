"""Offline receiver verification from the files the host actually selected."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from handoff import evaluate
from mcp_server import snapshot, verify_receipt


class Receipts(unittest.TestCase):
    def test_wrong_input_same_decision_and_wrong_boolean(self):
        pack, pack_hash=snapshot(ROOT/'examples/padded.handoff.json')
        repo=ROOT/'examples/repo'
        values={'source_length':0,'width':1}
        bound={'handoff_sha256':pack_hash,'input_sha256':'1'*64,'inputs':values}
        record={**bound,'result':evaluate(pack,values,repo)}
        self.assertEqual(verify_receipt(pack,repo,bound,record)['status'],'verified')
        other=dict(record,inputs={'source_length':0,'width':5})
        self.assertEqual(verify_receipt(pack,repo,bound,other),{'status':'binding_mismatch','fields':['inputs']})
        bad=copy.deepcopy(record)
        bad['result']['outcomes']['minimum_width']=0
        self.assertEqual(verify_receipt(pack,repo,bound,bad)['status'],'result_mismatch')
        with tempfile.TemporaryDirectory() as empty:
            self.assertEqual(verify_receipt(pack,empty,bound,record)['status'],'review_evidence')

    def test_cli_works_without_the_mcp_sdk_and_hashes_exact_bytes(self):
        source=ROOT/'examples/cache.handoff.json'
        pack, pack_hash=snapshot(source)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'case.json'
            path.write_bytes(b'{"ttl":10}\r\n')
            values, input_hash=snapshot(path)
            record={'inputs':values,'handoff_sha256':pack_hash,'input_sha256':input_hash,'result':evaluate(pack,values,ROOT)}
            saved=Path(tmp)/'receipt.json'
            saved.write_text(json.dumps(record),encoding='utf-8')
            args=[sys.executable,'-S',str(ROOT/'mcp_server.py'),'--handoff',str(source),'--input',str(path),
                  '--repo',str(ROOT),'--verify-receipt',str(saved)]
            result=subprocess.run(args,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(json.loads(result.stdout)['result']['status'],'need_input')
            path.write_bytes(b'{"ttl":10}\n')
            result=subprocess.run(args,capture_output=True,text=True)
            self.assertEqual(result.returncode,2)
            self.assertEqual(json.loads(result.stdout),{'status':'binding_mismatch','fields':['input_sha256']})
            path.write_bytes(b'{"ttl":1,"ttl":10}')
            self.assertEqual(subprocess.run(args,capture_output=True).returncode,1)


if __name__=='__main__':
    unittest.main()

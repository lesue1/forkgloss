import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import tracemalloc
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from forkgloss import audit
from handoff import select, validate, witness

EX = ROOT/'examples'
REPO = EX/'repo'
PACK = EX/'headers.handoff.json'
DATA = json.loads(PACK.read_text())
SCENARIOS = json.loads((EX/'scenarios.json').read_text())


class Workflow(unittest.TestCase):
    def test_audit_memory_stays_below_the_evidence_file_size(self):
        # Trace only the audit, outside fixture construction. Leave ample
        # headroom for buffering without allowing a full-file allocation.
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'evidence.bin'
            data = b'abcdefgh' * (1024 * 1024) + b'end'
            path.write_bytes(data)
            expected = hashlib.sha256(data).hexdigest()
            del data
            tracing = tracemalloc.is_tracing()
            if not tracing:
                tracemalloc.start()
            try:
                tracemalloc.reset_peak()
                initial = tracemalloc.get_traced_memory()[0]
                stale = audit({path.name: expected}, tmp)
                peak = tracemalloc.get_traced_memory()[1] - initial
            finally:
                if not tracing:
                    tracemalloc.stop()
            self.assertEqual(stale, [])
            self.assertLess(peak, 2 * 1024 * 1024)

    def test_distinguishing_input(self):
        result = witness(DATA,SCENARIOS,REPO)
        self.assertEqual(result['index'],1)
        self.assertEqual(result['inputs'],SCENARIOS[1])
        self.assertEqual(result['status'],'ask')
        self.assertEqual(witness(DATA,SCENARIOS[:1],REPO),{'status':'no_witness_in_sample','checked':1})

    def test_selection_round_trip(self):
        previous=copy.deepcopy(DATA)
        chosen=select(DATA,'per_batch','One header per batch.')
        self.assertEqual(DATA,previous)
        self.assertEqual(chosen['candidates'],previous['candidates'])
        self.assertEqual(validate(json.loads(json.dumps(chosen))),chosen)
        with self.assertRaises(ValueError):
            select(chosen,'per_item','A different instruction.')
        with self.assertRaises(ValueError):
            select(DATA,'unlisted','A different model.')
        with self.assertRaises(ValueError):
            select(DATA,'per_batch','   ')

    def test_file_to_file_transfer(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/'export.json'
            # Capture ASCII JSON exactly as a file. Deliver only this file to the receiver.
            encoded=subprocess.check_output([sys.executable,str(ROOT/'handoff.py'),'select',str(PACK),'per_batch','--statement','每批只计一次。'])
            target.write_bytes(encoded)
            receiver=subprocess.check_output(['node',str(ROOT/'cli.mjs'),str(target),str(EX/'changed.json'),str(REPO)],cwd=tmp)
            self.assertEqual(json.loads(receiver),{'status':'selected','value':True,'outcomes':{'per_batch':True}})
            stale=subprocess.check_output(['node',str(ROOT/'cli.mjs'),str(target),str(EX/'changed.json'),tmp],cwd=tmp)
            self.assertEqual(json.loads(stale)['status'],'review_evidence')


if __name__ == '__main__':
    unittest.main()

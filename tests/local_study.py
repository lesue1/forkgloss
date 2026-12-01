import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'bench'))
from local_receiver import MODELS, RESPONSE_FORMAT, trials, validate_log
from local_score import fenced_answer, summarize
from receiver import compact, design, digest, jsonlines
from reproduce import RUNS


class LocalStudy(unittest.TestCase):
    def test_missing_transport_fence_and_matched_answers(self):
        tasks = trials()
        _, version, seed, *_ = RUNS[1]
        _, organizer = design(seed, version)
        expected = {x['case']: x['answer'] for x in organizer.values()}
        case = next(c for c, a in expected.items() if a['status'] == 'ask')
        prompts = {f: p for c, f, p in tasks if c == case}

        def row(form, text):
            return dict(case=case, form=form, prompt_sha256=digest(prompts[form]), text=text,
                        prompt_tokens=3, completion_tokens=2, cached_tokens=0, latency_ms=9, finish_reason='stop')
        raw = compact(expected[case])
        rows = [row('prose',raw), row('json', '```json\n'+raw+'\n```'), row('infix', '{"status":"agree","outcomes":{}}')]
        rows[1]['finish_reason'] = 'length'
        error = {k: rows[0][k] for k in ('case','form','prompt_sha256')}
        records = [dict(error, transport_error='disconnected'), *rows]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'log.jsonl'
            path.write_text(jsonlines(records),encoding='utf-8')
            study = summarize(path, 'qwen')
        prose, desc, infix = (study['forms'][f] for f in ('prose','json','infix'))
        self.assertEqual((prose['strict_correct'], prose['missing'], prose['transport_errors']), (1,17,1))
        self.assertEqual((desc['invalid'],desc['strict_correct'],desc['truncated'],desc['correct_with_fence_unwrapped']), (1,0,1,1))
        self.assertEqual((infix['valid_wrong'],infix['wrong_agreement_on_ask']), (1,1))
        self.assertEqual(study['paired_with_prose']['json']['only_prose_correct'], 1)
        self.assertEqual(study['paired_with_prose']['toon']['matched_cases'], 0)
        self.assertIsNone(fenced_answer('I think:\n```json\n'+raw+'\n```'))
        self.assertEqual(fenced_answer('```\r\n'+raw+'\r\n```'), json.loads(raw))
        for changed in (dict(rows[0],latency_ms=True),dict(rows[0],text=None),dict(rows[0],prompt_sha256='wrong'),
                        dict(rows[0],model_sha256=MODELS['smollm2'][1])):
            with self.assertRaises(ValueError):
                validate_log([changed],tasks,'qwen')
        with self.assertRaises(ValueError):
            validate_log([rows[0],rows[0]],tasks,'qwen')
        with self.assertRaises(ValueError):
            validate_log(rows,tasks,'smollm2')

    def test_followup_does_not_mix_unconstrained_answers(self):
        tasks = trials()
        case, form, prompt = next(t for t in tasks if t[1] == 'prose')
        row = dict(case=case, form=form, prompt_sha256=digest(prompt), text='{}', prompt_tokens=1,
                   completion_tokens=1, cached_tokens=0, latency_ms=2, finish_reason='stop')
        with self.assertRaisesRegex(ValueError, 'decoding'):
            validate_log([row],tasks,'qwen',constrained=True)
        with self.assertRaisesRegex(ValueError, 'decoding'):
            validate_log([dict(row,decoding='json_schema')],tasks,'qwen')
        protocol=(ROOT/'bench/response-shape-protocol.md').read_text(encoding='utf-8')
        self.assertEqual(json.loads(protocol.split('```json\n')[1].split('\n```')[0]),RESPONSE_FORMAT)

    def test_registered_size_and_order(self):
        tasks = trials()
        self.assertEqual(tasks, trials())
        self.assertEqual(len(tasks),108)
        self.assertEqual(len(set((c,f) for c,f,_ in tasks)),108)
        self.assertEqual(len(set(p for _,_,p in tasks)),108)


if __name__ == '__main__':
    unittest.main()

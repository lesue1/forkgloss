import json
from collections import Counter, defaultdict
from pathlib import Path
import tempfile
import unittest
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'bench'))
from receiver import ARMS, SCHEMA, design, digest, get_key, parsed_response, prepare, read_lines, score


class ReceiverBench(unittest.TestCase):
    def test_design_is_balanced_and_packets_exclude_the_key(self):
        for seed in (0, 33, 71, 128):
            packets, key = design(seed)
            arms_by_case = defaultdict(list)
            for number, packet in enumerate(packets, 1):
                self.assertEqual(len(packet), 18)
                self.assertEqual({frozenset(r) for r in packet}, {frozenset(('ticket','prompt'))})
                items = [key[r['ticket']] for r in packet]
                self.assertEqual(len({item['case'] for item in items}), 18)
                self.assertEqual(Counter(item['arm'] for item in items), dict.fromkeys(ARMS,3))
                for family in ('stagger','cache','batch'):
                    family_items = [x for x in items if x['case'].startswith(family+'-')]
                    self.assertEqual({x['arm'] for x in family_items}, set(ARMS))
                    selected_values = [next(iter(x['answer']['outcomes'].values())) for x in family_items
                                       if x['answer']['status']=='selected']
                    self.assertCountEqual(selected_values, [True,False])
                for item,record in zip(items,packet):
                    self.assertEqual(item['session'],number)
                    self.assertEqual(item['prompt_sha256'],digest(record['prompt']))
                    self.assertEqual(item['prompt_bytes'],len(record['prompt'].encode()))
                    arms_by_case[item['case']].append(item['arm'])
            for arms in arms_by_case.values():
                self.assertCountEqual(arms,ARMS)
            self.assertEqual(len(key),108)
            for case in arms_by_case:
                items = [v for v in key.values() if v['case']==case]
                self.assertTrue(all(v['answer']==items[0]['answer'] for v in items))
                prompts = {key[r['ticket']]['arm']:r['prompt'] for packet in packets for r in packet
                           if key[r['ticket']]['case']==case}
                observations = [v.split('Prior observations of the open alternatives: ')[1].split('\n\nNew input')[0]
                                for k,v in prompts.items() if k.endswith('+witness')]
                self.assertEqual(len(set(observations)),1)
                self.assertEqual(len({v.split('New input\n')[1] for v in prompts.values()}),1)

    def test_scoring_missing_invalid_retries_and_unknown_measurements(self):
        packets,key=design(0)
        ticket=packets[0][0]['ticket']
        item=key[ticket]
        correct=json.dumps(item['answer'])
        row={'ticket':ticket,'attempts':['bad',correct],'metrics':[{'input_tokens':20},{'input_tokens':30}]}
        report=score(key,[row],{1})
        arm=report['arms'][item['arm']]
        self.assertEqual([arm[k] for k in ('answered','missing','first_correct','final_correct','invalid_first','attempts','retries')],
                         [1,2,0,1,1,2,1])
        self.assertEqual(arm['input_tokens'],50)
        self.assertIsNone(arm['output_tokens'])
        self.assertEqual(arm['prompt_bytes_if_resent'],2*item['prompt_bytes'])
        self.assertEqual(sum(v['missing'] for v in report['arms'].values()),17)
        for bad in ([row,row], [dict(row,ticket='other')], [dict(row,ticket=packets[1][0]['ticket'])],
                    [dict(row,metrics=[])], [dict(row,metrics=[{}, {'latency_ms':True}])]):
            with self.assertRaises(ValueError):
                score(key,bad,{1})
        for raw in ['{"status":"agree","outcomes":{"x":0}}',
                    '{"status":"agree","outcomes":{"x":true,"x":false}}','[]','{}']:
            self.assertIsNone(parsed_response(raw))

    def test_recover_design_and_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)/'trial'
            prepare(base, 0)
            self.assertEqual(len(list(base.iterdir())),7)
            self.assertEqual(get_key(base/'organizer.json'),(SCHEMA,design(0)[1]))
            self.assertEqual(read_lines(base/'receiver-1.jsonl'),design(0)[0][0])
            with self.assertRaises(ValueError):
                prepare(base,99)
            p=base/'organizer.json'
            doc=json.loads(p.read_text())
            del doc['tickets'][next(iter(doc['tickets']))]
            p.write_text(json.dumps(doc))
            with self.assertRaises(ValueError):
                get_key(p)
            p.write_text('{"ticket":"a","ticket":"b"}\n')
            with self.assertRaisesRegex(ValueError,'line 1'):
                read_lines(p)


if __name__ == '__main__':
    unittest.main()

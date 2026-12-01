"""Build the redistributable log from a full local run and the original verified threads."""
import argparse
from collections import defaultdict
from difflib import SequenceMatcher
import json
from pathlib import Path

from local_score import WORDS, note_stats, score
from local_transfer import SOURCES, source_text
from receiver import jsonlines, read_lines


def public_rows(raw, directory):
    # Validate complete original prompts and writer-to-receiver transfer before removing text.
    score(raw, directory)
    sources = {m['issue']:WORDS.findall(source_text(directory,m).lower())
               for m in json.loads(SOURCES.read_text(encoding='utf-8'))}
    copied = defaultdict(int)
    rows = read_lines(raw)
    for row in rows:
        if row['stage'] != 'writer':
            continue
        text = row['text']
        issue = row['issue']
        blocks = SequenceMatcher(None,WORDS.findall(text.lower()),sources[issue],autojunk=False).get_matching_blocks()
        overlap = sum(b.size for b in blocks if b.size>=5)
        if max(b.size for b in blocks)>=12 or copied[issue]+overlap>20:
            row['note_metrics'] = note_stats(text,row['form'])
            row['withheld'] = 'upstream quotation'
            del row['text']
        else:
            copied[issue] += overlap
    return rows


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw_log',type=Path)
    parser.add_argument('sources',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    data=jsonlines(public_rows(args.raw_log,args.sources)).encode()
    with args.output.open('xb') as output:
        output.write(data)

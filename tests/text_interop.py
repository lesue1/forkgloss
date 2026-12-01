"""Round-trip protocol text fields through both SDKs and enforce the Unicode wire profile."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from draft import review
from forkgloss import select, validate

EXAMPLES = ROOT / 'examples'
REPO = EXAMPLES / 'repo'
CORE_FIELDS = [('goal',), ('quote',), ('question',), ('candidates', 0, 'label'),
               ('selection', 'statement')]
DRAFT_FIELDS = [('assumption', 'reason'), ('patch', 'text')]
NODE = """
import {readFileSync} from 'node:fs';
import {validate} from './handoff.mjs';
import {reviewDraft} from './draft.mjs';
const rows = JSON.parse(readFileSync(0, 'utf8'));
const actual = rows.map(({kind, doc}) => {
  const original = JSON.stringify(doc);
  try {
    if (kind === 'draft') reviewDraft(doc, 'examples/repo');
    else validate(doc);
  } catch (error) {
    return error.message;
  }
  return JSON.stringify(doc) === original ? 'preserved' : 'mutated';
});
process.stdout.write(JSON.stringify(actual));
"""


def corpus():
    blank = [9, 10, 11, 12, 13, 28, 29, 30, 31, 32, 133, 160, 5760,
             *range(8192, 8203), 8232, 8233, 8239, 8287, 12288, 65279]
    empty = ''.join(map(chr, blank))
    cases = [(value, 'expected nonblank text') for value in ['', empty, *map(chr, blank)]]
    cases.extend((value, 'expected Unicode scalar text') for value in [
        '\ud800', '\udfff', 'a\ud800b', '\udfff\ud800', '\ud801\ud803'])
    cases.extend((value, 'preserved') for value in [
        '中文说明', '👩‍💻', 'أَ', 'é', 'e\u0301', ' \ufeff 原样\r\n', empty + 'x' + empty])
    return cases


def check():
    pack = json.loads((EXAMPLES / 'headers.handoff.json').read_text())
    opened = select(pack, pack['candidates'][0]['id'], 'Use one header per batch.')
    draft = json.loads((EXAMPLES / 'stagger/local-draft.json').read_text())
    rows, expected = [], []
    for kind, source, fields in [('handoff', opened, CORE_FIELDS), ('draft', draft, DRAFT_FIELDS)]:
        for path in fields:
            for value, outcome in corpus():
                doc = copy.deepcopy(source)
                parent = doc
                for part in path[:-1]:
                    parent = parent[part]
                parent[path[-1]] = value
                if path == ('patch', 'text') and outcome == 'preserved':
                    doc['patch']['sha256'] = hashlib.sha256(value.encode()).hexdigest()
                before = copy.deepcopy(doc)
                try:
                    if kind == 'draft':
                        review(doc, REPO)
                    else:
                        validate(doc)
                    actual = 'preserved' if before == doc else 'mutated'
                except ValueError as error:
                    actual = str(error)
                assert actual == outcome, (path, repr(value), actual, outcome)
                rows.append({'kind': kind, 'doc': doc})
                expected.append(outcome)
    raw = subprocess.check_output(['node', '--input-type=module', '-e', NODE],
                                  cwd=ROOT, input=json.dumps(rows), text=True)
    actual = json.loads(raw)
    assert len(actual) == len(rows)
    for index, (found, want) in enumerate(zip(actual, expected)):
        assert found == want, (index, found, want)
    print(f'Both SDKs agreed on {len(rows)} Unicode field checks, including exact text preservation.')


if __name__ == '__main__':
    check()

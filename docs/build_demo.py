"""Build the standalone HTML demos with the same interpreter as the Node SDK."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
engine = (ROOT / 'handoff.mjs').read_text(encoding='utf-8').replace('export function ', 'function ')

for template, output, sources in [
    ('demo.template', 'offline-handoff.html', {'__PACK__': 'budget.handoff.json'}),
    ('witness.template', 'witness-lab.html', {'__PACK__': 'cache.handoff.json',
                                             '__SCENARIOS__': 'cache.scenarios.json'}),
]:
    page = (ROOT / 'docs' / template).read_text(encoding='utf-8').replace('__ENGINE__', engine)
    for marker, filename in sources.items():
        fixture = json.loads((ROOT / 'examples' / filename).read_text(encoding='utf-8'))
        # JSON embedded in a script element must not create an HTML closing tag.
        literal = json.dumps(fixture, ensure_ascii=True).replace('<', r'\u003c')
        page = page.replace(marker, literal)
    (ROOT / output).write_bytes(page.encode('utf-8'))

import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
engine = (root/'handoff.mjs').read_text(encoding='utf-8').replace('export function ', 'function ')
pack = json.loads((root/'examples/budget.handoff.json').read_text(encoding='utf-8'))
html = (root/'docs/demo.template').read_text(encoding='utf-8')
html = html.replace('__ENGINE__',engine).replace('__PACK__',json.dumps(pack,ensure_ascii=True))
(root/'offline-handoff.html').write_text(html,encoding='utf-8')

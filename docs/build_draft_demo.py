import json
from pathlib import Path
import sys
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from draft import read_json, review
from handoff import select
case=root/'examples/stagger'
draft=read_json(case/'local-draft.json')
repo=root/'examples/repo'
views={'open':review(draft,repo)}
for cid in ('first_column','all_columns'):
    views[cid]=review(draft,repo,select(draft['handoff'],cid,'Simulated choice: '+cid))
data=dict(views=views,results=read_json(root/'study/patch-results.json'))
page=(root/'docs/draft.template').read_text(encoding='utf-8')
page=page.replace('__REPLAY__',json.dumps(data,ensure_ascii=True).replace('<',r'\u003c'))
(root/'draft-review.html').write_text(page,encoding='utf-8')

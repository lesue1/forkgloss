"""Replay only the bundled, known downstream patch in a temporary working copy."""
import hashlib
import json
from itertools import islice, zip_longest, count
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
CASE=ROOT/'examples/stagger'
sys.path.insert(0,str(ROOT))
from draft import read_json, review


def apply_fixture(repo, draft):
    result=review(draft,repo)
    if result['status']!='awaiting_user':
        raise ValueError(result)
    subprocess.run(['git','apply','--check','-'],cwd=repo,input=draft['patch']['text'].encode(),check=True)
    subprocess.run(['git','apply','-'],cwd=repo,input=draft['patch']['text'].encode(),check=True)


def execute(repo, arm):
    sys.path.insert(0,str(repo))
    from more_itertools import stagger
    if not Path(sys.modules['more_itertools'].__file__).resolve().is_relative_to(repo.resolve()):
        raise AssertionError('Unexpected package import')
    checked=0
    fill='PAD'
    for xs in ([],[None],[0,1],[0,None,2,3]):
        for offsets in ((-1,0,1),(0,-1,1),(1,0,-1),(),(2,),(0,-2,1),(0,0,0)):
            columns=[([fill]*(-i)+xs if i<0 else xs[i:]) for i in offsets]
            for longest in (False,True):
                expected=list(zip_longest(*columns,fillvalue=fill)) if longest else list(zip(*columns))
                if longest and arm=='draft' and columns:
                    expected=expected[:len(columns[0])]
                got=list(stagger(iter(xs),offsets=offsets,longest=longest,fillvalue=fill))
                if got!=expected:
                    raise AssertionError((arm,xs,offsets,longest,got,expected))
                checked+=1
    prefix=list(islice(stagger(count(),offsets=(0,-1,1),longest=True),4))
    assert prefix==[(0,None,1),(1,0,2),(2,1,3),(3,2,4)]
    return dict(cases=checked+1,rows=list(stagger(range(4),offsets=(0,-1,1),longest=True)))


def replay():
    upstream=ROOT/'examples/repo'
    draft=read_json(CASE/'local-draft.json')
    original_hash=hashlib.sha256((upstream/'more_itertools/more.py').read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)/'repo';shutil.copytree(upstream,work)
        apply_fixture(work,draft)
        report={}
        for arm,path in [('current',upstream),('draft',work)]:
            res=subprocess.check_output([sys.executable,'-B',str(Path(__file__).resolve()),'--worker',arm,str(path)])
            report[arm]=json.loads(res)
    assert len(report['current']['rows'])==5 and len(report['draft']['rows'])==4
    assert hashlib.sha256((upstream/'more_itertools/more.py').read_bytes()).hexdigest()==original_hash
    return report


if __name__=='__main__':
    if len(sys.argv)==4 and sys.argv[1]=='--worker':
        print(json.dumps(execute(Path(sys.argv[3]),sys.argv[2])))
    elif len(sys.argv)==1:
        print(json.dumps(replay(),indent=2))
    else:
        sys.exit('Usage: python tests/patch_replay.py')

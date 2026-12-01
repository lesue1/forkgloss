"""Run a local two-way writer/receiver pilot with source-hash checks and no-note controls."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'bench'))
from local_receiver import MODELS, post_chat, server
from receiver import compact, digest

SOURCES = ROOT/'study/source-manifest.json'
CASES = HERE/'cases.json'
FORMS = ('prose', 'json')
FIELDS = ('observed_behavior','unresolved_choices','discriminating_example','task_status')
CHOICE = {'type':'json_schema','json_schema':{'name':'choice','schema':{'type':'string','enum':list('ABC')}}}


def source_refs(item):
    base = 'https://api.github.com/repos/more-itertools/more-itertools/'
    return [(item['body'],base+'issues/'+str(item['issue'])), *[
        (comment,base+'issues/comments/'+str(comment['id'])) for comment in item['comments']]]


def fetch(directory):
    directory.mkdir(parents=True,exist_ok=True)
    for item in json.loads(SOURCES.read_text(encoding='utf-8')):
        for ref,url in source_refs(item):
            path = directory/f"{ref['id']}.txt"
            if path.exists():
                if hashlib.sha256(path.read_bytes()).hexdigest()!=ref['body_sha256']:
                    raise ValueError(f'existing snapshot differs: {path.name}')
                continue
            with urlopen(Request(url,headers={'Accept':'application/vnd.github+json'}),timeout=30) as response:
                obj = json.load(response)
            data = obj['body'].encode('utf-8')
            if obj['id'] != ref['id'] or hashlib.sha256(data).hexdigest()!=ref['body_sha256']:
                raise ValueError(f"upstream content differs from the frozen snapshot: {ref['id']}")
            with path.open('xb') as file:
                file.write(data)


def source_text(directory,item):
    chunks = ['Title: '+item['body']['title']]
    for i,(ref,_) in enumerate(source_refs(item)):
        data = (directory/f"{ref['id']}.txt").read_bytes()
        if hashlib.sha256(data).hexdigest()!=ref['body_sha256']:
            raise ValueError('source bytes differ from manifest')
        chunks.append(('Issue body' if i==0 else f'Comment {i}')+'\n'+data.decode('utf-8'))
    return '\n\n'.join(chunks)


def writer_prompt(instruction, source, form):
    response = ('Write an ordinary prose note in your own words.' if form=='prose' else
                'Return one JSON object containing four string values named '+', '.join(FIELDS)+'. Use your own words.')
    return instruction+' '+response+' Use at most 55 words.\n\nSource thread\n'+source


def options(case):
    order = (0,2,1) if case['issue']==1268 else (0,1,2)
    return [case['options'][i] for i in order]


def reader_prompt(case, note):
    choices = '\n'.join(f'{letter}. {label}' for letter,label in zip('ABC',options(case)))
    visible = '[No handoff supplied.]' if note is None else note
    return ('You are the next coding assistant. Choose the best-supported option. '
            'Return one JSON string: "A", "B", or "C".\n\nHandoff\n'+visible+'\n\nContinuation\n'+case['probe']+'\n'+choices)


def reply(base, prompt, reading):
    request = {'model':'forkgloss-local','messages':[{'role':'user','content':prompt}],
               'temperature':0,'seed':1,'cache_prompt':False,'max_tokens':16 if reading else 256}
    if reading:
        request['response_format'] = CHOICE
    response,elapsed = post_chat(base,request)
    choice = response['choices'][0]
    return {'text':choice['message']['content'],'stop':choice['finish_reason'],
            'usage':response['usage'],'latency_ms':elapsed}


def collect(args, log):
    cases = json.loads(CASES.read_text(encoding='utf-8'))
    threads = {item['issue']:source_text(args.sources,item) for item in json.loads(SOURCES.read_text(encoding='utf-8'))}
    notes = {}
    models = [('qwen',args.qwen),('smollm2',args.smol)]
    for model,gguf in models:
        with server(args.server.resolve(), gguf, model) as base:
            for case in cases:
                for form in FORMS:
                    issue = case['issue']
                    prompt = writer_prompt(case['sender_instruction'],threads[issue],form)
                    output = reply(base,prompt,False)
                    text = output['text']
                    notes[model,issue,form] = text
                    log({'stage':'writer','model':model,'issue':issue,'form':form,'prompt_sha256':digest(prompt),
                         'note_sha256':digest(text),**output})
        print(model,'finished writing',flush=True)
    for model,gguf in models:
        writer = next(k for k in MODELS if k!=model)
        with server(args.server.resolve(), gguf, model) as base:
            for case in cases:
                for form in ('no_note',*FORMS):
                    issue = case['issue']
                    note = None if form=='no_note' else notes[writer,issue,form]
                    text = reader_prompt(case,note)
                    log({'stage':'reader','model':model,'writer':None if note is None else writer,
                         'issue':issue,'form':form,'prompt_sha256':digest(text),
                         'note_sha256':None if note is None else digest(note),**reply(base,text,True)})
        print(model,'finished receiving',flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command',required=True)
    fetch_cmd = sub.add_parser('fetch')
    fetch_cmd.add_argument('sources',type=Path)
    run = sub.add_parser('run')
    for name in ('sources','server','qwen','smol','output'):
        run.add_argument('--'+name,required=True,type=Path)
    args=parser.parse_args()
    if args.command=='fetch':
        fetch(args.sources)
    else:
        with args.output.open('x',encoding='utf-8',newline='\n') as stream:
            def write(record):
                print(compact(record),file=stream,flush=True)
            collect(args,write)

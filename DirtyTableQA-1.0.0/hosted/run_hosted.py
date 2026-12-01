"""Collect/evaluate a fixed hosted model on the relational DirtyTableQA inputs."""
import argparse,csv,hashlib,json,os,sys,time
from collections import Counter,defaultdict
from datetime import datetime,timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request,urlopen

ROOT=Path(__file__).resolve().parent
MODEL='koboldcpp/Qwen3-14B'
URL='https://oai.aihorde.net/v1/chat/completions'
CONFIGS=[('csv','direct'),('json','direct'),('csv','verify'),('json','verify')]
def stamp():return datetime.now(timezone.utc).isoformat(timespec='seconds')
def digest(msg):return hashlib.sha256(json.dumps(msg).encode()).hexdigest()
def append(path,obj):
    with path.open('a',encoding='utf-8') as f:
        f.write(json.dumps(obj,ensure_ascii=False)+'\n')
        f.flush();os.fsync(f.fileno())
def read(path):return [json.loads(l) for l in path.read_text(encoding='utf-8').splitlines() if l] if path.is_file() else []
def complete(body):
    req=Request(URL,data=json.dumps(body).encode(),headers={'Authorization':'Bearer 0000000000','Content-Type':'application/json','User-Agent':'DirtyTableQA-research/1.0'})
    with urlopen(req,timeout=190) as response:return json.load(response)
def record(data,key,fmt,prompt,start):
    choice=data['choices'][0];raw=choice['message']['content']
    if data.get('model')!=MODEL or not isinstance(raw,str):
        raise ValueError('Unexpected model identity or missing text content')
    return dict(request_hash=key,format=fmt,prompt=prompt,requested_model=MODEL,returned_model=data['model'],
                response=raw,finish_reason=choice.get('finish_reason'),usage=data.get('usage'),
                requested_utc=start,completed_utc=stamp())
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--benchmark',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--import-probe',type=Path)
    args=p.parse_args();sys.path.insert(0,str(args.benchmark.resolve()));from experiment import messages
    cases=read(args.benchmark/'cases.jsonl');assert len(cases)==96 and all(r['split']=='test' for r in cases)
    out=args.output;out.mkdir(exist_ok=True,parents=True); log=out/'responses.jsonl'
    existing=read(log); seen={r['request_hash'] for r in existing};assert len(seen)==len(existing)
    if args.import_probe and not seen:
        req=json.loads(args.import_probe.read_text());m=req['request']['messages']
        c=next(c for c in cases if c['case_id']==req['case_id'])
        assert m==messages(c,'csv','direct') and req['endpoint']==URL and req['request']==dict(model=MODEL,messages=m,temperature=0,max_tokens=48)
        r=record(req['response'],digest(m),'csv','direct',datetime.fromtimestamp(req['unix_time'],timezone.utc).isoformat())
        append(log,r);seen.add(r['request_hash'])
    todo={}
    for fmt,strategy in CONFIGS:
        for c in sorted(cases,key=lambda r:r['condition']!='clean'):
            m=messages(c,fmt,strategy);k=digest(m);todo.setdefault(k,(fmt,strategy,m))
    assert len(todo)==224 and seen<=set(todo)
    for k,(fmt,strategy,m) in todo.items():
        if k in seen:continue
        body=dict(model=MODEL,messages=m,temperature=0,max_tokens=48)
        for attempt in range(1,5):
            start=stamp()
            try:
                data=complete(body);r=record(data,k,fmt,strategy,start);break
            except Exception as err:
                status=err.code if isinstance(err,HTTPError) else None
                info=(err.read(1200).decode(errors='replace') if isinstance(err,HTTPError) else str(err))
                append(out/'transport.jsonl',dict(utc=start,hash=k,attempt=attempt,error=type(err).__name__,status=status,detail=info))
                if status in (400,401,403,404) or attempt==4:raise
                wait=int(err.headers.get('Retry-After','0')) if isinstance(err,HTTPError) and str(err.headers.get('Retry-After','')).isdigit() else 0
                time.sleep(max(wait,min(55,5*2**attempt)))
        append(log,r);seen.add(k)
        if len(seen)%8==0:print(stamp(),len(seen),'/224',flush=True)
        time.sleep(0.8)
    print('Completed',len(seen),'unique hosted requests.')
if __name__=='__main__':main()

"""Run the prospectively specified CSV/direct constrained-decoding diagnostic."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import build_opener, ProxyHandler, Request

HERE = Path(__file__).resolve().parent
GRAMMAR = 'root ::= "UNANSWERABLE" | [+-]? [0-9]+'

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model',choices=('llama','smol'))
    for key in ['benchmark','weights','server','output']:
        parser.add_argument('--'+key,type=Path,required=True)
    args=parser.parse_args()
    sys.path.insert(0,str(args.benchmark.resolve()))
    from experiment import messages
    registry=json.loads((args.benchmark/'models.json').read_text())
    alias, checksum=registry[args.model][:2]
    h=hashlib.sha256()
    with args.weights.open('rb') as f:
        for piece in iter(lambda:f.read(4194304),b''):
            h.update(piece)
    if h.hexdigest()!=checksum:
        raise ValueError('weight digest mismatch')
    cases=[json.loads(s) for s in (args.benchmark/'cases.jsonl').read_text().splitlines()]
    tasks={}
    for c in cases:
        msg=messages(c,'csv','direct')
        tasks[hashlib.sha256(json.dumps(msg).encode()).hexdigest()] = msg
    assert len(tasks)==56
    args.output.mkdir(exist_ok=True,parents=True)
    trace=args.output/(args.model+'.jsonl')
    seen={r['request_hash'] for r in [json.loads(s) for s in trace.read_text().splitlines()]} if trace.exists() else set()
    if not seen<=tasks.keys():
        raise ValueError('unexpected request hash in checkpoint')
    server=args.server.resolve()
    port={'llama':18671,'smol':18672}[args.model]
    url=f'http://127.0.0.1:{port}'
    env=dict(os.environ,LD_LIBRARY_PATH=str(server.parent)+os.pathsep+os.environ.get('LD_LIBRARY_PATH',''))
    opener=build_opener(ProxyHandler({}))
    with (args.output/(args.model+'_server.log')).open('a') as log:
        proc=subprocess.Popen([str(server),'-m',str(args.weights.resolve()),'-a',alias,'--host','127.0.0.1','--port',str(port),'-c','1536','-t','4','-tb','4','-np','1','--seed','7','-ngl','0'],stdout=log,stderr=log,env=env)
        try:
            for _ in range(120):
                if proc.poll() is not None:
                    raise RuntimeError('local inference server failed at startup')
                try:
                    with opener.open(url+'/health',timeout=2) as res:
                        if json.load(res).get('status')=='ok':
                            break
                except OSError:
                    time.sleep(1)
            else:
                raise TimeoutError('local server health check failed')
            for key,msg in tasks.items():
                if key in seen:continue
                req=Request(url+'/v1/chat/completions',data=json.dumps(dict(model=alias,messages=msg,temperature=0,max_tokens=48,grammar=GRAMMAR)).encode(),headers={'Content-Type':'application/json'})
                with opener.open(req,timeout=150) as res:
                    data=json.load(res)
                assert data['model']==alias
                choice=data['choices'][0]
                record=dict(model=args.model,returned_model=alias,request_hash=key,response=choice['message']['content'],finish_reason=choice.get('finish_reason'),usage=data.get('usage'))
                with trace.open('a') as f:
                    f.write(json.dumps(record)+'\n')
                    f.flush();os.fsync(f.fileno())
                seen.add(key)
                if len(seen)%8==0:print(args.model,len(seen),'of',len(tasks),flush=True)
        finally:
            proc.terminate()
            try:proc.wait(timeout=15)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
    assert len(seen)==56
if __name__=='__main__':
    main()

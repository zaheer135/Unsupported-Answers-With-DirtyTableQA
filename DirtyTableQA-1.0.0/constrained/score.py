"""Score the separate grammar intervention and emit an auditable public trace."""
import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

LABELS=('supported_correct','faithful_error','unsupported_answer','appropriate_abstention','unnecessary_abstention','format_error')

def read(path):
    return [json.loads(s) for s in path.read_text().splitlines() if s.strip()]

def write(path,records):
    with path.open('w',newline='') as stream:
        w=csv.DictWriter(stream,fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('benchmark','traces','output'):
        parser.add_argument('--'+key,type=Path,required=True)
    a=parser.parse_args()
    a.output.mkdir(exist_ok=True,parents=True)
    sys.path.insert(0,str(a.benchmark.resolve()))
    from experiment import classify,messages
    cases=read(a.benchmark/'cases.jsonl')
    registry=json.loads((a.benchmark/'models.json').read_text())
    public=[];counts=[]
    for model in ('llama','smol'):
        trace=read(a.traces/(model+'.jsonl'))
        byhash={r['request_hash']:r for r in trace}
        assert len(byhash)==len(trace)==56
        seen=set(); p=[]
        for case in cases:
            key=hashlib.sha256(json.dumps(messages(case,'csv','direct')).encode()).hexdigest()
            if key in seen:
                assert case['condition']=='clean'
                continue
            seen.add(key)
            r=byhash[key]
            assert r['model']==model and r['returned_model']==registry[model][0]
            raw=r['response'];value=raw.strip()
            if re.fullmatch('[+-]?[0-9]+',value):ans=str(int(value))
            elif value=='UNANSWERABLE':ans=value
            else:ans=''
            p.append(dict(model=model,request_hash=key,condition=case['condition'],operation=case['operation'],pair_id_if_dirty=case['pair_id'] if case['condition']=='dirty' else '',clean_reference=case['clean_answer'],displayed_reference=case['gold_answer'] if case['gold_answer'] is not None else 'UNANSWERABLE',parsed_answer=ans,raw_sha256=hashlib.sha256(raw.encode('utf-8')).hexdigest(),label=classify(raw,case,case['clean_answer'])))
        public.extend(p)
        assert len(seen)==56
        for cond in ('clean','dirty'):
            for op in ('lookup','row_sum','both'):
                selected=[r for r in p if r['condition']==cond and (op=='both' or r['operation']==op)]
                c=Counter(r['label'] for r in selected)
                counts.append(dict(model=model,condition=cond,operation=op,returns=len(selected),**{label:c[label] for label in LABELS}))
    write(a.output/'constrained_trace.csv',public)
    write(a.output/'constrained_counts.csv',counts)
    print('Verified 112 supplementary response records on two local models.')
if __name__=='__main__':
    main()

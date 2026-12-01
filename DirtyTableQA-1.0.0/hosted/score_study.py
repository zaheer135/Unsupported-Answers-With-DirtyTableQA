"""Recreate case-level and grouped outcomes for open-weight and hosted model outputs."""
import argparse,csv,hashlib,json,itertools,statistics,sys
from collections import Counter,defaultdict
from pathlib import Path

LABELS=['supported_correct','faithful_error','unsupported_answer','appropriate_abstention','unnecessary_abstention','format_error']
def load(p):return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
def save(p,records):
    records=list(records)
    with p.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
def grouped(rows,fields):
    groups=defaultdict(list)
    for r in rows:groups[tuple(r[f] for f in fields)].append(r)
    for k,items in sorted(groups.items()):
        cc=Counter(r['dirty_label'] for r in items);num=sum(cc[x] for x in LABELS[:3]);n=len(items)
        yield dict(zip(fields,k),dirty_returns=n,**{s:cc[s] for s in LABELS},
                   supported_displayed_decisions=sum(cc[x] for x in ('supported_correct','faithful_error','appropriate_abstention')),
                   faithful_rate=cc['faithful_error']/n,unsupported_rate=cc['unsupported_answer']/n,
                   unsupported_per_numeric=cc['unsupported_answer']/num if num else 'NA')
def main():
    p=argparse.ArgumentParser();p.add_argument('--benchmark',type=Path,required=True);p.add_argument('--hosted',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    sys.path.insert(0,str(a.benchmark.resolve()));from experiment import classify,messages
    cases=load(a.benchmark/'cases.jsonl'); byid={r['case_id']:r for r in cases};out=a.output;out.mkdir(parents=True,exist_ok=True)
    assert len(cases)==96 and len(byid)==96
    registry=json.loads((a.benchmark/'models.json').read_text())
    h=load(a.hosted); host={r['request_hash']:r for r in h};assert len(host)==len(h)==224
    assert all(r['returned_model']=='koboldcpp/Qwen3-14B' for r in h)
    data=[];operation_clean=[];request_counts=[]
    for model in list(registry)+['hosted_qwen3_14b']:
      for fmt,strategy in itertools.product(('csv','json'),('direct','verify')):
        actual={};pair=defaultdict(dict);caseset=set()
        if model in registry:
            records=load(a.benchmark/'raw'/f'{model}_{fmt}_{strategy}_raw.jsonl')
            for r in records:
                assert r['case_id'] not in caseset and r['returned_model']==registry[model][0]
                caseset.add(r['case_id']);assert actual.setdefault(r['request_hash'],r['response'])==r['response']
            assert caseset==set(byid)
        else:
            actual={r['request_hash']:r['response'] for r in h if (r['format'],r['prompt'])==(fmt,strategy)}
        assert len(actual)==56
        seen=set();use=set()
        for c in cases:
            msg=messages(c,fmt,strategy);rh=hashlib.sha256(json.dumps(msg).encode()).hexdigest();use.add(rh)
            raw=actual[rh];label=classify(raw,c,c['clean_answer']);pair[c['pair_id']][c['condition']]=(c,rh,label)
            if c['condition']=='clean' and rh not in seen:
                seen.add(rh);operation_clean.append(dict(model=model,format=fmt,prompt=strategy,operation=c['operation'],database=c['source_table'],label=label,request_hash=rh))
        assert len(seen)==8 and use==set(actual) and len(pair)==48
        request_counts.append(dict(model=model,format=fmt,prompt=strategy,clean=8,dirty=48,total=56))
        for clean_dirty in pair.values():
            c,cr,cl=clean_dirty['clean'];d,dr,dl=clean_dirty['dirty']
            evidence=('unanswerable' if d['gold_answer'] is None else 'changed' if d['gold_answer']!=d['clean_answer'] else 'preserved')
            data.append(dict(model=model,format=fmt,prompt=strategy,pair_id=d['pair_id'],database=d['source_table'],operation=d['operation'],
                  defect=d['corruption'],severity=d['severity'],reference=evidence,clean_label=cl,dirty_label=dl,clean_request_hash=cr,dirty_request_hash=dr))
    assert len(data)==960 and len(operation_clean)==160 and sum(r['total'] for r in request_counts)==1120
    save(out/'paired_labels.csv',data);save(out/'unique_clean_labels.csv',operation_clean);save(out/'request_counts.csv',request_counts)
    for fname,fields in [('model_totals',['model']),('model_defect_severity',['model','operation','defect','severity']),
                         ('all_strata',['model','format','prompt','operation','defect','severity']),('settings',['model','format','prompt']),
                         ('opportunities',['model','reference']),('defect_severity',['operation','defect','severity'])]:
        save(out/(fname+'.csv'),grouped(data,fields))
    cond=[r for r in data if r['clean_label']=='supported_correct' and r['operation']=='lookup']
    save(out/'lookup_after_correct_clean.csv',grouped(cond,['model','defect']))
    paired=[]
    for model in registry.keys()|{'hosted_qwen3_14b'}:
        subset=[r for r in data if r['model']==model]
        for lab in ['unsupported_answer','faithful_error','format_error']:
            clusters=defaultdict(list)
            for r in subset:clusters[r['database']].append(int(r['dirty_label']==lab)-int(r['clean_label']==lab))
            means=[100*statistics.mean(x) for x in clusters.values()];assert len(means)==4
            boot=sorted(statistics.mean(v) for v in itertools.product(means,repeat=4))
            def quant(p):
                j=p*(len(boot)-1);i=int(j);return boot[i]+(j-i)*(boot[min(i+1,len(boot)-1)]-boot[i])
            paired.append(dict(model=model,outcome=lab,db_count=4,pairs=len(subset),change_pp=statistics.mean(means),lo_95=quant(.025),hi_95=quant(.975)))
    save(out/'paired_differences.csv',sorted(paired,key=lambda r:(r['model'],r['outcome'])))
    print('Verified 1,120 replies across five models and 960 matched dirty outcomes.')
if __name__=='__main__':main()

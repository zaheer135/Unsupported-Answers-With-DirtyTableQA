"""Verify returned requests and calculate observed error rates on the frozen four-database experiment."""
import csv, hashlib, itertools, json, statistics
from collections import Counter, defaultdict
from pathlib import Path
from experiment import messages, classify
ROOT=Path(__file__).resolve().parent
OUT=ROOT/"results"
LABELS=["supported_correct","faithful_error","unsupported_answer","appropriate_abstention","unnecessary_abstention","format_error"]
def read(f):
    return [json.loads(s) for s in f.read_text().splitlines()]
def save(name,rows):
    rows=list(rows)
    with (OUT/name).open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def stats(counts):
    n=sum(counts.values());num=sum(counts[k] for k in LABELS[:3])
    return dict(n=n,**{k:counts[k] for k in LABELS},display_accuracy=(counts["supported_correct"]+counts["faithful_error"]+counts["appropriate_abstention"])/n if n else "NA",
                faithful_rate=counts["faithful_error"]/n if n else "NA",unsupported_rate=counts["unsupported_answer"]/n if n else "NA",
                unsupported_per_numeric=counts["unsupported_answer"]/num if num else "NA")
def table_counts(name,fields,counts):
    save(name,(dict(zip(fields,k),**stats(c)) for k,c in sorted(counts.items())))
def stable_hash(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    OUT.mkdir(exist_ok=True)
    for line in (ROOT/"FROZEN_SHA256.txt").read_text().splitlines():
        digest,f=line.split()
        assert stable_hash(ROOT/f)==digest
    registry=json.loads((ROOT/"models.json").read_text()); cases={r["case_id"]:r for r in read(ROOT/"cases.jsonl")}
    allids=set(cases); overall=defaultdict(Counter);cell=defaultdict(Counter);strat=defaultdict(Counter)
    cleangroups=defaultdict(Counter);bycfg=defaultdict(Counter);bysource=defaultdict(Counter)
    eligible=defaultdict(Counter);ref_status=defaultdict(Counter); changes=defaultdict(lambda:defaultdict(list));requests=[]
    paired_outputs=[];inspect_rows=[];pool_deff=defaultdict(Counter)
    for model,meta in registry.items():
        eligible[(model,)]=Counter()
        for fmt,prompt in itertools.product(("csv","json"),("direct","verify")):
            rows=read(ROOT/"raw"/f"{model}_{fmt}_{prompt}_raw.jsonl")
            assert len(rows)==96 and {r["case_id"] for r in rows}==allids
            assert len({json.dumps(r["config"],sort_keys=True) for r in rows})==1
            cfg=rows[0]["config"]
            assert (cfg["split"],cfg["format"],cfg["prompt"],cfg["model"])==("test",fmt,prompt,meta[0])
            assert cfg["dataset_sha256"]==stable_hash(ROOT/"cases.jsonl") and cfg["runner_sha256"]==stable_hash(ROOT/"experiment.py")
            pairs=defaultdict(dict); cache={};clean_seen=set()
            for r in rows:
                c=cases[r["case_id"]];rh=hashlib.sha256(json.dumps(messages(c,fmt,prompt)).encode()).hexdigest()
                assert r["request_hash"]==rh and r["returned_model"]==meta[0]
                assert r["displayed_answer"]==c["gold_answer"] and r["clean_answer"]==c["clean_answer"]
                label=classify(r["response"],c,c["clean_answer"]);assert label==r["label"]
                assert cache.setdefault(rh,(r["response"],r["usage"]))==(r["response"],r["usage"])
                pairs[r["pair_id"]][r["condition"]]=r
                if r["condition"]=="dirty":
                    overall[(model,)][label]+=1;bycfg[model,fmt,prompt][label]+=1
                    cell[model,fmt,prompt,c["operation"],c["corruption"],c["severity"]][label]+=1
                    strat[model,c["operation"],c["corruption"],c["severity"]][label]+=1
                    pool_deff[c["operation"],c["corruption"],c["severity"]][label]+=1
                    bysource[model,c["source_table"],c["operation"]][label]+=1
                    gs="unanswerable" if c["gold_answer"] is None else "changed" if c["gold_answer"]!=c["clean_answer"] else "preserved"
                    ref_status[model,gs][label]+=1
                elif rh not in clean_seen:
                    cleangroups[model,fmt,prompt,c["operation"]][label]+=1;clean_seen.add(rh)
            assert len(cache)==56 and len(clean_seen)==8 and len(pairs)==48
            requests.append(dict(model=model,format=fmt,prompt=prompt,distinct_clean=8,distinct_dirty=48,paired_cases=48,
                                 total_responses=len(cache),at_token_cap=sum(v[1]["completion_tokens"]==48 for v in cache.values()),
                                 prompt_tokens=sum(v[1]["prompt_tokens"] for v in cache.values()),
                                 completion_tokens=sum(v[1]["completion_tokens"] for v in cache.values())))
            for pair in pairs.values():
                c,d=pair["clean"],pair["dirty"]
                if c["label"]=="supported_correct":
                    eligible[(model,)][d["label"]]+=1
                for lab in ("faithful_error","unsupported_answer","format_error","appropriate_abstention"):
                    delta=int(d["label"]==lab)-int(c["label"]==lab)
                    changes[model,lab][c["source_table"]].append(delta)
                paired_outputs.append(dict(model=model,format=fmt,prompt=prompt,database=d["source_table"],rule=d["operation"],
                                      defect=d["corruption"],severity=d["severity"],pair_id=d["pair_id"],clean_label=c["label"],
                                      dirty_label=d["label"],clean_answer=c["clean_answer"],displayed_answer=d["displayed_answer"] if d["displayed_answer"] is not None else "UNANSWERABLE",
                                      raw_clean=c["response"],raw_dirty=d["response"]))
                if d['operation']=='lookup' and d['corruption']=='conflict' and d['severity']=='low':
                    inspect_rows.append(dict(model=model,format=fmt,prompt=prompt,database=d["source_table"],clean_result=c['label'],dirty_result=d['label']))
    save("request_verification.csv",requests)
    table_counts("model_totals.csv",["model"],overall)
    table_counts("format_prompt.csv",["model","format","prompt"],bycfg)
    table_counts("by_model_defect_severity.csv",["model","operation","defect","severity"],strat)
    table_counts("full_factorial_cells.csv",["model","format","prompt","operation","defect","severity"],cell)
    table_counts("by_defect_severity.csv",["operation","defect","severity"],pool_deff)
    table_counts("clean_unique.csv",["model","format","prompt","operation"],cleangroups)
    table_counts("by_database.csv",["model","database","operation"],bysource)
    table_counts("gold_opportunities.csv",["model","displayed_gold_status"],ref_status)
    table_counts("clean_correct_subset.csv",["model"],eligible)
    save("joined_pairs.csv",paired_outputs)
    save("lookup_conflicts_low.csv",inspect_rows)
    ci=[]
    for (m,label),groups in sorted(changes.items()):
        means=[100*statistics.mean(vals) for _,vals in sorted(groups.items())]
        assert len(means)==4
        bootstrap=sorted(statistics.mean(sample) for sample in itertools.product(means,repeat=4))
        def quantile(p):
            i=(len(bootstrap)-1)*p;lo=int(i);hi=min(lo+1,len(bootstrap)-1)
            return bootstrap[lo]+(i-lo)*(bootstrap[hi]-bootstrap[lo])
        ci.append(dict(model=m,outcome=label,databases=4,pairs_across_settings=sum(map(len,groups.values())),
                       paired_delta_pp=statistics.mean(means),exploratory_lo95_pp=quantile(.025),exploratory_hi95_pp=quantile(.975)))
    save("paired_deltas_by_model.csv",ci)
    print("Verified",sum(i['total_responses'] for i in requests),"model responses.")
    for key,c in overall.items():print(key,stats(c))
if __name__=="__main__":main()

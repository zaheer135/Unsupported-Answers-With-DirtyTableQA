"""Regenerate all primary and supplementary results from visible response traces.

Example from the extracted release root:
  python analysis/export_results.py --benchmark relational --hosted-run hosted_run --constrained-run constrained_run --output rerun
"""
import argparse
import csv
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path


root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root / "hosted"))
from score_study import load, save
from format_sensitivity import terminal_answer

def digest(data):
    return hashlib.sha256(data).hexdigest()

def public_trace(source, hosted_path):
    models = json.loads((source / "models.json").read_text())
    schema = {}
    def add(model, records):
        for r in records:
            key = (model, r["request_hash"])
            raw = r["response"]
            clean = raw.strip()
            if re.fullmatch(r"[+-]?[0-9]+", clean):
                cls, ans = "number", str(int(clean))
            elif clean == "UNANSWERABLE":
                cls, ans = "abstain", clean
            else:
                cls, ans = "format_error", ""
            row = dict(model=model, request_hash=r["request_hash"], parse_class=cls, answer=ans, raw_sha256=digest(raw.encode("utf-8")), terminal_answer=(terminal_answer(raw) or "") if cls=="format_error" else ans)
            assert schema.setdefault(key, row) == row
    for model in models:
        for path in sorted((source / "raw").glob(f"{model}_*_raw.jsonl")):
            add(model, load(path))
    add("hosted_qwen3_14b", load(hosted_path))
    assert len(schema) == 1120
    return [schema[key] for key in sorted(schema)]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("benchmark","hosted-run","constrained-run","output"):
        parser.add_argument("--"+key,type=Path,required=True)
    args=parser.parse_args()
    source=args.benchmark
    hosted_path=args.hosted_run/"responses.jsonl"
    results=args.output
    subprocess.run([sys.executable, str(root / "hosted/score_study.py"), "--benchmark", str(source), "--hosted", str(hosted_path), "--output", str(results)],check=True)
    subprocess.run([sys.executable,str(root/"constrained/score.py"),"--benchmark",str(source),"--traces",str(args.constrained_run),"--output",str(results)],check=True)
    save(results / "outputs_public.csv", public_trace(source,hosted_path))
    gold = [dict(pair_id=c["pair_id"], clean=c["clean_answer"], displayed=c["gold_answer"] if c["gold_answer"] is not None else "UNANSWERABLE") for c in load(source / "cases.jsonl") if c["condition"] == "dirty"]
    save(results / "reference_answers.csv", sorted(gold, key=lambda r: r["pair_id"]))
    with (results/"outputs_public.csv").open() as f:
        trace={(r["model"],r["request_hash"]):r for r in csv.DictReader(f)}
    with (results/"paired_labels.csv").open() as f:
        paired=list(csv.DictReader(f))
    refs={r["pair_id"]:r for r in gold}
    from collections import Counter,defaultdict
    sensitivity=defaultdict(Counter)
    for pair in paired:
        model=pair["model"]; out=trace[model,pair["dirty_request_hash"]]
        label=pair["dirty_label"]; alt=out["terminal_answer"]
        if label=="format_error" and alt:
            ref=refs[pair["pair_id"]]
            if alt=="UNANSWERABLE":
                label="appropriate_abstention" if ref["displayed"]=="UNANSWERABLE" else "unnecessary_abstention"
            elif str(ref["displayed"])!=alt:
                label="unsupported_answer"
            else:
                label="supported_correct" if str(ref["clean"])==alt else "faithful_error"
            sensitivity[model]["newly_parsed"]+=1
        sensitivity[model][label]+=1
    labels=["supported_correct","faithful_error","unsupported_answer","appropriate_abstention","unnecessary_abstention","format_error"]
    save(results/"terminal_line_sensitivity.csv",[dict(model=m,dirty_returns=192,newly_parsed=sensitivity[m]["newly_parsed"],**{k:sensitivity[m][k] for k in labels}) for m in sorted(sensitivity)])
    host = load(hosted_path)
    ledger=[]
    for row in sorted(host, key=lambda item:item["request_hash"]):
        public={key:row[key] for key in ("request_hash","format","prompt","returned_model","finish_reason","requested_utc","completed_utc")}
        usage=row.get("usage") or {}
        public.update(prompt_tokens=usage.get("prompt_tokens",""),completion_tokens=usage.get("completion_tokens",""))
        ledger.append(public)
    save(results/"hosted_ledger.csv",ledger)
    transport = load(args.hosted_run/"transport.jsonl") if (args.hosted_run/"transport.jsonl").exists() else []
    public_meta = {k:host[0][k] for k in ("requested_model","returned_model")}
    from collections import Counter
    public_meta.update(earliest_request_utc=min(r["requested_utc"] for r in host),latest_response_utc=max(r["completed_utc"] for r in host), successful_distinct_responses=len(host), failed_transport_attempts=len(transport),http_status_counts=dict(Counter(str(r['status']) for r in transport)),finish_reasons=dict(Counter(str(r["finish_reason"]) for r in host)),empty_visible_answers=sum(not r["response"].strip() for r in host))
    (results/"hosted_run_metadata.json").write_text(json.dumps(public_meta, indent=2)+"\n")
    print("Exported all measurements and parsed response traces.")

if __name__=="__main__":
    main()

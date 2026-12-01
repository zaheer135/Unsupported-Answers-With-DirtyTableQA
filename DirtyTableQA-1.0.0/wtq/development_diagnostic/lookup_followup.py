"""Exploratory paired lookup on four prespecified development tables using Qwen."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
import sys

from experiment import classify
from run_local import HERE


def derive():
    rows = [json.loads(x) for x in (HERE/"cases.jsonl").read_text().splitlines()]
    quick = set(json.loads((HERE/"quick12_ids.json").read_text()))
    output = []
    for c in rows:
        if c["case_id"] not in quick or c["operation"] != "lookup":
            continue
        key = c["targets"][0]
        # Select the first other key in the frozen display order for the irrelevant-row control.
        other = next(k for k, _ in c["rows"] if k != key)
        question = c["question"] + " Count equal reports once. Return UNANSWERABLE if the requested entity is missing or has different reported values."
        for scope, affected in (("targeted", key), ("off_target", other)):
            for defect in ("missing", "duplicate", "conflict"):
                edited = []
                for k, val in c["rows"]:
                    if k != affected or defect != "missing":
                        edited.append([k,val])
                    if k == affected and defect in ("duplicate","conflict"):
                        edited.append([k, val if defect == "duplicate" else str(int(val)+1)])
                pair_id = f'lookup_ext_{c["case_id"]}_{scope}_{defect}'
                for condition, display in (("clean",c["rows"]),("dirty",edited)):
                    values = {int(val) for k,val in display if k == key}
                    gold = values.pop() if len(values)==1 else None
                    expected = None if (condition == "dirty" and scope == "targeted" and defect != "duplicate") else c["gold_answer"]
                    assert gold == expected
                    output.append(dict(c, case_id=f"{pair_id}_{condition}", pair_id=pair_id, rows=display, question=question,
                                       scope=scope, severity="low", corruption=defect,condition=condition, gold_answer=gold,
                                       gold_status="answerable" if gold is not None else "unanswerable"))
    assert len(output)==48
    path=HERE/"lookup_followup_cases.jsonl"
    path.write_text("".join(json.dumps(c,ensure_ascii=False)+"\n" for c in output),encoding="utf-8")


def summarize():
    cases={c["case_id"]:c for c in (json.loads(l) for l in (HERE/"lookup_followup_cases.jsonl").read_text().splitlines())}
    records=[json.loads(l) for l in (HERE/"results/qwen_lookup_raw.jsonl").read_text().splitlines()]
    assert len(records)==len(cases)==len({r["case_id"] for r in records})==48
    groups=defaultdict(list); pairs=defaultdict(dict); unique=set()
    for r in records:
        c=cases[r["case_id"]]
        assert r["label"]==classify(r["response"],c,c["clean_answer"])
        unique.add(r["request_hash"])
        pairs[r["pair_id"]][r["condition"]]=r["label"]
        groups[r["condition"],r["scope"],r["corruption"]].append(r["label"])
    assert len(unique)==28
    fields=["condition","scope","defect","n","supported_correct","appropriate_abstention","unsupported_answer","unnecessary_abstention","faithful_error","format_error"]
    with (HERE/"results/qwen_lookup_by_condition.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for (condition,scope,defect),labels in sorted(groups.items()):
            counts=Counter(labels)
            row=dict(condition=condition,scope=scope,defect=defect,n=len(labels),**{k:counts[k] for k in fields[4:]})
            w.writerow(row)
            if condition=="dirty":print(row)
    clean={r["request_hash"]:r["label"] for r in records if r["condition"]=="clean"}
    print("Distinct clean controls",dict(Counter(clean.values())))
    subset=[g["dirty"] for g in pairs.values() if g["clean"]=="supported_correct"]
    print("Dirty paired outcomes conditional on clean correct",dict(Counter(subset)))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("action",choices=["build","score"]);args=parser.parse_args()
    if args.action=="build":derive()
    else:summarize()

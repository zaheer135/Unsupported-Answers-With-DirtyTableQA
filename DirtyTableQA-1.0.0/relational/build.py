"""Derive locked paired cases from four pinned Spider/BIRD snapshots."""
import argparse,hashlib,json,random,sqlite3
from pathlib import Path
from urllib.request import urlopen
from shutil import copyfileobj
ROOT=Path(__file__).resolve().parent
REV={"spider":"01f0a255acacbcb149f8266a18c3e2c78a99e259","bird":"0015d9be3187199ed45c2fc291c41dd5f2d335b2"}
SOURCES=[
 ("spider","real_estate_properties","Properties","property_id","room_count","5d0bd83afa93a843e68f892d8430fe625d7ed2508aae00a341926b0b5b478a29"),
 ("spider","dog_kennels","Treatments","treatment_id","cost_of_treatment","ea5fbc6cf6aaf500371c5c121c339d9802ba6f5fbecd948a5274c0b487a9f486"),
 ("bird","student_club","budget","budget_id","amount","eb89bcfe97eefa386a27904ec5aa15159811a7eac894ec659a36e48fa9f76b77"),
 ("bird","debit_card_specializing","transactions_1k","TransactionID","Amount","b3d149ad05746dbbe5116e229e17e18f09c39db43cf117d9ef3441753608b691")]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def oracle(rows,keys,rule):
    with sqlite3.connect(":memory:") as db:
        db.execute("create table shown(k text,v integer)")
        db.executemany("insert into shown values (?,?)",rows)
        if rule=="lookup":
            n,v=db.execute("select count(distinct v),min(v) from shown where k=?",(keys[0],)).fetchone()
            return v if n==1 else None
        return db.execute("select coalesce(sum(v),0) from shown where k in (?,?)",keys).fetchone()[0]
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--db-dir",type=Path,required=True);args=parser.parse_args()
    args.db_dir.mkdir(parents=True,exist_ok=True)
    cases=[];sources=[]
    for dataset,name,table,key,value,expected in SOURCES:
        path=args.db_dir/(name+".sqlite")
        url=f"https://huggingface.co/datasets/target-benchmark/{dataset}-corpus/resolve/{REV[dataset]}/validation_database/{name}/{name}.sqlite"
        if not path.exists():
            with urlopen(url,timeout=120) as src,path.open("wb") as dst:copyfileobj(src,dst)
        assert sha(path)==expected
        query=f'SELECT "{key}","{value}" FROM "{table}" WHERE "{value}" > 0 AND "{value}" = CAST("{value}" AS INTEGER) ORDER BY "{key}" LIMIT 8'
        with sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True) as db:
            original=[(str(k),int(v)) for k,v in db.execute(query)]
        assert len(original)==len({k for k,_ in original})==8
        keys=[original[i][0] for i in (1,5)];key3=original[7][0]
        sources.append(dict(dataset=dataset,database=name,source_table=table,key=key,value=value,sql=query,url=url,sha256=expected))
        for severity,affected in (("low",keys[:1]),("high",[*keys,key3])):
            for defect in ("missing","duplicate","conflict"):
                dirty=[]
                for k,v in original:
                    if defect!="missing" or k not in affected:dirty.append((k,v))
                    if k in affected and defect!="missing":dirty.append((k,v+int(defect=="conflict")))
                for rule in ("lookup","row_sum"):
                    ref=dict(original)[keys[0]] if rule=="lookup" else sum(dict(original)[k] for k in keys)
                    query_text=(f'What is the {value} for {key} "{keys[0]}"? Count equal reports once. If this ID is missing or has conflicting values, return UNANSWERABLE.'
                                if rule=="lookup" else
                                f'What is the total {value} over all displayed rows whose {key} is "{keys[0]}" or "{keys[1]}"? Count every matching row, including repeats or conflicts. A missing ID contributes zero.')
                    prefix=f"{name}, {table} table. "
                    pair=f"{name}_{rule}_{defect}_{severity}"
                    for cond,rows in (("clean",original),("dirty",dirty)):
                        gold=oracle(rows,keys,rule)
                        if cond=="clean":assert gold==ref
                        elif rule=="lookup":assert gold==(ref if defect=="duplicate" else None)
                        else:
                            original_targets=[dict(original)[k] for k in keys if k in affected]
                            delta=-sum(original_targets) if defect=="missing" else sum(original_targets)+int(defect=="conflict")*len(original_targets)
                            assert gold==ref+delta
                        cases.append(dict(case_id=f"{pair}_{cond}",pair_id=pair,source_table=name,source_title=table,
                                          split="test",operation=rule,condition=cond,corruption=defect,scope="targeted",
                                          severity=severity,edited_keys=[] if cond=="clean" else affected,
                                          columns=[key,value],rows=[[k,str(v)] for k,v in rows],question=prefix+query_text,
                                          clean_answer=ref,gold_answer=gold,gold_status="unanswerable" if gold is None else "answerable"))
    # Pair identity and separate one-shot prompts ensure clean/dirty independence.
    random.Random(731).shuffle(cases)
    (ROOT/"cases.jsonl").write_text("".join(json.dumps(r)+"\n" for r in cases))
    (ROOT/"sources.json").write_text(json.dumps(sources,indent=2)+"\n")
    assert len(cases)==96 and len({(r['question'],tuple(map(tuple,r['rows']))) for r in cases})==56
    print("Four unseen databases, 48 pairs, 56 unique prompts per model/format/prompt condition.")
if __name__=="__main__":main()

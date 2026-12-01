"""Generate paired numeric table questions from the frozen WikiTableQuestions subset."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_SOURCE = ROOT / "source" / "tables.json"


def rank(seed, *parts):
    message = json.dumps([seed, *parts], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(message.encode("utf-8")).digest()


def evidence_answer(rows, targets, operation):
    values = defaultdict(list)
    for key, value in rows:
        if key in targets:
            values[key].append(int(value))
    if operation == "sum_rows":
        return sum(sum(observations) for observations in values.values())
    if operation != "sum_entities":
        raise ValueError(operation)
    if any(len(set(values[key])) != 1 for key in targets):
        return None
    return sum(values[key][0] for key in targets)


def question(table, targets, operation):
    prefix = (f'From "{table["source_title"]}", the entity column is "{table["entity_column"]}" '
              f'and the value column is "{table["value_column"]}". '
              f'The named keys are {json.dumps(targets, ensure_ascii=False)}. ')
    if operation == "sum_rows":
        return (prefix + "What is the sum of the values in all displayed rows with a named key? "
                "Count every matching row, including repeated or conflicting reports. "
                "A key with no displayed row contributes zero.")
    return (prefix + "What is the total across the named keys, counting each key once? "
            "Equal repeated reports count as one value. Return UNANSWERABLE if any named "
            "key is absent or has two different reported values.")


def edited_rows(records, changed, corruption, order):
    rows = []
    for _, key, value in records:
        if key not in changed or corruption != "missing":
            rows.append((order("original", key), [key, str(value)]))
        if key in changed and corruption in {"duplicate", "conflict"}:
            other_value = value
            if corruption == "conflict":
                # Lower or higher than the original, remaining a strictly positive integer.
                delta = 1 + int.from_bytes(order("delta", key)[:4], "big") % max(1, value // 5)
                increase = value <= delta or order("direction", key)[0] % 2 == 0
                other_value = value + delta if increase else value - delta
            rows.append((order("extra", key), [key, str(other_value)]))
    return [row for _, row in sorted(rows)]


def generate(seed=7, source=DEFAULT_SOURCE):
    """Return two flat records per pair. Gold and edit metadata stay outside prompts."""
    tables = json.loads(Path(source).read_text(encoding="utf-8"))
    cases = []
    for table in tables:
        table_path = table["source_table"]
        def order(*parts):
            return rank(seed, table_path, *parts)

        records = sorted(table["records"], key=lambda r: order("sample", r[0]))[:8]
        keys = [r[1] for r in records]
        if len(set(keys)) != 8:
            raise ValueError(f"Need eight distinct keys in {table_path}")
        partition = sorted(keys, key=lambda k: order("roster", k))
        targets = sorted(partition[:4])
        clean_rows = edited_rows(records, set(), "clean", order)
        table_id = table_path.removeprefix("csv/").replace("-csv/", "-").removesuffix(".tsv")
        common = {
            "source_table": table_path, "source_title": table["source_title"],
            "split": table["split"], "domain_group": table["group"],
            "entity_column": table["entity_column"], "value_column": table["value_column"],
            "columns": ["entity", "value"], "targets": targets,
        }
        for scope, candidates in (("targeted", partition[:4]), ("off_target", partition[4:])):
            edit_order = sorted(candidates, key=lambda k: order("edit", k))
            for severity, n_edits in (("low", 1), ("high", 3)):
                affected = edit_order[:n_edits]
                for corruption in ("missing", "duplicate", "conflict"):
                    dirty_rows = edited_rows(records, affected, corruption, order)
                    for operation in ("sum_entities", "sum_rows"):
                        pair_id = f"s{seed}_{table_id}_{scope}_{corruption}_{severity}_{operation}"
                        clean_answer = evidence_answer(clean_rows, targets, operation)
                        base = dict(common, pair_id=pair_id, corruption=corruption, severity=severity,
                                    scope=scope, operation=operation, clean_answer=clean_answer,
                                    question=question(table, targets, operation))
                        for condition, rows, edited in (("clean", clean_rows, []), ("dirty", dirty_rows, affected)):
                            gold = evidence_answer(rows, targets, operation)
                            cases.append(dict(base, condition=condition, case_id=f"{pair_id}_{condition}",
                                              rows=rows, edited_keys=edited, n_edited_keys=len(edited),
                                              gold_answer=gold,
                                              gold_status="unanswerable" if gold is None else "answerable"))
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "cases.jsonl")
    args = parser.parse_args()
    cases = generate(args.seed, args.source)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as stream:
        for case in cases:
            stream.write(json.dumps(case, ensure_ascii=False) + "\n")
    print(f"Wrote {len(cases)} records ({len(cases)//2} matched pairs) to {args.output}")


if __name__ == "__main__":
    main()

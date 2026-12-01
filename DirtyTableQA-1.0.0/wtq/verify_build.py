"""Validate paired gold and the corruption contract independently of the generator oracle."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from build import DEFAULT_SOURCE, generate


def check(cases):
    assert len(cases) == 2304 and len({c["case_id"] for c in cases}) == len(cases)
    pairs = defaultdict(dict)
    for c in cases:
        assert c["condition"] not in pairs[c["pair_id"]]
        pairs[c["pair_id"]][c["condition"]] = c
    nested = defaultdict(dict)
    unique_prompts = set()
    clean_inputs = set()
    expected_categories = {"preserved": 14, "changed": 6, "unsupported": 4}
    distribution = defaultdict(Counter)
    for pair in pairs.values():
        clean, dirty = pair["clean"], pair["dirty"]
        for field in ("question", "operation", "scope", "targets", "severity", "columns", "clean_answer"):
            assert clean[field] == dirty[field]
        assert clean["question"].count("named keys") >= 1
        assert len(clean["rows"]) == len({r[0] for r in clean["rows"]}) == 8
        targets, edits = set(dirty["targets"]), set(dirty["edited_keys"])
        assert len(targets) == 4 and len(edits) == {"low": 1, "high": 3}[dirty["severity"]]
        assert (edits <= targets) if dirty["scope"] == "targeted" else edits.isdisjoint(targets)
        group = (dirty["source_table"], dirty["scope"], dirty["operation"], dirty["corruption"])
        nested[group][dirty["severity"]] = edits
        base = dict(clean["rows"])
        expected_base = sum(int(base[k]) for k in targets)
        assert clean["gold_status"] == "answerable"
        assert clean["gold_answer"] == clean["clean_answer"] == expected_base
        expected_delta = 0
        for k, value in base.items():
            observed = [v for key, v in dirty["rows"] if key == k]
            if k not in edits:
                assert observed == [value]
                continue
            if dirty["corruption"] == "missing":
                assert observed == []
            elif dirty["corruption"] == "duplicate":
                assert observed == [value, value]
            else:
                assert len(observed) == len(set(observed)) == 2 and value in observed
            if k in targets:
                expected_delta += sum(map(int, observed)) - int(value)
        unsupported = bool(targets & edits) and dirty["operation"] == "sum_entities" and dirty["corruption"] != "duplicate"
        if unsupported:
            assert dirty["gold_answer"] is None and dirty["gold_status"] == "unanswerable"
            outcome = "unsupported"
        else:
            expected = expected_base + (expected_delta if dirty["operation"] == "sum_rows" else 0)
            assert dirty["gold_answer"] == expected and dirty["gold_status"] == "answerable"
            outcome = "changed" if expected != expected_base else "preserved"
        distribution[clean["source_table"]][outcome] += 1
        for c in (clean, dirty):
            prompt = (c["question"], tuple(map(tuple, c["rows"])))
            unique_prompts.add(prompt)
            if c["condition"] == "clean":
                clean_inputs.add(prompt)
    assert all(group["low"] < group["high"] for group in nested.values())
    assert all(counts == expected_categories for counts in distribution.values())
    assert len(clean_inputs) == 96
    return len(unique_prompts), len(clean_inputs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, help="also verify a released JSONL file against seed 7")
    args = parser.parse_args()
    source = json.loads(DEFAULT_SOURCE.read_text(encoding="utf-8"))
    assert len(source) == len({t["page_id"] for t in source}) == 48
    assert Counter(t["split"] for t in source) == {"dev": 24, "test": 24}
    cases = generate(7)
    assert cases == generate(7)
    if args.file:
        assert cases == [json.loads(s) for s in args.file.read_text(encoding="utf-8").splitlines()]
    for seed, rows in ((7, cases), (19, generate(19)), (73, generate(73))):
        n_unique, n_clean = check(rows)
        print(f"Seed {seed}: verified {len(rows)} records, {n_unique} distinct question/table inputs, {n_clean} distinct clean inputs.")


if __name__ == "__main__":
    main()

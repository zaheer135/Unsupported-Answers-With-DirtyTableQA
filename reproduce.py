"""Verify DirtyTableQA v1.0.0 and reproduce the expanded paper from archived responses."""
import argparse
import csv
from collections import Counter, defaultdict
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
BENCHMARK = ROOT / "DirtyTableQA-1.0.0"
OUTCOMES = ("supported_correct", "faithful_error", "unsupported_answer",
            "appropriate_abstention", "unnecessary_abstention", "format_error")


def records(filename):
    with (BENCHMARK / "results" / filename).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_counts(path, field, groups):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow([field, "responses", *OUTCOMES])
        for value, counts in sorted(groups.items()):
            writer.writerow([value, sum(counts.values()), *(counts[k] for k in OUTCOMES)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "reproduced_results")
    parser.add_argument("--figures", action="store_true",
                        help="Also render manuscript figures 1–4 (matplotlib and numpy required).")
    args = parser.parse_args()
    subprocess.run([sys.executable, str(BENCHMARK / "verify_release.py")], check=True)
    pairs = records("paired_labels.csv")
    refs = {r["pair_id"]: r["clean"] for r in records("reference_answers.csv")}
    outputs = {(r["model"], r["request_hash"]): r for r in records("outputs_public.csv")}
    groups = {field: defaultdict(Counter) for field in ("clean_label", "reference", "database")}
    totals = Counter()
    snapshot_matches = Counter()
    for row in pairs:
        label = row["dirty_label"]
        totals[label] += 1
        for field, by_value in groups.items():
            by_value[row[field]][label] += 1
        if label == "unsupported_answer":
            reply = outputs[row["model"], row["dirty_request_hash"]]
            if int(reply["answer"]) == int(refs[row["pair_id"]]):
                snapshot_matches[row["reference"]] += 1

    n = len(pairs)
    print(f"Dirty responses: {n}")
    for field in OUTCOMES:
        print(f"  {field}: {totals[field]} ({100 * totals[field] / n:.1f}%)")
    print("Unsupported dirty numbers grouped by the clean outcome:")
    for status in ("supported_correct", "unsupported_answer", "format_error"):
        print(f"  {status}: {groups['clean_label'][status]['unsupported_answer']}")
    print(f"Unsupported numbers equal to the clean reference: {sum(snapshot_matches.values())}")
    args.output.mkdir(parents=True, exist_ok=True)
    for field, filename in (("clean_label", "table_XV_clean_to_dirty.csv"),
                            ("database", "table_XVI_by_database.csv"),
                            ("reference", "figure_4_counts.csv")):
        write_counts(args.output / filename, field, groups[field])
    with (args.output / "unsupported_matching_clean.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["reference_state", "unsupported_matching_clean"])
        for state in sorted(groups["reference"]):
            writer.writerow([state, snapshot_matches[state]])
    if args.figures:
        from manuscript_figures import architecture, plots
        from reference_figure import draw
        architecture(args.output)
        plots(BENCHMARK / "results", args.output)
        draw(groups, args.output / "reference-outcomes.png")
    print(f"Output directory: {args.output.resolve()}")


if __name__ == "__main__":
    main()

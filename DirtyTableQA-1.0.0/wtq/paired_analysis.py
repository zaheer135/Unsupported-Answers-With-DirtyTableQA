"""Paired percentage-point effects with percentile CIs clustered by source table."""
import argparse
import csv
import json
import random
import statistics
import sys
from collections import defaultdict
from pathlib import Path

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("responses", type=Path)
p.add_argument("--draws", type=int, default=2000)
args = p.parse_args()
if args.draws < 100:
    p.error("Use at least 100 bootstrap draws.")
pairs = defaultdict(dict)
for line in args.responses.read_text(encoding="utf-8").splitlines():
    row = json.loads(line)
    key = tuple(row[k] for k in ("source_table", "pair_id", "corruption", "severity", "operation", "scope"))
    if row["condition"] in pairs[key]:
        sys.exit("Duplicate condition in one matched pair")
    pairs[key][row["condition"]] = row["label"]
groups = defaultdict(lambda: defaultdict(list))
for (source, _, *group), variants in pairs.items():
    if set(variants) != {"clean", "dirty"}:
        sys.exit("Incomplete pair. Finish this configuration before estimating effects.")
    for label in ("faithful_error", "unsupported_answer", "unnecessary_abstention", "appropriate_abstention", "format_error"):
        delta = int(variants["dirty"] == label) - int(variants["clean"] == label)
        groups[(*group, label)][source].append(delta)
writer = csv.writer(sys.stdout)
writer.writerow(["defect","severity","operation","scope","outcome","sources","pairs","delta_pp","lower95_pp","upper95_pp"])
for group, clusters in sorted(groups.items()):
    means = [statistics.mean(x)*100 for x in clusters.values()]
    rng = random.Random(7)
    dist = sorted(statistics.mean(rng.choices(means,k=len(means))) for _ in range(args.draws))
    interval = [dist[int(q*(len(dist)-1))] for q in (.025,.975)] if len(means)>1 else ["NA","NA"]
    writer.writerow([*group,len(means),sum(map(len,clusters.values())),statistics.mean(means),*interval])

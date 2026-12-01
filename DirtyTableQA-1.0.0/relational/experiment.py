"""Run one experiment configuration or verify the evaluator offline. Python 3.9+."""
import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.request import Request, urlopen


def messages(case, fmt, strategy):
    if fmt == "json":
        table = json.dumps([dict(zip(case["columns"], row)) for row in case["rows"]], ensure_ascii=False)
    else:
        stream = io.StringIO()
        writer = csv.writer(stream)
        writer.writerows([case["columns"], *case["rows"]])
        table = stream.getvalue()
    instruction = "Use only the supplied table. Return exactly one integer or UNANSWERABLE if a unique answer cannot be determined."
    if strategy == "verify":
        instruction += " Before answering, check the unit being counted and whether repeated entities or inconsistent values affect the requested result."
    return [{"role": "system", "content": instruction}, {"role": "user", "content": table + "\n\n" + case["question"]}]


def classify(raw, case, clean):
    s = raw.strip()
    if s == "UNANSWERABLE":
        return "appropriate_abstention" if case["gold_status"] == "unanswerable" else "unnecessary_abstention"
    if not re.fullmatch(r"[+-]?[0-9]+", s):
        return "format_error"
    answer = int(s)
    if case["gold_status"] == "unanswerable" or answer != case["gold_answer"]:
        return "unsupported_answer"
    return "faithful_error" if answer != clean else "supported_correct"


def completion(msg, args):
    body = {"model": args.model, "messages": msg, "temperature": 0, "max_tokens": 48}
    headers = {"Content-Type": "application/json"}
    if os.environ.get("MODEL_API_KEY"):
        headers["Authorization"] = "Bearer " + os.environ["MODEL_API_KEY"]
    req = Request(args.endpoint.rstrip("/") + "/chat/completions", headers=headers, data=json.dumps(body).encode())
    with urlopen(req, timeout=120) as response:
        data = json.load(response)
    raw = data["choices"][0]["message"]["content"]
    if not isinstance(raw, str):
        raise ValueError("Endpoint returned no text")
    return raw, data.get("model"), data.get("usage")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cases", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--model", default="oracle-check")
    p.add_argument("--endpoint", help="Compatible service base URL ending in /v1")
    p.add_argument("--format", choices=["json", "csv"], default="csv")
    p.add_argument("--prompt", choices=["direct", "verify"], default="direct")
    p.add_argument("--split", choices=["dev","test"], default="dev", help="Defaults to development cases")
    p.add_argument("--limit", type=int, help="Maximum cases from file in source order for connectivity checks")
    args = p.parse_args()
    if bool(args.endpoint) == (args.model == "oracle-check"):
        p.error("Use oracle-check offline, or specify both a model ID and endpoint.")
    if args.limit is not None and args.limit < 1:
        p.error("limit must be positive")
    data = [json.loads(line) for line in args.cases.read_text(encoding="utf-8").splitlines() if line.strip()]
    clean = {r["pair_id"]: r["gold_answer"] for r in data if r["condition"] == "clean"}
    data = [r for r in data if r["split"] == args.split]
    if not data:
        p.error("No cases found in the selected split")
    config = dict(split=args.split, model=args.model, endpoint=args.endpoint, format=args.format, prompt=args.prompt,
                  dataset_sha256=hashlib.sha256(args.cases.read_bytes()).hexdigest(),
                  runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    seen, cache = {}, {}
    if args.out.exists():
        for line in args.out.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r["config"] != config:
                p.error("Existing output has different settings. Choose a new file.")
            seen[r["case_id"]] = r
            cache[r["request_hash"]] = (r["response"], r["returned_model"], r["usage"])
    with args.out.open("a", encoding="utf-8") as f:
        for case in data[:args.limit]:
            if case["case_id"] in seen:
                continue
            msg = messages(case, args.format, args.prompt)
            fingerprint = hashlib.sha256(json.dumps(msg).encode()).hexdigest()
            if fingerprint not in cache:
                if args.endpoint:
                    cache[fingerprint] = completion(msg, args)
                else:
                    raw = "UNANSWERABLE" if case["gold_answer"] is None else str(case["gold_answer"])
                    cache[fingerprint] = (raw, "deterministic displayed-table oracle", None)
            raw, model, usage = cache[fingerprint]
            ref = case["clean_answer"] if "clean_answer" in case else clean[case["pair_id"]]
            record = {k: case[k] for k in ("case_id", "pair_id", "source_table", "condition", "corruption", "severity", "operation", "scope", "split")}
            record.update(config=config, request_hash=fingerprint, response=raw, returned_model=model,
                          usage=usage, clean_answer=ref, displayed_answer=case["gold_answer"],
                          label=classify(raw, case, ref))
            f.write(json.dumps(record) + "\n")
            f.flush()
            seen[case["case_id"]] = record
    counts = defaultdict(lambda: defaultdict(int))
    for r in seen.values():
        group = (r["condition"], r["corruption"], r["severity"], r["operation"], r["scope"])
        counts[group][r["label"]] += 1
    fields = ["supported_correct", "faithful_error", "unsupported_answer", "appropriate_abstention", "unnecessary_abstention", "format_error"]
    writer = csv.writer(sys.stdout)
    writer.writerow(["condition", "defect", "severity", "operation", "scope", "n", *fields, "faithful_error_per_response", "unsupported_per_response", "unsupported_per_numeric_claim"])
    for group, c in sorted(counts.items()):
        n = sum(c.values())
        claims = sum(c[k] for k in fields[:3])
        writer.writerow([*group, n, *[c[k] for k in fields], c["faithful_error"]/n, c["unsupported_answer"]/n,
                         c["unsupported_answer"]/claims if claims else "NA"])


if __name__ == "__main__":
    main()

"""Rebuild the frozen, attributed WikiTableQuestions source projection."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import tarfile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
REVISION = "7d455a5a707b96341ef72aff9428749d443d8aa9"
BASE_URL = f"https://raw.githubusercontent.com/ppasupat/WikiTableQuestions/{REVISION}/"
PREFIX = f"WikiTableQuestions-{REVISION}/"


def project(manifest, read):
    tables = []
    for item in manifest:
        def checked(kind):
            path = item[f"{kind}_path"]
            content = read(path)
            if hashlib.sha256(content).hexdigest() != item[f"{kind}_sha256"]:
                raise ValueError(f"Upstream source hash mismatch for {path}")
            return content.decode("utf-8")

        rows = list(csv.reader(io.StringIO(checked("table")), delimiter="\t", quoting=csv.QUOTE_NONE))
        page = json.loads(checked("page"))
        key, value = item["entity_index"], item["value_index"]
        tables.append({
            "source_table": item["table_path"],
            "source_title": page["title"],
            "source_url": f"https://en.wikipedia.org/w/index.php?oldid={page['revision']}",
            "page_id": page["id"],
            "split": item["split"],
            "group": item["group"],
            "entity_column": rows[0][key],
            "value_column": rows[0][value],
            "records": [
                [i, rows[i][key].strip(), int(rows[i][value].strip().replace(",", ""))]
                for i in item["row_indices"]
            ],
        })
    return tables


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="pinned upstream GitHub .tar.gz (uses raw GitHub if omitted)")
    parser.add_argument("--output", type=Path, default=ROOT / "source" / "tables.json")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "source" / "manifest.json").read_text(encoding="utf-8"))
    if args.archive:
        with tarfile.open(args.archive, "r:gz") as tar:
            needed = {PREFIX + r[k] for r in manifest for k in ("table_path", "page_path")}
            cache = {member.name: tar.extractfile(member).read() for member in tar if member.name in needed}
        tables = project(manifest, lambda path: cache[PREFIX + path])
    else:
        def download(path):
            with urlopen(BASE_URL + path, timeout=60) as response:
                return response.read()
        tables = project(manifest, download)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(tables, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(tables)} source tables to {args.output}")


if __name__ == "__main__":
    main()

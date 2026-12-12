"""Create a compact, traceable public sample from a local live run."""
import argparse
import csv
import json
from pathlib import Path

from r7_collector.export import export_xlsx

ROOT = Path(__file__).resolve().parent
FIELDS = "title published_utc url feed_url content_scope fetched_at".split()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    args = parser.parse_args()
    folder = ROOT / args.run
    data = json.loads((folder / "accepted.json").read_text(encoding="utf-8"))
    rows = []
    seen = set()
    for raw in data:
        if "/validacao/" in raw["url"]:
            continue
        key = raw.get("url") or raw.get("detail_url") or raw.get("URL")
        if not key or key in seen:
            continue
        seen.add(key)
        rows.append({field: raw.get(field, "") for field in FIELDS})
    if not rows:
        raise ValueError("No eligible rows")
    out = ROOT / "samples" / "portfolio"
    out.mkdir(parents=True, exist_ok=True)
    export_xlsx(rows, out / "sample.xlsx")
    with (out / "sample.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: "'" + v if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@")) else v
                             for k, v in row.items()})
    report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    report.update(portfolio_rows=len(rows), portfolio_columns=FIELDS)
    (out / "audit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(len(rows), out)


if __name__ == "__main__":
    main()

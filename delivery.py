"""Build a client workbook and a separate review queue from this project's live run."""
import json
from pathlib import Path

from r7_collector.export import export_xlsx

ROOT = Path(__file__).resolve().parent
PROJECT = "r7"
REQUIRED = "title published_utc text url".split()


def build(folder):
    out = folder / "delivery"
    out.mkdir(exist_ok=True)
    rows = json.loads((folder / "records.json").read_text(encoding="utf-8"))
    accepted, review, seen = [], [], set()
    for row in rows:
        reasons = []
        if "/validacao/" in row["url"]:
            reasons.append("publisher validation page")
        key = row.get("HotelCode") or row.get("URL") or row.get("record_id")
        if not key or key in seen:
            reasons.append("missing or duplicate ID")
        seen.add(key)
        reasons.extend("missing " + k for k in REQUIRED if not str(row.get(k) or "").strip())
        if reasons:
            review.append(dict(row, review_reason=" | ".join(reasons)))
        else:
            accepted.append(row)
    accepted.sort(key=lambda row: row["published_utc"], reverse=True)
    for name, data in (("client", accepted), ("review", review)):
        if data:
            export_xlsx(data, out / (name + ".xlsx"))
        else:
            (out / (name + ".xlsx")).unlink(missing_ok=True)
        (out / (name + ".json")).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    summary = {"project": PROJECT, "total": len(rows), "accepted": len(accepted), "review": len(review)}
    (out / "quality.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    build(ROOT / "output" / "showcase")

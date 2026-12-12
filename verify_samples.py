import csv
import json
from pathlib import Path

from openpyxl import load_workbook

folder = Path("samples/portfolio")
audit = json.loads((folder / "audit.json").read_text(encoding="utf-8"))
with (folder / "sample.csv").open(encoding="utf-8-sig", newline="") as stream:
    header, *rows = csv.reader(stream)
assert header == audit["portfolio_columns"]
assert len(rows) == audit["portfolio_rows"] > 0
urls = [r[header.index("URL" if "URL" in header else "url")] for r in rows]
assert len(set(urls)) == len(rows) and all(u.startswith("https://") for u in urls)
book = load_workbook(folder / "sample.xlsx", read_only=True)
assert book.active.max_row == len(rows) + 1
for cells, expected in zip(book.active, [header, *rows], strict=True):
    assert all(c.data_type != "f" for c in cells)
    for cell, value in zip(cells, expected, strict=True):
        actual = str(cell.value or "")
        if actual.lstrip().startswith(("=", "+", "-", "@")):
            assert value == "'" + actual
        else:
            assert value == actual
book.close()
print(f"Verified {len(rows)} rows in {audit['project']}")

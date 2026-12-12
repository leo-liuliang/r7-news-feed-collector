# R7 | Brazilian news feed

[![CI](https://github.com/leo-liuliang/r7-news-feed-collector/actions/workflows/verify.yml/badge.svg)](https://github.com/leo-liuliang/r7-news-feed-collector/actions/workflows/verify.yml) · [MIT license](LICENSE) · Python 3.11–3.12

Turn the R7 feed into a dated editorial index with article links and explicit text provenance.

[Excel sample](samples/portfolio/sample.xlsx) · [CSV](samples/portfolio/sample.csv) · [Run audit](samples/portfolio/audit.json)

The public sample contains headline metadata only. Article text stays in local exports.

## Live snapshot · 12 December 2026

**98 published rows**. 100 entries returned, 99 passed required fields. One validation URL was removed from the accepted set for publication. Feed text may be a summary.

## Install and verify

```bash
git clone https://github.com/leo-liuliang/r7-news-feed-collector.git
cd r7-news-feed-collector
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pip check
python -I -m pytest -q tests
python verify_samples.py
```

The verifier checks the bundled CSV and Excel files offline. All code, tests and sample data are included in this repository.

## Live collection

Use a fresh output directory. Run each command separately.

```bash
python main.py --output output/showcase --limit 0
python portfolio.py output/showcase
python -m pytest -q tests
```

Edit feeds in config.json to change channels. Set enrich_missing to false for feed-only processing. Article metadata is a summary, never a guarantee of full article text. Use a new output directory for each snapshot.

Inspect the report and failed records before delivery. A partial run can return a nonzero status while preserving valid records. The portfolio command writes a new sample under samples/portfolio and checks saved Excel values against the selected rows. Keep a copy of the original sample if you need the dated snapshot.

## Delivery notes

The live website can change after collection. Keep local output, checkpoints, credentials and logs out of public repositories. The code license does not transfer rights to third-party data.

## Local files

Use --resume with the same output folder to continue a previous collection. Inspect records.json, accepted.json, failures.json and report.json in that folder. Export all accepted fields locally with the following command.

    python export_excel.py output/showcase/accepted.json output/showcase/client.xlsx

## Full run and client export

For the verified Windows Python 3.12 environment install requirements-verified.txt in a new virtual environment. Start with an empty output/showcase directory. Run these commands separately, inspecting the collection report even when the collector signals partial data.

```bash
python main.py --output output/showcase --limit 0
python delivery.py
```

The delivery subdirectory contains client.xlsx and a separate review workbook when rows fail validation. Review the source failure log as well. These private files are excluded from the public archive.

## Live verification · 2026-12-12

Windows, Python 3.12.2, isolated environment. 100 rows collected, 98 passed delivery checks, 2 queued for review. Two validation URLs excluded from the editorial dataset. One also lacks article text.

These figures describe one run. Public sample files are curated separately. Field checks do not establish factual accuracy or contact deliverability.

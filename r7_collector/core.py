"""HTTP evidence, resumable records and explicit quality gates."""
from __future__ import annotations

import csv
import hashlib
import json
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import requests


def utcnow():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def atomic_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


class SourceError(RuntimeError):
    """A source was unavailable or did not satisfy its parsing contract."""


class Client:
    def __init__(self, folder: Path, delay=0.6, retries=2, timeout=40):
        self.folder = folder
        self.delay, self.retries, self.timeout = delay, retries, timeout
        self.session = requests.Session()
        self.session.headers["User-Agent"] = "UpworkPortfolio/1.0 (public data sample collector)"
        evidence_path = folder / "requests.json"
        self.evidence = json.loads(evidence_path.read_text(encoding="utf-8")) if evidence_path.exists() else []
        self.last_request = 0.0
        self.last_evidence = {}

    def get(self, url):
        if urlsplit(url).scheme not in {"http", "https"}:
            raise ValueError("Expected HTTP(S) source URL")
        for attempt in range(self.retries + 1):
            time.sleep(max(0, self.delay - (time.monotonic() - self.last_request)))
            self.last_request = time.monotonic()
            event = {"url": url, "fetched_at": utcnow(), "attempt": attempt + 1}
            try:
                response = self.session.get(url, timeout=self.timeout)
            except requests.RequestException as exc:
                event["error"] = type(exc).__name__
                self.evidence.append(event)
                self.save_evidence()
                if isinstance(exc, requests.exceptions.SSLError) or attempt == self.retries:
                    raise SourceError(f"{type(exc).__name__}: {url}") from exc
                time.sleep(2 ** attempt)
                continue
            event.update(status=response.status_code, final_url=response.url,
                         sha256=hashlib.sha256(response.content).hexdigest(), bytes=len(response.content))
            self.evidence.append(event)
            self.last_evidence = event
            self.save_evidence()
            if response.status_code in {408, 429, 500, 502, 503, 504} and attempt < self.retries:
                retry_after = response.headers.get("Retry-After", "")
                delay = max(2 ** attempt, float(retry_after) if retry_after.isdigit() else 0)
                if delay > 120:
                    raise SourceError(f"Server requests a later retry: {url}")
                time.sleep(delay)
                continue
            if not response.ok:
                raise SourceError(f"HTTP {response.status_code}: {url}")
            if response.encoding == "ISO-8859-1":
                response.encoding = response.apparent_encoding or "utf-8"
            return response
        raise SourceError(url)

    def save_evidence(self):
        atomic_json(self.folder / "requests.json", self.evidence)

    def close(self):
        self.session.close()


class Delivery:
    def __init__(self, folder: Path, project: str, required: list[str], resume=False):
        self.folder, self.project, self.required = folder, project, required
        self.rows = {}
        self.failures = []
        self.notes = []
        self.complete = False
        self.discovered = 0
        self.started = utcnow()
        path = folder / "records.json"
        checkpoint = folder / "checkpoint.sqlite"
        if (path.exists() or checkpoint.exists()) and not resume:
            raise ValueError(f"Output exists: {folder}; choose a fresh directory or --resume")
        folder.mkdir(parents=True, exist_ok=True)
        self.database = sqlite3.connect(checkpoint)
        self.database.execute("CREATE TABLE IF NOT EXISTS records (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
        self.database.execute("CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        previous = self.database.execute("SELECT value FROM metadata WHERE key='project'").fetchone()
        if previous and previous[0] != project:
            self.database.close()
            raise ValueError("Output checkpoint belongs to a different project")
        self.database.execute("INSERT OR REPLACE INTO metadata VALUES ('project', ?)", (project,))
        self.database.commit()
        if resume and path.exists():
            for row in json.loads(path.read_text(encoding="utf-8")):
                self.rows[row["record_id"]] = row
        if resume:
            for key, payload in self.database.execute("SELECT id, payload FROM records"):
                self.rows[key] = json.loads(payload)

    def add(self, key, row, source_url, evidence=None):
        ev = evidence or {}
        row.update(record_id=str(key), source_url=source_url,
                   fetched_at=ev.get("fetched_at", utcnow()), source_sha256=ev.get("sha256", ""))
        self.rows[str(key)] = row
        self.database.execute("INSERT OR REPLACE INTO records VALUES (?, ?)",
                              (str(key), json.dumps(row, ensure_ascii=False)))
        self.database.commit()

    def fail(self, url, error):
        self.failures.append({"source_url": url, "error": str(error)})
        atomic_json(self.folder / "failures.json", self.failures)

    def finish(self, sample_limit=0):
        rows = list(self.rows.values())
        missing = {f: sum(r.get(f) in (None, "") for r in rows) for f in self.required}
        accepted = [r for r in rows if all(r.get(f) not in (None, "") for f in self.required)]
        status = "blocked" if not rows else "partial"
        if rows and not self.failures and not any(missing.values()):
            status = "sample_pass" if sample_limit else ("complete" if self.complete else "partial")
        report = {"project": self.project, "started_at": self.started, "finished_at": utcnow(),
                  "status": status, "scope": "sample" if sample_limit else "full",
                  "requested_sample_limit": sample_limit, "source_exhausted": self.complete,
                  "discovered": self.discovered, "records": len(rows), "accepted": len(accepted),
                  "failures": len(self.failures), "missing_required": missing, "notes": self.notes}
        atomic_json(self.folder / "records.json", rows)
        atomic_json(self.folder / "accepted.json", accepted)
        atomic_json(self.folder / "failures.json", self.failures)
        atomic_json(self.folder / "report.json", report)
        write_csv(self.folder / "data.csv", rows, self.required)
        write_csv(self.folder / "accepted.csv", accepted, list(rows[0]) if rows else self.required)
        self.database.close()
        return report


def csv_safe(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def write_csv(path, rows, columns):
    fields = list(dict.fromkeys([*columns, *(k for r in rows for k in r)]))
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".csv.tmp")
    with temp.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: csv_safe(v) for k, v in row.items()})
    temp.replace(path)

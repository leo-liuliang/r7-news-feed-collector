import json

import pytest
from defusedxml.common import EntitiesForbidden

from r7_collector.adapter import date_iso, parse_feed
from r7_collector.core import Delivery, SourceError, csv_safe


def test_rss_portuguese_date_and_cdata():
    xml = '<rss><channel><item><title>A &amp; B</title><link>https://example.org/a</link><description><![CDATA[<p>Olá</p>]]></description><pubDate>Sex, 11 Dez 2026 01:53:17 -0300</pubDate></item></channel></rss>'
    row = parse_feed(xml, 'https://example.org/feed')[0]
    assert row['text'] == 'Olá'
    assert date_iso(row['published_raw']) == '2026-12-11T04:53:17+00:00'

def test_atom_skips_self_link_and_handles_timezone():
    xml = '<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>T</title><link href="/a"/><link rel="self" href="/api"/><updated>2026-12-11T10:00:00Z</updated><content>Hello</content></entry></feed>'
    assert parse_feed(xml, 'https://example.org/feed')[0]['url'] == 'https://example.org/a'

def test_feed_rejects_html_and_entities():
    with pytest.raises(SourceError):
        parse_feed('<html/>', 'https://example.org')
    with pytest.raises(EntitiesForbidden):
        parse_feed('<!DOCTYPE rss [<!ENTITY x SYSTEM "file:///etc/passwd">]><rss>&x;</rss>', 'https://example.org')

def test_quality_gate_and_resume(tmp_path):
    d = Delivery(tmp_path, 'sample', ['name'])
    d.add('1', {'name':''}, 'https://example.org')
    assert d.finish(10)['status'] == 'partial'
    with pytest.raises(ValueError):
        Delivery(tmp_path, 'sample', ['name'])
    d = Delivery(tmp_path, 'sample', ['name'], resume=True)
    d.add('1', {'name':'Acme'}, 'https://example.org')
    report = d.finish(10)
    assert report['accepted'] == 1
    assert report['records'] == 1

def test_csv_formula_escaping_preserves_json(tmp_path):
    d = Delivery(tmp_path, 'sample', ['name'])
    d.add('1', {'name':'=HYPERLINK("evil")'}, 'https://example.org')
    d.finish(1)
    assert json.loads((tmp_path / 'records.json').read_text())[0]['name'].startswith('=')
    assert csv_safe('  =1+1').startswith("'")


def test_local_samples_are_traceable():
    import csv
    from pathlib import Path
    folder = Path(__file__).resolve().parents[1] / "samples/portfolio"
    with (folder / "sample.csv").open(encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    assert rows and len(rows) == json.loads((folder / "audit.json").read_text())["portfolio_rows"]
    urls = [r.get("url") or r.get("detail_url") for r in rows]
    assert len(set(urls)) == len(rows)
    assert all(url.startswith("https://") and r["fetched_at"] for url, r in zip(urls, rows, strict=True))

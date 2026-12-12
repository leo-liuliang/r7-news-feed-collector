"""RSS 2.0 / Atom / RDF feeds; preserve full feed text and original dates."""
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from defusedxml import ElementTree as ET

from .core import SourceError

FEEDS = {'r7': ['https://www.r7.com/arc/outboundfeeds/rss/?outputType=xml']}
REQUIRED = ["title", "url", "published_raw", "published_utc", "text"]


def text(value):
    return BeautifulSoup(value or "", "html.parser").get_text(" ", strip=True)


def date_iso(value):
    if not value:
        return ""
    normalized = value
    months = {"Jan": "Jan", "Fev": "Feb", "Mar": "Mar", "Abr": "Apr", "Mai": "May", "Jun": "Jun", "Jul": "Jul", "Ago": "Aug", "Set": "Sep", "Out": "Oct", "Nov": "Nov", "Dez": "Dec"}
    normalized = re.sub(r"^\w+,\s*", "", normalized)
    for local, english in months.items():
        normalized = re.sub(r"\b" + local + r"\b", english, normalized, flags=re.I)
    try:
        dt = parsedate_to_datetime(normalized)
    except (ValueError, TypeError):
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return ""
    return dt.astimezone(timezone.utc).isoformat() if dt.tzinfo else ""


def parse_feed(body, source):
    root = ET.fromstring(body)
    if root.tag.split("}")[-1] not in {"rss", "feed", "RDF"}:
        raise SourceError("Expected RSS/Atom XML, not an HTML landing page")
    rows = []
    for item in root.iter():
        if item.tag.split("}")[-1] not in {"item", "entry"}:
            continue
        values = {}
        categories = []
        for child in item:
            key = child.tag.split("}")[-1]
            value = "".join(child.itertext()).strip()
            if key == "link" and child.get("href"):
                if child.get("rel", "alternate") != "alternate":
                    continue
                value = child.get("href")
            if key == "category":
                categories.append(child.get("term") or value)
            values[key] = value
        link = urljoin(source, values.get("link", "")) if values.get("link") else ""
        published = values.get("pubDate") or values.get("published") or values.get("updated", "")
        content = values.get("encoded") or values.get("content") or values.get("description") or values.get("summary", "")
        rows.append({"title": text(values.get("title")), "url": link,
                     "published_raw": published, "published_utc": date_iso(published),
                     "text": text(content), "author": text(values.get("creator") or values.get("author")),
                     "categories": "; ".join(categories), "feed_url": source,
                     "content_scope": "feed_content_only"})
    return rows


def crawl(client, delivery, config, limit):
    feeds = config.get("feeds") or FEEDS[delivery.project]
    seen = set(delivery.rows)
    for feed in feeds:
        try:
            response = client.get(feed)
            feed_evidence = dict(client.last_evidence)
            rows = parse_feed(response.text, feed)
            if not rows:
                raise SourceError("Feed contains no entries")
            delivery.discovered += len(rows)
            for row in rows:
                key = row["url"]
                if not key:
                    delivery.fail(feed, "Entry has no article URL")
                    continue
                if key in seen:
                    continue
                if limit and len(delivery.rows) >= limit:
                    return
                if not row["text"] and config.get("enrich_missing", True):
                    from urllib.parse import urlsplit
                    host = urlsplit(key).hostname or ""
                    domain = "r7.com"
                    if (host == domain or host.endswith("." + domain)) and key.startswith("https://"):
                        try:
                            article = client.get(key)
                            soup = BeautifulSoup(article.content, "html.parser")
                            meta = soup.select_one('meta[property="og:description"], meta[name="description"]')
                            summary = (meta.get("content") or "").strip() if meta else ""
                            if summary and summary != row["title"] and not soup.select_one("form#challenge-form"):
                                row.update(text=summary, content_scope="article_metadata",
                                           article_url=article.url, article_sha256=client.last_evidence["sha256"],
                                           article_fetched_at=client.last_evidence["fetched_at"])
                        except SourceError as exc:
                            delivery.fail(key, exc)
                delivery.add(key, row, feed, feed_evidence)
                seen.add(key)
        except Exception as exc:
            delivery.fail(feed, exc)
    delivery.complete = not delivery.failures

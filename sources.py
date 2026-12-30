"""Collect dated text for human review, isolated from the return model. See SOURCES.md."""
import argparse
import csv
import hashlib
import html
import io
import json
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from http.client import HTTPException
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

FEEDS = [
    ("AAPL", "https://www.apple.com/newsroom/rss-feed.rss"),
    ("MSFT", "https://blogs.microsoft.com/feed/"),
    ("NVDA", "https://nvidianews.nvidia.com/releases.xml"),
]
TICKERS = "AAPL MSFT NVDA JPM AMZN WMT CAT JNJ GS IBM CSCO MCD TRV KO MMM".split()
POSITIVE = re.compile(r"\b(beats?|outperforms?|upgrade[ds]?|raises? guidance|surges?|record profits?)\b", re.I)
NEGATIVE = re.compile(r"\b(miss(es|ed)?|downgrade[ds]?|cuts? guidance|plunges?|investigation|recalls?|lawsuits?|bankruptcy)\b", re.I)
SYMBOL = r"[A-Za-z]{1,6}(?:[.-][A-Za-z])?"
CASHTAG = re.compile(r"(?<!\w)\$(" + SYMBOL + r")(?!\w)")
MAX_WEB_BYTES = 5_000_000


def utc(dt):
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def timestamp(raw):
    """Accept only timestamps with an explicit timezone. Keep unknown dates null."""
    for parser in (datetime.fromisoformat, parsedate_to_datetime):
        try:
            dt = parser(str(raw).strip())
            if dt.tzinfo:
                return utc(dt)
        except (ValueError, TypeError, OverflowError):
            pass
    return None


def clean(text):
    return " ".join(html.unescape(str(text or "")).split())


def safe_url(url):
    if not isinstance(url, str):
        return ""
    try:
        parsed = urlsplit(url)
        if (parsed.scheme in ("https", "http") and parsed.hostname
                and not parsed.username and not parsed.password):
            return url
    except ValueError:
        pass
    return ""


def evidence(ticker, kind, source, text, link, date, seen):
    if not isinstance(ticker, str):
        raise ValueError("Ticker must be a string")
    ticker = ticker.strip().lstrip("$").upper()
    if not re.fullmatch(SYMBOL, ticker):
        raise ValueError(f"Invalid ticker {ticker!r}")
    text, source = clean(text), clean(source)[:100]
    if not text:
        raise ValueError("Missing headline or post")
    published = timestamp(date)
    # Ignore tracking parameters and syndication repeats within the same source.
    key = json.dumps([ticker, kind, source.casefold(), text.casefold()])
    text = text[:600]
    pos, neg = bool(POSITIVE.search(text)), bool(NEGATIVE.search(text))
    tone = ("neutral", "positive", "negative", "mixed")[pos + 2 * neg]
    return dict(id=hashlib.sha256(key.encode()).hexdigest()[:24], ticker=ticker,
                kind=kind, source=source, text=text, url=safe_url(link), tone=tone,
                published=published, seen=seen, available=max(seen, published or seen))


def parse_social(raw, seen):
    """Read X archive tweets.js as JSON data, never execute JavaScript."""
    raw = re.sub(r"^\s*window\.YTD\.tweets?\.part\d+\s*=\s*", "", raw).strip()
    if raw.startswith(("[", "{")):
        rows = json.loads(raw.removesuffix(";"))
        if isinstance(rows, dict):
            rows = rows.get("data", rows.get("tweets", [rows]))
        if isinstance(rows, dict):
            rows = [rows]
    else:
        rows = csv.DictReader(io.StringIO(raw))
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Expected post objects")
        if isinstance(row.get("tweet"), dict):
            row = row["tweet"]
        text = row.get("full_text") or row.get("text")
        if not isinstance(text, str) or not text.strip():
            continue
        explicit = row.get("ticker") or row.get("symbol")
        symbols = [explicit] if explicit else sorted(set(CASHTAG.findall(text.upper())))
        identifier = str(row.get("id_str") or row.get("id") or "")
        url = row.get("url") or (f"https://x.com/i/status/{identifier}" if identifier.isdigit() else "")
        for ticker in symbols:
            yield evidence(ticker, "social", row.get("source_name") or "X / Twitter",
                           text, url, row.get("created_at") or row.get("published"), seen)


def parse_feed(ticker, raw, base, seen):
    if "<!DOCTYPE" in raw.upper() or "<!ENTITY" in raw.upper():
        raise ValueError("XML declarations with DTD or entities are unsupported")
    root = ET.fromstring(raw)
    channel = root.find("{*}channel")
    title = (channel if channel is not None else root).findtext("{*}title")
    for entry in root.iter():
        if entry.tag.split("}")[-1] not in ("item", "entry"):
            continue
        text = entry.findtext("{*}title")
        if not clean(text):
            continue
        source = entry.findtext("{*}source") or title or urlsplit(base).hostname or "RSS"
        link = next((n.get("href") or n.text or "" for n in entry.findall("{*}link")
                     if n.get("rel", "alternate") == "alternate"), "")
        date = (entry.findtext("{*}pubDate") or entry.findtext("{*}published")
                or entry.findtext("{*}updated") or entry.findtext("{*}date"))
        yield evidence(ticker, "news", source, text,
                       urljoin(base, link.strip()) if link else "", date, seen)


class Page(HTMLParser):
    """Extract page metadata and simple two-column financial tables."""
    def __init__(self):
        super().__init__()
        self.meta, self.facts, self.cells = {}, {}, []
        self.field = self.title = self.canonical = ""

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta":
            key = attrs.get("property") or attrs.get("name")
            if key and attrs.get("content"):
                self.meta[key.lower()] = attrs["content"]
        elif tag == "link" and attrs.get("rel") == "canonical":
            self.canonical = attrs.get("href") or ""
        elif tag == "tr":
            self.cells = []
        elif tag in ("td", "th", "title"):
            self.field = tag
            if tag != "title":
                self.cells.append("")

    def handle_data(self, data):
        if self.field == "title":
            self.title += data
        elif self.field and self.cells:
            self.cells[-1] += data

    def handle_endtag(self, tag):
        if tag == self.field:
            self.field = ""
        if tag == "tr" and len(self.cells) == 2:
            name, value = map(clean, self.cells)
            if name in ("Market Cap", "Revenue (ttm)", "PE Ratio") and value:
                self.facts.setdefault(name, value.split()[0])


def parse_page(ticker, raw, base, seen):
    page = Page()
    page.feed(raw)
    page.close()
    meta = page.meta
    link = base or page.canonical or meta.get("og:url", "")
    source = meta.get("og:site_name") or urlsplit(link).hostname or "Finance page"
    text = meta.get("og:title") or page.title
    if page.facts:
        text = " · ".join(f"{name} {value}" for name, value in page.facts.items())
    elif meta.get("og:description") and meta["og:description"] != text:
        text = f"{text} — {meta['og:description']}" if text else meta["og:description"]
    date = meta.get("article:published_time") or meta.get("datepublished")
    yield evidence(ticker, "finance", source, text, link, date, seen)


def read_input(location):
    """Only the operator can request downloads. Never crawl links inside documents."""
    if location.startswith("https://"):
        req = Request(location, headers={"User-Agent": "PersonalResearchReader/1.0"})
        with urlopen(req, timeout=16) as response:
            raw = response.read(MAX_WEB_BYTES + 1)
            if len(raw) > MAX_WEB_BYTES:
                raise ValueError("Page exceeds the 5 MB limit")
            return raw.decode(response.headers.get_content_charset() or "utf-8-sig"), response.url
    return Path(location).read_text(encoding="utf-8-sig"), ""


def merge(existing, fresh):
    by_id = {item["id"]: item for item in existing}
    for item in fresh:
        by_id.setdefault(item["id"], item)
    return sorted(by_id.values(), key=lambda i: i["published"] or i["seen"], reverse=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--feed", action="append", nargs=2, metavar=("TICKER", "RSS_OR_ATOM"), default=[])
    parser.add_argument("--page", action="append", nargs=2, metavar=("TICKER", "HTML"), default=[])
    parser.add_argument("--social", action="append", type=Path, metavar="LOCAL_EXPORT", default=[])
    parser.add_argument("--sample", action="store_true", help="Fetch the built-in free research sources")
    parser.add_argument("--limit", type=int, help="Max items per input (e.g. 4)")
    parser.add_argument("-o", "--output", type=Path, default=Path("data/evidence.json"))
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    if args.sample:
        args.feed += FEEDS
        args.page += [(s, f"https://stockanalysis.com/stocks/{s.lower()}/") for s in TICKERS]
    if not (args.feed or args.page or args.social):
        parser.error("Choose --feed, --page, --social, or --sample")

    out = args.output
    previous = json.loads(out.read_text(encoding="utf-8"))["items"] if out.exists() else []
    fresh, failures = [], 0
    jobs = [(parse_feed, *f) for f in args.feed] + [(parse_page, *p) for p in args.page]
    jobs += [(parse_social, "", path) for path in args.social]
    for parse, ticker, location in jobs:
        try:
            if parse is parse_social:
                raw = location.read_text(encoding="utf-8-sig")
                records = parse_social(raw, utc(datetime.now(timezone.utc)))
            else:
                raw, base = read_input(location)
                records = parse(ticker, raw, base, utc(datetime.now(timezone.utc)))
            batch = merge([], records)
            if not batch:
                raise ValueError("No ticker-tagged records found")
            fresh.extend(batch[:args.limit])
        except (OSError, HTTPException, ValueError, TypeError, ET.ParseError, csv.Error, LookupError) as error:
            print(f"{ticker} {location} skipped — {error}", file=sys.stderr)
            failures += 1
    if fresh:
        items = merge(previous, fresh)
        result = {"updated": utc(datetime.now(timezone.utc)), "items": items}
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(out.suffix + ".tmp")
        tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(out)
        print(f"Added {len(items) - len(previous)} unique records, {len(items)} total in {out}")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())

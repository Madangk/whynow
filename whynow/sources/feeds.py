"""Company blogs, changelogs and newsrooms, read from their RSS or Atom feed.

Most company sites publish a feed (often /feed, /rss.xml or /blog/rss). Feeds are meant to be read
by software, so this is a polite, permitted way to notice launches, funding news, new leaders and
engineering posts about data problems.

Every response is saved to a cache folder. With offline=True only the cache is read.
"""
import hashlib
import re
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import List, Optional

from .jobs import USER_AGENT, SourceError, parse_date, strip_html

ATOM = "{http://www.w3.org/2005/Atom}"
MAX_BYTES = 5_000_000


@dataclass
class FeedItem:
    title: str
    url: str
    published: Optional[date]
    summary: str = ""


def cache_path(cache_dir: Path, url: str) -> Path:
    """One file per feed URL. The demo's saved feeds use the same names."""
    host = re.sub(r"^https?://", "", url).split("/")[0]
    digest = hashlib.sha1(url.encode("utf-8")).hexdigest()[:10]
    return Path(cache_dir) / f"feed_{re.sub(r'[^A-Za-z0-9.-]', '_', host)}_{digest}.xml"


def fetch_raw(url: str, timeout: int = 20) -> bytes:
    if not url.startswith(("http://", "https://")):
        raise SourceError(f"feed URL must start with http(s)://, got '{url}'")
    req = urllib.request.Request(url, headers={
        "User-Agent": USER_AGENT,
        "Accept": "application/rss+xml, application/atom+xml, application/xml;q=0.9, */*;q=0.5"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as e:
        raise SourceError(f"feed returned HTTP {e.code}: {url}") from e
    except (urllib.error.URLError, TimeoutError) as e:
        raise SourceError(f"could not reach feed {url}: {e}") from e
    if len(data) > MAX_BYTES:
        raise SourceError(f"feed is larger than 5 MB, skipped: {url}")
    return data


def get_feed(url: str, cache_dir: Optional[Path] = None, offline: bool = False, pause: float = 0.5) -> List[FeedItem]:
    path = cache_path(cache_dir, url) if cache_dir else None
    if offline:
        if not path or not path.exists():
            raise SourceError(f"offline and nothing cached for feed {url}")
        raw = path.read_bytes()
    else:
        raw = fetch_raw(url)
        time.sleep(pause)
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
    return parse(raw, url)


def parse(raw: bytes, url: str = "") -> List[FeedItem]:
    """Read RSS 2.0 or Atom. Returns the items with a title, newest first."""
    if b"<!ENTITY" in raw[:2000]:
        raise SourceError(f"feed declares XML entities, skipped for safety: {url}")
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as e:
        raise SourceError(f"not a valid RSS or Atom feed ({e}): {url}") from e
    items = _atom(root) if root.tag == f"{ATOM}feed" else _rss(root)
    items = [i for i in items if i.title]
    items.sort(key=lambda i: i.published or date.min, reverse=True)
    return items


def _text(el) -> str:
    return (el.text or "").strip() if el is not None else ""


def _rss(root) -> List[FeedItem]:
    out = []
    for it in root.iter("item"):
        out.append(FeedItem(strip_html(_text(it.find("title"))), _text(it.find("link")),
                            _rfc822(_text(it.find("pubDate"))), strip_html(_text(it.find("description")))[:600]))
    return out


def _atom(root) -> List[FeedItem]:
    out = []
    for e in root.iter(f"{ATOM}entry"):
        link = ""
        for l in e.findall(f"{ATOM}link"):
            if l.get("rel", "alternate") == "alternate":
                link = l.get("href", "")
                break
        when = _text(e.find(f"{ATOM}published")) or _text(e.find(f"{ATOM}updated"))
        summary = _text(e.find(f"{ATOM}summary")) or _text(e.find(f"{ATOM}content"))
        out.append(FeedItem(strip_html(_text(e.find(f"{ATOM}title"))), link, parse_date(when), strip_html(summary)[:600]))
    return out


def _rfc822(value: str) -> Optional[date]:
    if not value:
        return None
    try:
        return parsedate_to_datetime(value).date()
    except (TypeError, ValueError):
        return parse_date(value)

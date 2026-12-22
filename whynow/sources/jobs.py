"""Open roles from public job-board APIs (no API key needed). Ported from buying-signal-tracker.

  - Greenhouse: https://boards-api.greenhouse.io/v1/boards/<token>/jobs?content=true
  - Lever:      https://api.lever.co/v0/postings/<token>?mode=json
  - Ashby:      https://api.ashbyhq.com/posting-api/job-board/<token>

Every response is saved to a cache folder. With offline=True nothing is downloaded and only the
cache is read, which is how the demo and the tests run.
"""
import html
import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import List, Optional

from .. import __version__

USER_AGENT = f"whynow/{__version__} (+https://github.com/Madangk/whynow)"
NAMES = {"greenhouse": "Greenhouse", "lever": "Lever", "ashby": "Ashby"}
URLS = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true",
    "lever": "https://api.lever.co/v0/postings/{token}?mode=json",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{token}",
}


@dataclass
class Job:
    title: str
    department: str
    location: str
    url: str
    posted_at: Optional[date]
    description: str = ""


class SourceError(Exception):
    pass


def cache_path(cache_dir: Path, board: str, token: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", token)
    return Path(cache_dir) / f"{board}_{safe}.json"


def fetch_raw(board: str, token: str, timeout: int = 20):
    if board not in URLS:
        raise SourceError(f"unknown job board '{board}' (use greenhouse, lever or ashby)")
    req = urllib.request.Request(URLS[board].format(token=token),
                                 headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise SourceError(f"no {NAMES[board]} job board called '{token}' (check the careers URL)") from e
        raise SourceError(f"{NAMES[board]} returned HTTP {e.code} for '{token}'") from e
    except (urllib.error.URLError, TimeoutError) as e:
        raise SourceError(f"could not reach {NAMES[board]} for '{token}': {e}") from e


def get_jobs(board: str, token: str, cache_dir: Optional[Path] = None, offline: bool = False,
             pause: float = 0.5) -> List[Job]:
    if board not in URLS:
        raise SourceError(f"unknown job board '{board}' (use greenhouse, lever or ashby)")
    path = cache_path(cache_dir, board, token) if cache_dir else None
    if offline:
        if not path or not path.exists():
            raise SourceError(f"offline and nothing cached for {NAMES[board]} '{token}'")
        raw = json.loads(path.read_text(encoding="utf-8"))
    else:
        raw = fetch_raw(board, token)
        time.sleep(pause)  # be polite to public APIs
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(raw), encoding="utf-8")
    return normalise(board, raw)


# ---------- normalising ----------

def normalise(board: str, raw) -> List[Job]:
    if board == "greenhouse":
        return [_greenhouse(j) for j in raw.get("jobs", [])]
    if board == "lever":
        return [_lever(j) for j in raw]
    if board == "ashby":
        return [_ashby(j) for j in raw.get("jobs", []) if j.get("isListed", True)]
    raise SourceError(f"unknown job board '{board}'")


def strip_html(text: str) -> str:
    text = html.unescape(text or "")          # Greenhouse sends escaped HTML
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _greenhouse(j) -> Job:
    depts = ", ".join(d.get("name", "") for d in j.get("departments", []) or [])
    return Job(j.get("title", ""), depts, (j.get("location") or {}).get("name", ""), j.get("absolute_url", ""),
               parse_date(j.get("first_published") or j.get("updated_at")), strip_html(j.get("content", "")))


def _lever(j) -> Job:
    cats = j.get("categories") or {}
    created = j.get("createdAt")
    posted = datetime.fromtimestamp(created / 1000, tz=timezone.utc).date() if isinstance(created, (int, float)) else None
    return Job(j.get("text", ""), cats.get("team", "") or cats.get("department", ""), cats.get("location", ""),
               j.get("hostedUrl", ""), posted, j.get("descriptionPlain", "") or strip_html(j.get("description", "")))


def _ashby(j) -> Job:
    return Job(j.get("title", ""), j.get("department", "") or j.get("team", ""), j.get("location", ""),
               j.get("jobUrl", ""), parse_date(j.get("publishedAt")),
               j.get("descriptionPlain", "") or strip_html(j.get("descriptionHtml", "")))


def parse_date(value) -> Optional[date]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).date()
    except ValueError:
        return None

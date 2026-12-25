"""New public repositories in a company's GitHub organisation, from GitHub's public REST API.

  https://api.github.com/orgs/<org>/repos?type=public&sort=created&direction=desc&per_page=50

No token is needed. GitHub allows 60 unauthenticated requests an hour per IP address, which is one
request per account, so whynow makes a single request per organisation, pauses between them, and stops
early with a clear message when the limit is reached.

Only repository facts are kept (name, description, topics, language, dates, link). Nothing about the
people who own or contribute to a repository is read or stored.

Every response is saved to a cache folder. With offline=True only the cache is read.
"""
import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import List, Optional

from .jobs import USER_AGENT, SourceError, parse_date

API_URL = "https://api.github.com/orgs/{org}/repos?type=public&sort=created&direction=desc&per_page=50"
ORG_NAME = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")


class RateLimited(SourceError):
    """GitHub's hourly limit for unauthenticated requests was reached. Later accounts are skipped."""


@dataclass
class Repo:
    name: str
    url: str
    description: str
    created: Optional[date]
    pushed: Optional[date]
    language: str = ""
    topics: List[str] = field(default_factory=list)
    fork: bool = False
    archived: bool = False

    @property
    def text(self) -> str:
        """Everything a keyword can match: name (dashes become spaces), description, topics, language."""
        name = re.sub(r"[-_.]+", " ", self.name)
        topics = " ".join(t.replace("-", " ") for t in self.topics)
        return f"{name} {self.description} {topics} {self.language}"


def clean_org(value: str) -> str:
    """'https://github.com/Acme-Inc/' or '@acme-inc' -> 'acme-inc'. Returns '' if it is not an org name."""
    v = (value or "").strip()
    v = re.sub(r"^(?:https?://)?(?:www\.)?github\.com/", "", v, flags=re.I).lstrip("@")
    v = v.split("/")[0].split("?")[0].strip()
    return v.lower() if ORG_NAME.match(v) else ""


def cache_path(cache_dir: Path, org: str) -> Path:
    return Path(cache_dir) / f"github_{clean_org(org) or re.sub(r'[^A-Za-z0-9_.-]', '_', org)}.json"


def fetch_raw(org: str, timeout: int = 20):
    name = clean_org(org)
    if not name:
        raise SourceError(f"'{org}' is not a GitHub organisation name")
    req = urllib.request.Request(API_URL.format(org=name), headers={
        "User-Agent": USER_AGENT, "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise SourceError(f"no public GitHub organisation called '{name}'") from e
        if e.code in (403, 429) and (e.headers or {}).get("X-RateLimit-Remaining", "") == "0":
            raise RateLimited("GitHub's limit of 60 requests an hour without a token was reached; "
                              "run 'whynow collect' again in an hour") from e
        raise SourceError(f"GitHub returned HTTP {e.code} for '{name}'") from e
    except (urllib.error.URLError, TimeoutError) as e:
        raise SourceError(f"could not reach GitHub for '{name}': {e}") from e
    except ValueError as e:
        raise SourceError(f"GitHub sent something that is not JSON for '{name}'") from e


def get_repos(org: str, cache_dir: Optional[Path] = None, offline: bool = False, pause: float = 1.0) -> List[Repo]:
    path = cache_path(cache_dir, org) if cache_dir else None
    if offline:
        if not path or not path.exists():
            raise SourceError(f"offline and nothing cached for GitHub '{org}'")
        raw = json.loads(path.read_text(encoding="utf-8"))
    else:
        raw = fetch_raw(org)
        time.sleep(pause)  # be polite to a free public API
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(raw), encoding="utf-8")
    return normalise(raw)


def normalise(raw) -> List[Repo]:
    """Turn GitHub's repository list into Repo records, newest first. Anything unexpected is skipped."""
    if not isinstance(raw, list):
        raise SourceError("GitHub's answer was not a list of repositories")
    out = []
    for r in raw:
        if not isinstance(r, dict) or not r.get("name") or not r.get("html_url"):
            continue
        out.append(Repo(
            name=str(r["name"]), url=str(r["html_url"]), description=str(r.get("description") or "")[:300],
            created=parse_date(r.get("created_at")), pushed=parse_date(r.get("pushed_at")),
            language=str(r.get("language") or ""), topics=[str(t) for t in r.get("topics") or []],
            fork=bool(r.get("fork")), archived=bool(r.get("archived"))))
    out.sort(key=lambda r: r.created or date.min, reverse=True)
    return out

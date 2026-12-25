"""Turn raw source items into evidence: which signal type a job is, and which technologies it names."""
from datetime import date
from typing import List, Optional

from .config import Config, SignalType, word_pattern
from .models import CONFIRMED, Account, Evidence
from .sources.feeds import FeedItem
from .sources.github import Repo
from .sources.jobs import NAMES, Job


def match_job(job: Job, cfg: Config) -> Optional[SignalType]:
    """The first signal type in the config whose keywords appear in the title or department."""
    text = f"{job.title} {job.department}".lower()
    for s in cfg.job_signals:
        if any(p.search(text) for p in s.patterns):
            return s
    return None


def find_tech(text: str, cfg: Config) -> List[str]:
    t = (text or "").lower()
    return [tech for tech in cfg.tech_fit if word_pattern(tech).search(t)]


def job_evidence(account: Account, jobs: List[Job], cfg: Config, fetched: date) -> List[Evidence]:
    """One evidence item per relevant open role. Roles that match no signal type are left out."""
    out = []
    board = NAMES.get(account.job_board, account.job_board)
    for job in jobs:
        sig = match_job(job, cfg)
        if not sig:
            continue
        where = ", ".join(x for x in (job.department, job.location) if x)
        out.append(Evidence(
            account_id=account.id, type=sig.type, claim=f"Hiring: {job.title}",
            source=f"job board ({board})", source_url=job.url or "",
            published_at=job.posted_at, fetched_at=fetched, confidence=CONFIRMED,
            snippet=where, tech=find_tech(f"{job.title} {job.description}", cfg)))
    return out


FEED_SOURCES = {"blog_rss": ("company blog", "Blog post"), "changelog_rss": ("changelog", "Changelog")}


def match_feed_item(item: FeedItem, cfg: Config) -> Optional[SignalType]:
    """The first signal type whose feed keywords appear in the post title."""
    text = item.title.lower()
    for s in cfg.feed_signals:
        if any(p.search(text) for p in s.feed_patterns):
            return s
    return None


def feed_evidence(account: Account, items: List[FeedItem], field: str, cfg: Config, fetched: date) -> List[Evidence]:
    """One evidence item per post whose title matches a signal type. Other posts are left out."""
    source, kind = FEED_SOURCES[field]
    out = []
    for item in items:
        sig = match_feed_item(item, cfg)
        if not sig:
            continue
        out.append(Evidence(
            account_id=account.id, type=sig.type, claim=f"{kind}: {item.title}", source=source,
            source_url=item.url or getattr(account, field), published_at=item.published, fetched_at=fetched,
            confidence=CONFIRMED, snippet=item.summary[:160], tech=find_tech(f"{item.title} {item.summary}", cfg)))
    return out


GITHUB_SOURCE = "GitHub"


def match_repo(repo: Repo, cfg: Config) -> Optional[SignalType]:
    """The first signal type whose repo keywords appear in the repo's name, description, topics or language."""
    text = repo.text.lower()
    for s in cfg.repo_signals:
        if any(p.search(text) for p in s.repo_patterns):
            return s
    return None


def github_evidence(account: Account, repos: List[Repo], cfg: Config, fetched: date) -> List[Evidence]:
    """One evidence item per public repo made recently that matches a signal type.

    Forks, archived repos, repos with no creation date and repos older than the signal's max_age_days
    are left out, so only new, dated, company-made work counts.
    """
    out = []
    for repo in repos:
        if repo.fork or repo.archived or not repo.created:
            continue
        sig = match_repo(repo, cfg)
        if not sig or (fetched - repo.created).days > sig.max_age_days:
            continue
        tech = find_tech(repo.text, cfg)
        named = f" ({', '.join(tech)})" if tech else ""
        out.append(Evidence(
            account_id=account.id, type=sig.type, claim=f"New public repo: {repo.name}{named}",
            source=GITHUB_SOURCE, source_url=repo.url, published_at=repo.created, fetched_at=fetched,
            confidence=CONFIRMED, snippet=repo.description[:160], tech=tech))
    return out

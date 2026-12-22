"""Turn raw source items into evidence: which signal type a job is, and which technologies it names."""
from datetime import date
from typing import List, Optional

from .config import Config, SignalType, word_pattern
from .models import CONFIRMED, Account, Evidence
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

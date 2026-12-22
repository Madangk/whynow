"""Evidence you add yourself: a launch you read about, a new leader, a funding round.

evidence.csv columns: account, type, claim, source_url, published_at, confidence (optional), snippet (optional).
Every row needs a source URL and a date, so it can be checked and can age like any other signal.
"""
import csv
from datetime import date
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from ..models import CONFIRMED, INFERRED, Account, Evidence

SOURCE = "added by you"
REQUIRED = {"account", "type", "claim", "source_url", "published_at"}


class EvidenceFileError(Exception):
    pass


def read_evidence(path, find_account: Callable[[str], Optional[Account]], signal_types,
                  today: date) -> Tuple[List[Evidence], List[str]]:
    path = Path(path)
    if not path.exists():
        raise EvidenceFileError(f"no file at {path}")
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = REQUIRED - {(h or "").strip().lower() for h in reader.fieldnames or []}
        if missing:
            raise EvidenceFileError(f"{path.name} is missing columns: {', '.join(sorted(missing))}")
        rows = [{(k or "").strip().lower(): (v or "").strip() for k, v in r.items()} for r in reader]

    items, problems = [], []
    for line, r in enumerate(rows, start=2):
        acc = find_account(r["account"])
        if not acc:
            problems.append(f"row {line}: no imported account matches '{r['account']}'")
            continue
        if r["type"] not in signal_types:
            problems.append(f"row {line}: '{r['type']}' is not a signal type in your config")
            continue
        if not r["claim"]:
            problems.append(f"row {line}: the claim is empty")
            continue
        if not r["source_url"].startswith(("http://", "https://")):
            problems.append(f"row {line}: needs a source URL starting with http(s)://, so the claim can be checked")
            continue
        try:
            published = date.fromisoformat(r["published_at"])
        except ValueError:
            problems.append(f"row {line}: published_at must be a date like 2026-12-01")
            continue
        confidence = (r.get("confidence") or CONFIRMED).lower()
        if confidence not in (CONFIRMED, INFERRED):
            problems.append(f"row {line}: confidence must be 'confirmed' or 'inferred'")
            continue
        items.append(Evidence(acc.id, r["type"], r["claim"], SOURCE, r["source_url"], published, today,
                              confidence, r.get("snippet", "")))
    return items, problems

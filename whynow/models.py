"""The records whynow works with. Evidence is the core one: every score points back to it."""
from dataclasses import dataclass, field
from datetime import date
from typing import List, Optional, Tuple

CONFIRMED = "confirmed"   # stated in the source
INFERRED = "inferred"     # a reading of the source; drafts must word it as a question


@dataclass
class Account:
    id: str
    name: str
    domain: str = ""
    industry: str = ""
    employees: int = 0
    region: str = ""
    tech: List[str] = field(default_factory=list)
    job_board: str = ""        # greenhouse, lever or ashby
    job_board_token: str = ""  # the company's slug on that board
    blog_rss: str = ""
    changelog_rss: str = ""
    github_org: str = ""
    notes: str = ""


@dataclass
class Evidence:
    account_id: str
    type: str
    claim: str
    source: str
    source_url: str
    published_at: Optional[date]
    fetched_at: date
    confidence: str = CONFIRMED
    snippet: str = ""
    tech: List[str] = field(default_factory=list)  # technologies the source mentions
    id: Optional[int] = None


@dataclass
class FitPart:
    factor: str
    points: float
    max_points: float
    reason: str


@dataclass
class FitResult:
    parts: List[FitPart]

    @property
    def score(self) -> float:
        return sum(p.points for p in self.parts)


@dataclass
class TimingItem:
    evidence: Evidence
    label: str
    weight: float
    half_life_days: float
    age_days: Optional[int]
    contribution: float
    counted: bool          # False when a stronger item of the same type is counted instead
    note: str = ""         # e.g. "older than 90 days, ignored"


@dataclass
class Ranked:
    account: Account
    fit: FitResult
    timing_items: List[TimingItem]
    timing: float
    priority: float
    bucket: str
    rank: int = 0

    @property
    def counted(self) -> List[TimingItem]:
        return sorted((t for t in self.timing_items if t.counted), key=lambda t: t.contribution, reverse=True)

    @property
    def top(self) -> Optional[TimingItem]:
        c = self.counted
        return c[0] if c else None

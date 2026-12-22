"""Fit, timing, priority and buckets. Every number here can be explained from the config and the evidence."""
from datetime import date
from typing import Dict, List

from .config import Config
from .models import Account, Evidence, FitPart, FitResult, Ranked, TimingItem

ACT_NOW, WATCH, OPPORTUNISTIC, DEPRIORITISE = "Act now", "Watch", "Opportunistic", "Deprioritise"
BUCKETS = [ACT_NOW, WATCH, OPPORTUNISTIC, DEPRIORITISE]
ACTIONS = {
    ACT_NOW: "Reach out this week",
    WATCH: "Good fit, no trigger yet: wait for one",
    OPPORTUNISTIC: "Something is happening, but the fit is weaker",
    DEPRIORITISE: "Leave alone for now",
}


# ---------- fit ----------

def fit(account: Account, evidence: List[Evidence], cfg: Config) -> FitResult:
    ind = cfg.industry_points.get(account.industry.strip().lower())
    industry = FitPart("Industry", min(ind or 0, cfg.industry_max), cfg.industry_max,
                       f"{account.industry or 'No industry'}" + ("" if ind is not None else " (not in your ICP list)"))

    size_pts = 0.0
    for min_emp, pts in cfg.size_bands:
        if account.employees >= min_emp:
            size_pts = pts
    size = FitPart("Size", min(size_pts, cfg.size_max), cfg.size_max,
                   f"{account.employees:,} employees" if account.employees else "Employee count unknown")

    # Technologies from your accounts file, plus any named in relevant job posts.
    found: Dict[str, str] = {}
    for t in account.tech:
        if t in cfg.tech_fit:
            found.setdefault(t, "your accounts file")
    for e in evidence:
        for t in e.tech:
            found.setdefault(t, "job posts" if e.source.startswith("job board") else e.source)
    tech_pts = min(cfg.tech_max, len(found) * cfg.tech_points_per_match)
    if found:
        by_source: Dict[str, List[str]] = {}
        for t, src in found.items():
            by_source.setdefault(src, []).append(t)
        reason = "; ".join(f"{', '.join(ts)} ({src})" for src, ts in by_source.items())
    else:
        reason = "No fit technologies found yet"
    tech = FitPart("Tech fit", tech_pts, cfg.tech_max, reason)

    reg = cfg.region_points.get(account.region.strip().lower())
    region = FitPart("Region", min(reg or 0, cfg.region_max), cfg.region_max,
                     f"{account.region or 'No region'}" + ("" if reg is not None else " (not in your region list)"))
    return FitResult([industry, size, tech, region])


# ---------- timing ----------

def decay(weight: float, age_days: float, half_life_days: float) -> float:
    """weight x 0.5 ^ (age / half-life): worth half after one half-life, a quarter after two."""
    return weight * 0.5 ** (max(age_days, 0) / half_life_days)


def timing(evidence: List[Evidence], cfg: Config, today: date):
    items: List[TimingItem] = []
    for e in evidence:
        sig = cfg.signals.get(e.type)
        if not sig:
            items.append(TimingItem(e, e.type, 0, 0, None, 0.0, False, "signal type not in your config, ignored"))
            continue
        when = e.published_at or e.fetched_at
        age = (today - when).days
        note = "" if e.published_at else "no publish date; aged from when it was collected"
        if age > sig.max_age_days:
            items.append(TimingItem(e, sig.label, sig.weight, sig.half_life_days, age, 0.0, False,
                                    f"older than {sig.max_age_days} days, ignored"))
            continue
        items.append(TimingItem(e, sig.label, sig.weight, sig.half_life_days, max(age, 0),
                                decay(sig.weight, age, sig.half_life_days), False, note))

    # Count only the strongest item of each type, so ten similar job posts don't outweigh three different signals.
    best: Dict[str, TimingItem] = {}
    for t in items:
        if t.contribution > 0 and (t.evidence.type not in best or t.contribution > best[t.evidence.type].contribution):
            best[t.evidence.type] = t
    for t in best.values():
        t.counted = True
    for t in items:
        if not t.counted and t.contribution > 0:
            t.note = "a stronger item of the same type is counted instead"
    total = min(100.0, sum(t.contribution for t in best.values()))
    return items, total


# ---------- priority ----------

def bucket(fit_score: float, timing_score: float, cfg: Config) -> str:
    good_fit, now = fit_score >= cfg.fit_min, timing_score >= cfg.timing_min
    if good_fit and now:
        return ACT_NOW
    if good_fit:
        return WATCH
    if now:
        return OPPORTUNISTIC
    return DEPRIORITISE


def score_account(account: Account, evidence: List[Evidence], cfg: Config, today: date) -> Ranked:
    f = fit(account, evidence, cfg)
    items, t = timing(evidence, cfg, today)
    priority = cfg.fit_weight * f.score + cfg.timing_weight * t
    return Ranked(account, f, items, t, priority, bucket(f.score, t, cfg))


def rank(accounts: List[Account], evidence: List[Evidence], cfg: Config, today: date) -> List[Ranked]:
    by_acc: Dict[str, List[Evidence]] = {}
    for e in evidence:
        by_acc.setdefault(e.account_id, []).append(e)
    ranked = [score_account(a, by_acc.get(a.id, []), cfg, today) for a in accounts]
    ranked.sort(key=lambda r: (BUCKETS.index(r.bucket), -r.priority, r.account.name))
    for i, r in enumerate(ranked, start=1):
        r.rank = i
    return ranked

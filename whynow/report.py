"""Show the ranking: in the terminal, as CSV for a CRM or sheet, as Markdown, and as an HTML page."""
import csv
import html
import shutil
from collections import Counter
from datetime import date
from pathlib import Path
from typing import List, Optional

from . import __version__
from .config import Config
from .models import INFERRED, Ranked, TimingItem
from .scoring import ACTIONS, BUCKETS


def age_text(days: Optional[int]) -> str:
    if days is None:
        return "date unknown"
    if days <= 0:
        return "today"
    return "1 day ago" if days == 1 else f"{days} days ago"


def why_now(r: Ranked) -> str:
    t = r.top
    if not t:
        return "No recent signals"
    more = len(r.counted) - 1
    extra = f" (+{more} more)" if more > 0 else ""
    return f"{t.evidence.claim}, {age_text(t.age_days)}{extra}"


def _cut(text: str, width: int) -> str:
    return text if len(text) <= width else text[: max(width - 1, 0)] + "\u2026"


# ---------- terminal ----------

def terminal_table(ranked: List[Ranked], limit: Optional[int] = None) -> str:
    width = max(shutil.get_terminal_size((120, 20)).columns, 90)
    rows = ranked[:limit] if limit else ranked
    name_w = min(max([len(r.account.name) for r in rows] + [7]), 28)
    fixed = 4 + name_w + 15 + 9 + 5 + 8 + 6
    why_w = max(width - fixed, 24)
    head = f"{'#':>3}  {'Account':<{name_w}}  {'Bucket':<13}  {'Priority':>8}  {'Fit':>3}  {'Timing':>6}  Why now"
    lines = [head, "-" * min(width, len(head) + why_w - 7)]
    for r in rows:
        lines.append(f"{r.rank:>3}  {_cut(r.account.name, name_w):<{name_w}}  {r.bucket:<13}  {r.priority:>8.0f}  "
                     f"{r.fit.score:>3.0f}  {r.timing:>6.0f}  {_cut(why_now(r), why_w)}")
    counts = Counter(r.bucket for r in ranked)
    lines.append("")
    lines.append("   ".join(f"{b}: {counts.get(b, 0)}" for b in BUCKETS))
    return "\n".join(lines)


def explain(r: Ranked, cfg: Config, today: date) -> str:
    """Everything behind one account's score, in plain text."""
    a = r.account
    out = [f"{a.name}" + (f"  ({a.domain})" if a.domain else ""),
           f"{r.bucket}: {ACTIONS[r.bucket]}", ""]
    out.append(f"Priority {r.priority:.0f} = {cfg.fit_weight:g} x fit {r.fit.score:.0f} + {cfg.timing_weight:g} x timing {r.timing:.0f}")
    out.append("")
    out.append(f"Fit: {r.fit.score:.0f} of 100")
    for p in r.fit.parts:
        out.append(f"  {p.factor:<9} {p.points:>3.0f} of {p.max_points:<3.0f} {p.reason}")
    out.append("")
    out.append(f"Timing: {r.timing:.0f} of 100 (as of {today.isoformat()})")
    if not r.timing_items:
        out.append("  No evidence yet. Run 'whynow collect', or add what you know with 'whynow evidence'.")
    for i, t in enumerate(sorted(r.timing_items, key=lambda t: (not t.counted, -t.contribution)), start=1):
        e = t.evidence
        mark = "+" if t.counted else " "
        when = e.published_at.isoformat() if e.published_at else "no date"
        conf = " [inferred]" if e.confidence == INFERRED else ""
        out.append(f" {mark}{t.contribution:>5.1f}  {e.claim}{conf}")
        out.append(f"         {t.label} | {e.source} | {when} ({age_text(t.age_days)})"
                   + (f" | weight {t.weight:g}, half-life {t.half_life_days:g} days" if t.weight else ""))
        if e.source_url:
            out.append(f"         {e.source_url}")
        if t.note:
            out.append(f"         note: {t.note}")
    out.append("")
    out.append("'+' marks the items that count towards timing.")
    return "\n".join(out)


# ---------- files ----------

def write_csv(ranked: List[Ranked], path: Path) -> None:
    with Path(path).open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["rank", "account", "domain", "bucket", "priority", "fit", "timing", "top_signal",
                    "top_evidence", "evidence_url", "evidence_age_days", "signals_counted", "next_step"])
        for r in ranked:
            t = r.top
            w.writerow([r.rank, r.account.name, r.account.domain, r.bucket, round(r.priority), round(r.fit.score),
                        round(r.timing), t.label if t else "", t.evidence.claim if t else "",
                        t.evidence.source_url if t else "", t.age_days if t and t.age_days is not None else "",
                        len(r.counted), ACTIONS[r.bucket]])


def write_markdown(ranked: List[Ranked], path: Path, today: date, demo: bool = False) -> None:
    lines = [f"# Account priorities, {today.isoformat()}", ""]
    if demo:
        lines += ["> Demo data: every company, job post and event here is fictional.", ""]
    lines += ["| # | Account | Bucket | Priority | Fit | Timing | Why now |", "|---|---|---|---|---|---|---|"]
    for r in ranked:
        t = r.top
        why = f"[{why_now(r)}]({t.evidence.source_url})" if t and t.evidence.source_url else why_now(r)
        lines.append(f"| {r.rank} | {r.account.name} | {r.bucket} | {r.priority:.0f} | {r.fit.score:.0f} | "
                     f"{r.timing:.0f} | {why} |")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------- HTML ----------

CSS = """
:root{--ink:#14213d;--muted:#5b6478;--rule:#dcdfe5;--green:#0f6b4f;--paper:#fff;--soft:#f4f6f8}
*{box-sizing:border-box}
body{margin:0;font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--ink);background:var(--paper)}
main{max-width:1080px;margin:0 auto;padding:40px 24px 64px}
h1{font-size:28px;line-height:1.2;margin:0 0 6px}
h2{font-size:19px;margin:40px 0 12px}
.meta{color:var(--muted);margin:0 0 24px}
.demo{border-left:3px solid var(--green);background:#eef5f2;padding:10px 14px;margin:0 0 24px}
.tally{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border-top:2px solid var(--ink);border-bottom:1px solid var(--rule);margin-bottom:28px}
.tally div{padding:12px 14px 14px;border-right:1px solid var(--rule)}
.tally div:last-child{border-right:0}
.tally b{display:block;font-size:28px;line-height:1.1;font-variant-numeric:tabular-nums}
.tally span{color:var(--muted);font-size:13px}
table{width:100%;border-collapse:collapse}
th,td{text-align:left;padding:9px 10px;border-bottom:1px solid var(--rule);vertical-align:top}
th{font-size:13px;color:var(--muted);font-weight:600;border-bottom:1px solid var(--ink)}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
a{color:var(--green)}
.b{display:inline-block;font-size:12.5px;font-weight:600;padding:1px 8px;border-radius:3px;white-space:nowrap}
.b-act{background:var(--green);color:#fff}
.b-watch{background:#e3e8f2;color:var(--ink)}
.b-opp{background:#fbecd6;color:#7a4a05}
.b-dep{background:var(--soft);color:var(--muted)}
.wrap{overflow-x:auto}
details{border-top:1px solid var(--rule);padding:14px 0}
details:last-of-type{border-bottom:1px solid var(--rule)}
summary{cursor:pointer;display:flex;gap:12px;align-items:baseline;flex-wrap:wrap}
summary strong{font-size:16px}
summary .why{color:var(--muted);flex-basis:100%}
.card{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.6fr);gap:24px;margin-top:14px}
.card h3{font-size:14px;margin:0 0 6px}
.math{color:var(--muted);font-size:13.5px;margin:10px 0 0}
.off{color:var(--muted)}
.tag{font-size:12px;color:#7a4a05}
td.d{white-space:nowrap}
.sm{display:none}
footer{color:var(--muted);font-size:13px;margin-top:40px}
:focus-visible{outline:2px solid var(--green);outline-offset:2px}
@media (max-width:760px){main{padding:28px 16px 48px}h1{font-size:23px}.card{grid-template-columns:minmax(0,1fr)}.tally{grid-template-columns:repeat(2,minmax(0,1fr))}.tally div:nth-child(2){border-right:0}.tally div:nth-child(-n+2){border-bottom:1px solid var(--rule)}.tally b{font-size:22px}.hide-sm{display:none}.sm{display:block;margin-top:4px;font-size:13.5px}.sm .b{margin-right:6px}}
"""

CHIP = {"Act now": "b-act", "Watch": "b-watch", "Opportunistic": "b-opp", "Deprioritise": "b-dep"}


def _e(x) -> str:
    return html.escape(str(x), quote=True)


def _link(text: str, url: str) -> str:
    if url and url.startswith(("http://", "https://")):
        return f'<a href="{_e(url)}" target="_blank" rel="noopener">{_e(text)}</a>'
    return _e(text)


def _evidence_rows(items: List[TimingItem]) -> str:
    rows = []
    for t in sorted(items, key=lambda t: (not t.counted, -t.contribution)):
        e = t.evidence
        cls = "" if t.counted else ' class="off"'
        inferred = ' <span class="tag">inferred</span>' if e.confidence == INFERRED else ""
        when = e.published_at.isoformat() if e.published_at else "no date"
        note = f"<br><small>{_e(t.note)}</small>" if t.note else ""
        rows.append(f"<tr{cls}><td>{_link(e.claim, e.source_url)}{inferred}<br><small>{_e(t.label)} \u00b7 {_e(e.source)}</small>{note}</td>"
                    f'<td class="d">{_e(when)}<br><small>{_e(age_text(t.age_days))}</small></td>'
                    f'<td class="n">{t.contribution:.1f}</td></tr>')
    return "".join(rows)


def write_html(ranked: List[Ranked], path: Path, cfg: Config, today: date, demo: bool = False) -> None:
    counts = Counter(r.bucket for r in ranked)
    tally = "".join(f"<div><b>{counts.get(b, 0)}</b><span>{_e(b)}</span></div>" for b in BUCKETS)
    rows = []
    for r in ranked:
        t = r.top
        why = _link(why_now(r), t.evidence.source_url) if t else _e(why_now(r))
        chip = f'<span class="b {CHIP[r.bucket]}">{_e(r.bucket)}</span>'
        rows.append(f'<tr><td class="n">{r.rank}</td><td><a href="#a-{_e(r.account.id)}">{_e(r.account.name)}</a>'
                    f'<div class="sm">{chip}{why}</div></td>'
                    f'<td class="hide-sm">{chip}</td>'
                    f'<td class="n">{r.priority:.0f}</td><td class="n hide-sm">{r.fit.score:.0f}</td>'
                    f'<td class="n hide-sm">{r.timing:.0f}</td><td class="hide-sm">{why}</td></tr>')
    cards = []
    for r in ranked:
        fit_rows = "".join(f'<tr><td>{_e(p.factor)}</td><td class="n">{p.points:.0f}/{p.max_points:.0f}</td><td>{_e(p.reason)}</td></tr>'
                           for p in r.fit.parts)
        ev = _evidence_rows(r.timing_items) or '<tr><td colspan="3" class="off">No evidence yet.</td></tr>'
        a = r.account
        sub = " \u00b7 ".join(x for x in (a.domain, a.industry, a.region) if x)
        cards.append(
            f'<details id="a-{_e(a.id)}"{" open" if r.rank <= 3 else ""}><summary><strong>{r.rank}. {_e(a.name)}</strong>'
            f'<span class="b {CHIP[r.bucket]}">{_e(r.bucket)}</span><span>Priority {r.priority:.0f}</span>'
            f'<span class="why">{_e(sub)}</span></summary>'
            f'<div class="card"><div><h3>Fit {r.fit.score:.0f} of 100</h3><div class="wrap"><table>{fit_rows}</table></div></div>'
            f'<div><h3>Timing {r.timing:.0f} of 100</h3><div class="wrap"><table><tr><th>Evidence</th><th>Date</th><th class="n">Points</th></tr>{ev}</table></div>'
            f'<p class="math">Priority {r.priority:.0f} = {cfg.fit_weight:g} \u00d7 fit {r.fit.score:.0f} + {cfg.timing_weight:g} \u00d7 timing {r.timing:.0f}. '
            f'{_e(ACTIONS[r.bucket])}.</p></div></div></details>')
    seller = f" for {_e(cfg.seller_name)}" if cfg.seller_name else ""
    demo_note = ('<p class="demo">Demo data. Every company, job post and event on this page is fictional, '
                 'and the links point to example.com.</p>' if demo else "")
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Account priorities, {today.isoformat()}</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Crect width='16' height='16' rx='3' fill='%230f6b4f'/%3E%3C/svg%3E">
<style>{CSS}</style></head><body><main>
<h1>Account priorities{seller}</h1>
<p class="meta">Scored on {today.isoformat()} \u00b7 {len(ranked)} accounts \u00b7 Act now = fit at least {cfg.fit_min:g} and timing at least {cfg.timing_min:g}</p>
{demo_note}
<div class="tally">{tally}</div>
<div class="wrap"><table><tr><th class="n">#</th><th>Account</th><th class="hide-sm">Bucket</th><th class="n">Priority</th><th class="n hide-sm">Fit</th><th class="n hide-sm">Timing</th><th class="hide-sm">Why now</th></tr>{''.join(rows)}</table></div>
<h2>Why each account ranks where it does</h2>
{''.join(cards)}
<footer>Made with <a href="https://github.com/Madangk/whynow">whynow</a> {__version__}. Points decay with age: weight \u00d7 0.5^(age \u00f7 half-life). Only the strongest item of each signal type counts.</footer>
</main></body></html>
"""
    Path(path).write_text(page, encoding="utf-8")

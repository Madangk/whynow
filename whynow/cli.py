"""The whynow command line.

  whynow init                    create whynow.toml and starter CSVs in this folder
  whynow import accounts.csv     load your target accounts
  whynow collect                 fetch job-board, blog, changelog and GitHub signals (cached; --offline uses the cache only)
  whynow evidence evidence.csv   add evidence you found yourself
  whynow rank                    rank accounts; --out writes CSV, Markdown and HTML
  whynow show "Account name"     explain one account's score
  whynow demo                    run everything on fictional data, no internet or keys needed
"""
import argparse
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path
from typing import List, Optional

from . import __version__, report
from .config import TEMPLATE, Config, ConfigError, load
from .importer import ImportError_, read_accounts
from .scoring import rank
from .signals import FEED_SOURCES, GITHUB_SOURCE, feed_evidence, github_evidence, job_evidence
from .sources.feeds import get_feed
from .sources.github import RateLimited, get_repos
from .sources.jobs import SourceError, get_jobs
from .sources.manual import EvidenceFileError, read_evidence
from .store import Store

DEMO_DIR = Path(__file__).parent / "demo"

ACCOUNTS_TEMPLATE = ("name,domain,industry,employees,region,tech,careers_url,blog_rss,changelog_rss,github_org,notes\n"
                     "Example Co,example.com,SaaS,450,India,postgres;kafka,https://jobs.lever.co/exampleco,https://example.com/blog/rss.xml,,exampleco,\n")
EVIDENCE_TEMPLATE = ("account,type,claim,source_url,published_at,confidence,snippet\n"
                     "Example Co,launch.product,Launched a public API for partners,https://example.com/changelog,2026-12-01,confirmed,\n")


class UserError(Exception):
    pass


def _today(cfg: Config, override: Optional[str]) -> date:
    if override:
        try:
            return date.fromisoformat(override)
        except ValueError:
            raise UserError(f"--as-of must be a date like 2026-12-22, got '{override}'")
    return cfg.today()


# ---------- commands ----------

def cmd_init(args) -> int:
    folder = Path(args.dir)
    folder.mkdir(parents=True, exist_ok=True)
    made = []
    for name, content in (("whynow.toml", TEMPLATE.read_text(encoding="utf-8")),
                          ("accounts.csv", ACCOUNTS_TEMPLATE), ("evidence.csv", EVIDENCE_TEMPLATE)):
        p = folder / name
        if p.exists():
            print(f"  kept     {p} (already there)")
        else:
            p.write_text(content, encoding="utf-8")
            made.append(p)
            print(f"  created  {p}")
    print("\nNext: edit whynow.toml to describe your ICP, put your accounts in accounts.csv, then run\n"
          "  whynow import accounts.csv\n  whynow collect\n  whynow rank")
    return 0


def do_import(store: Store, path, replace: bool) -> int:
    accounts, warnings = read_accounts(path)
    for w in warnings:
        print(f"  warning: {w}")
    n = store.upsert_accounts(accounts, replace=replace)
    with_board = sum(1 for a in accounts if a.job_board and a.job_board_token)
    with_feed = sum(1 for a in accounts if a.blog_rss or a.changelog_rss)
    with_github = sum(1 for a in accounts if a.github_org)
    print(f"Imported {n} accounts ({with_board} with a job board, {with_feed} with a blog or changelog feed, "
          f"{with_github} with a GitHub organisation).")
    return n


def do_collect(store: Store, cfg: Config, cache: Path, offline: bool, today: date, quiet: bool = False) -> int:
    """Refresh evidence from every source an account has: job board, blog feed, changelog feed, GitHub."""
    accounts = store.accounts()
    counts = {"job board": 0, "company blog": 0, "changelog": 0, GITHUB_SOURCE: 0}
    checked = failed = 0
    github_limited = False
    problems = []
    for a in accounts:
        found = []
        if a.job_board and a.job_board_token:
            checked += 1
            try:
                jobs = get_jobs(a.job_board, a.job_board_token, cache_dir=cache, offline=offline)
                items = job_evidence(a, jobs, cfg, today)
                store.replace_evidence(a.id, "job board", items)
                counts["job board"] += len(items)
                found.append(f"{len(jobs)} open roles, {len(items)} relevant")
            except SourceError as e:
                failed += 1
                problems.append(f"{a.name}: {e}")
        for field, (source, kind) in FEED_SOURCES.items():
            url = getattr(a, field)
            if not url:
                continue
            checked += 1
            try:
                posts = get_feed(url, cache_dir=cache, offline=offline)
                items = feed_evidence(a, posts, field, cfg, today)
                store.replace_evidence(a.id, source, items)
                counts[source] += len(items)
                found.append(f"{len(items)} of {len(posts)} {kind.lower()}s relevant")
            except SourceError as e:
                failed += 1
                problems.append(f"{a.name}: {e}")
        if a.github_org:
            checked += 1
            if github_limited:
                failed += 1
            else:
                try:
                    repos = get_repos(a.github_org, cache_dir=cache, offline=offline)
                    items = github_evidence(a, repos, cfg, today)
                    store.replace_evidence(a.id, GITHUB_SOURCE, items)
                    counts[GITHUB_SOURCE] += len(items)
                    found.append(f"{len(items)} of {len(repos)} public repos relevant")
                except RateLimited as e:
                    github_limited = True  # stop asking GitHub until the hour is up
                    failed += 1
                    problems.append(f"GitHub for {a.name} and later accounts: {e}")
                except SourceError as e:
                    failed += 1
                    problems.append(f"{a.name}: {e}")
        if found and not quiet:
            print(f"  {a.name:<30} " + "; ".join(found))
    for p in problems:
        print(f"  could not check {p}")
    total = sum(counts.values())
    print(f"Collected {total} signals ({counts['job board']} hiring, {counts['company blog']} blog, "
          f"{counts['changelog']} changelog, {counts[GITHUB_SOURCE]} GitHub) from {checked - failed} of {checked} sources.")
    return total


def do_evidence(store: Store, cfg: Config, path, today: date) -> int:
    items, problems = read_evidence(path, store.find_account, cfg.signals, today)
    for p in problems:
        print(f"  skipped {p}")
    n = store.add_evidence(items)
    print(f"Added {n} evidence items ({len(items) - n} already there).")
    return n


def do_rank(store: Store, cfg: Config, today: date):
    return rank(store.accounts(), store.evidence(), cfg, today)


def write_outputs(ranked, out: Path, cfg: Config, today: date, demo: bool = False) -> List[Path]:
    out.mkdir(parents=True, exist_ok=True)
    paths = [out / "ranked.csv", out / "ranked.md", out / "report.html"]
    report.write_csv(ranked, paths[0])
    report.write_markdown(ranked, paths[1], today, demo)
    report.write_html(ranked, paths[2], cfg, today, demo)
    return paths


def cmd_import(args) -> int:
    with Store(args.db) as store:
        do_import(store, args.file, args.replace)
    return 0


def cmd_collect(args) -> int:
    cfg = load(args.config)
    with Store(args.db) as store:
        if not store.accounts():
            raise UserError("no accounts yet. Run 'whynow import accounts.csv' first.")
        do_collect(store, cfg, Path(args.cache), args.offline, _today(cfg, None))
    return 0


def cmd_evidence(args) -> int:
    cfg = load(args.config)
    with Store(args.db) as store:
        do_evidence(store, cfg, args.file, _today(cfg, None))
    return 0


def cmd_rank(args) -> int:
    cfg = load(args.config)
    today = _today(cfg, args.as_of)
    with Store(args.db) as store:
        ranked = do_rank(store, cfg, today)
    if not ranked:
        raise UserError("no accounts yet. Run 'whynow import accounts.csv' first.")
    if args.bucket:
        ranked = [r for r in ranked if r.bucket.lower() == args.bucket.lower()]
    print(report.terminal_table(ranked, args.top))
    if args.out:
        paths = write_outputs(ranked, Path(args.out), cfg, today)
        print("\nWrote " + ", ".join(str(p) for p in paths))
    return 0


def cmd_show(args) -> int:
    cfg = load(args.config)
    today = _today(cfg, args.as_of)
    with Store(args.db) as store:
        acc = store.find_account(args.account)
        if not acc:
            raise UserError(f"no single account matches '{args.account}'. Try the full name.")
        ranked = do_rank(store, cfg, today)
    r = next(x for x in ranked if x.account.id == acc.id)
    print(f"#{r.rank} of {len(ranked)}  " + report.explain(r, cfg, today))
    return 0


def cmd_demo(args) -> int:
    cfg = load(DEMO_DIR / "whynow.toml")
    today = cfg.today()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    db = out / "demo.db"
    if db.exists():
        db.unlink()
    print(f"whynow {__version__} demo. Seller: {cfg.seller_name}. Fictional accounts, scored as of {today}.\n")
    with Store(db) as store:
        do_import(store, DEMO_DIR / "accounts.csv", replace=True)
        do_collect(store, cfg, DEMO_DIR / "cache", offline=True, today=today, quiet=True)
        do_evidence(store, cfg, DEMO_DIR / "evidence.csv", today)
        ranked = do_rank(store, cfg, today)
    print()
    print(report.terminal_table(ranked, args.top))
    paths = write_outputs(ranked, out, cfg, today, demo=True)
    shutil.copy(DEMO_DIR / "whynow.toml", out / "whynow.toml")
    print(f"\nOpen {paths[2]} to see the evidence behind every score.")
    print(f"Explain one account: whynow show \"Harbourline\" --db {db} --config {out / 'whynow.toml'}")
    return 0


# ---------- entry point ----------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="whynow", description="Rank target accounts by fit and timing, with the evidence for each.")
    p.add_argument("--version", action="version", version=f"whynow {__version__}")
    sub = p.add_subparsers(dest="command", required=True, metavar="command")

    def common(sp, config=True):
        sp.add_argument("--db", default="whynow.db", help="database file (default: whynow.db)")
        if config:
            sp.add_argument("--config", default="whynow.toml", help="config file (default: whynow.toml)")

    sp = sub.add_parser("init", help="create whynow.toml and starter CSV files")
    sp.add_argument("--dir", default=".", help="folder to create them in")
    sp.set_defaults(func=cmd_init)

    sp = sub.add_parser("import", help="load target accounts from a CSV")
    sp.add_argument("file")
    sp.add_argument("--replace", action="store_true", help="remove accounts not in this file")
    common(sp, config=False)
    sp.set_defaults(func=cmd_import)

    sp = sub.add_parser("collect", help="fetch job-board, blog, changelog and GitHub signals")
    sp.add_argument("--cache", default=".whynow-cache", help="folder for saved responses")
    sp.add_argument("--offline", action="store_true", help="use saved responses only")
    common(sp)
    sp.set_defaults(func=cmd_collect)

    sp = sub.add_parser("evidence", help="add evidence you found yourself, from a CSV")
    sp.add_argument("file")
    common(sp)
    sp.set_defaults(func=cmd_evidence)

    sp = sub.add_parser("rank", help="rank accounts and show why")
    sp.add_argument("--out", help="folder to write ranked.csv, ranked.md and report.html")
    sp.add_argument("--top", type=int, help="show only the first N")
    sp.add_argument("--bucket", help="show one bucket, e.g. 'Act now'")
    sp.add_argument("--as-of", help="score as of this date (YYYY-MM-DD)")
    common(sp)
    sp.set_defaults(func=cmd_rank)

    sp = sub.add_parser("show", help="explain one account's score")
    sp.add_argument("account")
    sp.add_argument("--as-of", help="score as of this date (YYYY-MM-DD)")
    common(sp)
    sp.set_defaults(func=cmd_show)

    sp = sub.add_parser("demo", help="run on fictional data, offline")
    sp.add_argument("--out", default="whynow-demo", help="folder for the demo output (default: whynow-demo)")
    sp.add_argument("--top", type=int, default=None, help="show only the first N")
    sp.set_defaults(func=cmd_demo)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (UserError, ConfigError, ImportError_, EvidenceFileError) as e:
        print(f"whynow: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

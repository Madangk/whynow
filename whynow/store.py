"""SQLite storage: one file holds your accounts and the evidence collected about them."""
import json
import sqlite3
from datetime import date
from pathlib import Path
from typing import Iterable, List, Optional

from .models import Account, Evidence

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    domain TEXT, industry TEXT, employees INTEGER, region TEXT, tech TEXT,
    job_board TEXT, job_board_token TEXT, blog_rss TEXT, changelog_rss TEXT, github_org TEXT, notes TEXT
);
CREATE TABLE IF NOT EXISTS evidence (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    type TEXT NOT NULL,
    claim TEXT NOT NULL,
    source TEXT NOT NULL,
    source_url TEXT NOT NULL,
    published_at TEXT,
    fetched_at TEXT NOT NULL,
    confidence TEXT NOT NULL,
    snippet TEXT,
    tech TEXT,
    UNIQUE (account_id, type, source_url, claim)
);
CREATE INDEX IF NOT EXISTS evidence_account ON evidence(account_id);
"""


def _d(value: Optional[str]) -> Optional[date]:
    return date.fromisoformat(value) if value else None


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.db = sqlite3.connect(self.path)
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.db.commit()
        self.close()

    # ---------- accounts ----------

    def upsert_accounts(self, accounts: Iterable[Account], replace: bool = False) -> int:
        if replace:
            self.db.execute("DELETE FROM accounts")
        n = 0
        for a in accounts:
            self.db.execute(
                """INSERT INTO accounts (id, name, domain, industry, employees, region, tech, job_board,
                       job_board_token, blog_rss, changelog_rss, github_org, notes)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(id) DO UPDATE SET name=excluded.name, domain=excluded.domain,
                       industry=excluded.industry, employees=excluded.employees, region=excluded.region,
                       tech=excluded.tech, job_board=excluded.job_board, job_board_token=excluded.job_board_token,
                       blog_rss=excluded.blog_rss, changelog_rss=excluded.changelog_rss,
                       github_org=excluded.github_org, notes=excluded.notes""",
                (a.id, a.name, a.domain, a.industry, a.employees, a.region, json.dumps(a.tech), a.job_board,
                 a.job_board_token, a.blog_rss, a.changelog_rss, a.github_org, a.notes))
            n += 1
        self.db.commit()
        return n

    def accounts(self) -> List[Account]:
        rows = self.db.execute(
            "SELECT id, name, domain, industry, employees, region, tech, job_board, job_board_token, "
            "blog_rss, changelog_rss, github_org, notes FROM accounts ORDER BY name").fetchall()
        return [Account(r[0], r[1], r[2] or "", r[3] or "", r[4] or 0, r[5] or "", json.loads(r[6] or "[]"),
                        r[7] or "", r[8] or "", r[9] or "", r[10] or "", r[11] or "", r[12] or "") for r in rows]

    def find_account(self, text: str) -> Optional[Account]:
        """By id, exact name, or a unique part of a name (case-insensitive)."""
        t = text.strip().lower()
        accs = self.accounts()
        for a in accs:
            if a.id.lower() == t or a.name.lower() == t:
                return a
        partial = [a for a in accs if t in a.name.lower()]
        return partial[0] if len(partial) == 1 else None

    # ---------- evidence ----------

    def replace_evidence(self, account_id: str, source_prefix: str, items: Iterable[Evidence]) -> int:
        """Swap in a fresh set of evidence from one source (job posts close, so old ones are dropped)."""
        self.db.execute("DELETE FROM evidence WHERE account_id = ? AND substr(source, 1, ?) = ?",
                        (account_id, len(source_prefix), source_prefix))
        n = self.add_evidence(items, commit=False)
        self.db.commit()
        return n

    def add_evidence(self, items: Iterable[Evidence], commit: bool = True) -> int:
        n = 0
        for e in items:
            cur = self.db.execute(
                """INSERT OR IGNORE INTO evidence (account_id, type, claim, source, source_url, published_at,
                       fetched_at, confidence, snippet, tech) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (e.account_id, e.type, e.claim, e.source, e.source_url,
                 e.published_at.isoformat() if e.published_at else None, e.fetched_at.isoformat(),
                 e.confidence, e.snippet, json.dumps(e.tech)))
            n += cur.rowcount
        if commit:
            self.db.commit()
        return n

    def evidence(self, account_id: Optional[str] = None) -> List[Evidence]:
        q = ("SELECT account_id, type, claim, source, source_url, published_at, fetched_at, confidence, snippet, tech, id "
             "FROM evidence")
        args = ()
        if account_id:
            q += " WHERE account_id = ?"
            args = (account_id,)
        rows = self.db.execute(q + " ORDER BY id", args).fetchall()
        return [Evidence(r[0], r[1], r[2], r[3], r[4], _d(r[5]), _d(r[6]), r[7], r[8] or "",
                         json.loads(r[9] or "[]"), r[10]) for r in rows]

"""Read a CSV of target accounts. Column names are forgiving, so most CRM exports work as they are."""
import csv
import re
from pathlib import Path
from typing import Dict, List, Tuple

from .models import Account
from .sources.github import clean_org

ALIASES = {
    "name": ["name", "account", "account_name", "company", "company_name", "organization"],
    "id": ["account_id", "id", "crm_id"],
    "domain": ["domain", "website", "company_domain", "url"],
    "industry": ["industry", "vertical", "sector"],
    "employees": ["employees", "employee_count", "employee count", "headcount", "size", "number_of_employees"],
    "region": ["region", "geo", "territory", "country"],
    "tech": ["tech", "tech_stack", "technologies"],
    "job_board": ["job_board", "ats"],
    "job_board_token": ["job_board_token", "board_token", "ats_token"],
    "careers_url": ["careers_url", "careers", "jobs_url", "job_board_url"],
    "blog_rss": ["blog_rss", "blog_feed", "blog"],
    "changelog_rss": ["changelog_rss", "changelog_feed", "changelog", "newsroom_rss"],
    "github_org": ["github_org", "github", "github_url", "github_organisation", "github_organization"],
    "notes": ["notes", "note", "comments"],
}

BOARD_URLS = [
    ("greenhouse", re.compile(r"(?:job-)?boards(?:\.eu)?\.greenhouse\.io/(?:embed/job_board\?for=)?([A-Za-z0-9_-]+)")),
    ("lever", re.compile(r"jobs(?:\.eu)?\.lever\.co/([A-Za-z0-9_.-]+)")),
    ("ashby", re.compile(r"jobs\.ashbyhq\.com/([A-Za-z0-9_.%-]+)")),
]
BOARDS = {"greenhouse", "lever", "ashby"}


class ImportError_(Exception):
    pass


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def parse_careers_url(url: str) -> Tuple[str, str]:
    """'https://jobs.lever.co/acme' -> ('lever', 'acme'). Returns ('', '') if not recognised."""
    for board, pattern in BOARD_URLS:
        m = pattern.search(url or "")
        if m:
            return board, m.group(1)
    return "", ""


def clean_domain(value: str) -> str:
    v = (value or "").strip().lower()
    v = re.sub(r"^https?://", "", v)
    v = re.sub(r"^www\.", "", v)
    return v.split("/")[0]


def _key(header: str) -> str:
    """'Account Name', 'account-name' and 'account_name' all become 'account_name'."""
    return re.sub(r"[\s\-]+", "_", header.strip().lower())


def _column_map(headers: List[str]) -> Dict[str, str]:
    norm = {_key(h): h for h in headers if h}
    out = {}
    for field, names in ALIASES.items():
        for n in names:
            key = _key(n)
            if key in norm:
                out[field] = norm[key]
                break
    return out


def read_accounts(path) -> Tuple[List[Account], List[str]]:
    """Return the accounts and a list of warnings for rows that needed attention."""
    path = Path(path)
    if not path.exists():
        raise ImportError_(f"no file at {path}")
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        cols = _column_map(reader.fieldnames or [])
        if "name" not in cols:
            raise ImportError_(f"{path.name} needs a column with the company name (for example 'name' or 'account')")
        rows = list(reader)

    accounts, warnings, seen = [], [], set()
    for line, r in enumerate(rows, start=2):
        get = lambda f: (r.get(cols[f]) or "").strip() if f in cols else ""
        name = get("name")
        if not name:
            warnings.append(f"row {line}: no company name, skipped")
            continue
        acc_id = get("id") or slug(name)
        if acc_id in seen:
            warnings.append(f"row {line}: '{name}' appears twice, kept the first")
            continue
        seen.add(acc_id)

        employees = 0
        raw_emp = get("employees").replace(",", "")
        if raw_emp:
            try:
                employees = int(float(raw_emp))
            except ValueError:
                warnings.append(f"row {line}: employees '{raw_emp}' is not a number, used 0")

        board, token = get("job_board").lower(), get("job_board_token")
        if board and board not in BOARDS:
            warnings.append(f"row {line}: job board '{board}' is not supported (use greenhouse, lever or ashby)")
            board, token = "", ""
        if not (board and token) and get("careers_url"):
            board, token = parse_careers_url(get("careers_url"))
            if not board:
                warnings.append(f"row {line}: careers URL for '{name}' is not a Greenhouse, Lever or Ashby board")

        github = clean_org(get("github_org"))
        if get("github_org") and not github:
            warnings.append(f"row {line}: '{get('github_org')}' is not a GitHub organisation name or URL, skipped")

        accounts.append(Account(
            id=acc_id, name=name, domain=clean_domain(get("domain")), industry=get("industry"),
            employees=employees, region=get("region"),
            tech=[t.strip().lower() for t in re.split(r"[;|,]", get("tech")) if t.strip()],
            job_board=board, job_board_token=token, blog_rss=get("blog_rss"), changelog_rss=get("changelog_rss"),
            github_org=github, notes=get("notes")))
    return accounts, warnings

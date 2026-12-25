"""Write the demo data in whynow/demo/. Every company, role and event here is fictional.

Run from the repo root:  python scripts/make_demo.py
"""
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from whynow.sources.feeds import cache_path as feed_cache_path  # noqa: E402
DEMO = ROOT / "whynow" / "demo"
AS_OF = "2026-12-22"

# name, domain, industry, employees, region, tech (from the rep's file), board, token
ACCOUNTS = [
    ("Quillon Cloud", "quillon.example", "SaaS", 1600, "North America", "databricks;dbt", "greenhouse", "quilloncloud"),
    ("Cobalt Pay", "cobaltpay.example", "Fintech", 1400, "India", "snowflake", "greenhouse", "cobaltpay"),
    ("Verity Mutual", "veritymutual.example", "BFSI", 3400, "North America", "redshift", "greenhouse", "veritymutual"),
    ("Atlas Remit", "atlasremit.example", "Fintech", 220, "Middle East", "postgres", "lever", "atlasremit"),
    ("Harbourline Logistics", "harbourline.example", "Logistics", 600, "North America", "", "ashby", "harbourline"),
    ("Quarry Retail Group", "quarryretail.example", "E-commerce", 5200, "India", "bigquery", "ashby", "quarryretail"),
    ("Tessellate Games", "tessellate.example", "Gaming", 450, "Southeast Asia", "", "greenhouse", "tessellategames"),
    ("Fernvale Insurance", "fernvale.example", "BFSI", 2300, "Southeast Asia", "postgres", "", ""),
    ("Saffron Ledger", "saffronledger.example", "BFSI", 900, "India", "", "lever", "saffronledger"),
    ("Brightwire Telecom", "brightwire.example", "Telecom", 8000, "Middle East", "spark;kafka", "lever", "brightwire"),
    ("Sable Systems", "sable.example", "SaaS", 700, "India", "postgres;kafka", "", ""),
    ("Corvid Security", "corvid.example", "SaaS", 300, "North America", "clickhouse", "ashby", "corvid"),
    ("Ember Games", "embergames.example", "Gaming", 1100, "Southeast Asia", "bigquery", "ashby", "embergames"),
    ("Lumina Learning", "lumina.example", "Education", 350, "North America", "postgres", "lever", "luminalearning"),
    ("Pallas Health", "pallashealth.example", "Healthcare", 1200, "Europe", "snowflake", "greenhouse", "pallashealth"),
    ("Monsoon Mobility", "monsoon.example", "Mobility", 2500, "India", "kafka", "greenhouse", "monsoonmobility"),
    ("Glasshouse Analytics", "glasshouse.example", "SaaS", 120, "Europe", "dbt", "lever", "glasshouse"),
    ("Redline Motors", "redline.example", "Manufacturing", 9000, "Europe", "spark", "greenhouse", "redlinemotors"),
    ("Nimbus Grocers", "nimbusgrocers.example", "Retail", 1800, "Southeast Asia", "", "", ""),
    ("Pebble Pay", "pebblepay.example", "Fintech", 40, "India", "", "", ""),
    ("Wren Freight", "wrenfreight.example", "Logistics", 80, "ANZ", "", "ashby", "wrenfreight"),
    ("Orchard Media", "orchardmedia.example", "Media", 150, "Europe", "", "", ""),
    ("Tidal Energy Co", "tidalenergy.example", "Energy", 4000, "Europe", "", "", ""),
    ("Juniper Clinics", "juniperclinics.example", "Healthcare", 60, "India", "", "", ""),
    ("Coral Bay Hotels", "coralbay.example", "Hospitality", 3000, "Southeast Asia", "", "", ""),
]

# token -> list of (title, department, location, posted date, description)
JOBS = {
    "quilloncloud": [
        ("VP Data", "Data", "Remote, US", "2026-12-21", "Lead data platform, analytics and data science. Our stack: Databricks, dbt, Kafka."),
        ("Data Platform Engineer", "Engineering", "Seattle", "2026-12-16", "Build streaming ingestion with Kafka and batch models in dbt on Databricks."),
        ("Site Reliability Engineer", "Engineering", "Remote, US", "2026-12-10", "Own uptime for customer-facing services."),
        ("Enterprise Account Executive", "Sales", "New York", "2026-12-12", "Sell to large accounts."),
    ],
    "cobaltpay": [
        ("Head of Data Platform", "Data", "Bengaluru", "2026-12-18", "Own the data platform roadmap as transaction volume grows 3x."),
        ("Data Engineer", "Data", "Bengaluru", "2026-12-09", "Build real-time fraud features on Kafka and model them in Snowflake."),
        ("Backend Engineer, Payments", "Engineering", "Bengaluru", "2026-12-14", "Payments APIs in Go."),
    ],
    "veritymutual": [
        ("Data Engineering Manager", "Technology", "Chicago", "2026-12-20", "Lead a team of six data engineers through a warehouse modernisation."),
        ("Analytics Engineer", "Technology", "Chicago", "2026-12-01", "Model claims data in dbt on Redshift."),
        ("Claims Adjuster", "Operations", "Dallas", "2026-11-28", "Handle property claims."),
    ],
    "atlasremit": [
        ("Head of Analytics", "Data", "Dubai", "2026-12-11", "Build the analytics function from scratch."),
        ("Data Engineer", "Data", "Dubai", "2026-12-04", "Pipelines in Airflow from our Postgres ledger."),
        ("Compliance Officer", "Legal", "Dubai", "2026-12-02", "AML and KYC operations."),
    ],
    "harbourline": [
        ("Senior Data Engineer, Real-time Pipelines", "Data", "Chicago", "2026-12-13",
         "Help us move shipment tracking off nightly batch jobs. You will build streaming pipelines on Kafka and orchestrate them with Airflow."),
        ("Account Executive, Mid-Market", "Sales", "Remote, US", "2026-12-02", "Sell our freight platform to shippers."),
        ("Warehouse Operations Lead", "Operations", "Memphis", "2026-11-20", "Run a 40-person warehouse shift."),
    ],
    "quarryretail": [
        ("Analytics Engineer", "Data", "Mumbai", "2026-12-10", "Own dbt models for orders and inventory in BigQuery."),
        ("Store Manager", "Retail", "Pune", "2026-12-05", "Run a flagship store."),
    ],
    "tessellategames": [
        ("Data Engineer, Player Telemetry", "Engineering", "Singapore", "2026-12-05", "Process gameplay events with Spark into ClickHouse."),
        ("ML Engineer, Matchmaking", "Engineering", "Singapore", "2026-12-15", "Improve matchmaking models."),
        ("Game Designer", "Studio", "Singapore", "2026-12-01", "Design live events."),
    ],
    "saffronledger": [
        ("Platform Engineer", "Engineering", "Bengaluru", "2026-11-30", "Kubernetes and Postgres operations."),
        ("Relationship Manager", "Sales", "Chennai", "2026-12-09", "Manage SME lending clients."),
    ],
    "brightwire": [
        ("Director of Data Engineering", "Technology", "Riyadh", "2026-10-05", "Lead data engineering for network analytics."),
        ("Data Architect", "Technology", "Riyadh", "2026-08-30", "Design the network data lake."),
    ],
    "corvid": [
        ("Detection Engineer", "Security", "Remote, US", "2026-12-08", "Write detections for our threat platform."),
        ("Product Designer", "Design", "Austin", "2026-12-03", "Design the analyst console."),
    ],
    "embergames": [
        ("Senior Data Engineer", "Engineering", "Kuala Lumpur", "2026-09-01", "Own the events pipeline into BigQuery."),
        ("Community Manager", "Marketing", "Kuala Lumpur", "2026-12-10", "Run our Discord."),
    ],
    "luminalearning": [
        ("Head of Data", "Data", "Toronto", "2026-12-16", "Start the data team."),
        ("ML Engineer", "Data", "Toronto", "2026-12-11", "Build recommendations for learners."),
    ],
    "pallashealth": [
        ("Data Engineer", "Data", "Berlin", "2026-12-14", "Build clinical data pipelines into Snowflake."),
        ("Clinical Operations Manager", "Operations", "Berlin", "2026-12-02", "Run clinic operations."),
    ],
    "monsoonmobility": [
        ("Staff Data Engineer, Streaming", "Data", "Bengaluru", "2026-12-19", "Scale ride events on Kafka and Flink."),
        ("ML Engineer, Pricing", "Data", "Bengaluru", "2026-12-08", "Dynamic pricing models."),
        ("City Launch Manager", "Operations", "Hyderabad", "2026-12-01", "Launch new cities."),
    ],
    "glasshouse": [
        ("Senior Analytics Engineer", "Data", "London", "2026-12-17", "Own our dbt project."),
        ("Platform Engineer", "Engineering", "London", "2026-12-12", "Run our cloud infrastructure."),
    ],
    "redlinemotors": [
        ("Data Architect, Connected Vehicles", "Digital", "Munich", "2026-12-06", "Design vehicle telemetry pipelines on Spark and Databricks."),
        ("MLOps Engineer", "Digital", "Munich", "2026-12-13", "Deploy predictive maintenance models."),
        ("Production Planner", "Manufacturing", "Stuttgart", "2026-11-25", "Plan assembly line schedules."),
    ],
    "wrenfreight": [
        ("Software Engineer", "Engineering", "Sydney", "2026-12-07", "Build our booking app."),
    ],
}

# Blog and changelog feeds: token -> (field, format, [(title, date, summary)])
FEEDS = {
    "harbourline": [
        ("blog_rss", "atom", [
            ("How we cut dashboard latency by moving tracking data off nightly batch jobs", "2026-12-01",
             "Our shipment dashboards lagged by hours. Here is how we started moving to streaming with Kafka."),
            ("Meet the team: our Memphis warehouse", "2026-11-10", "A day on the floor with our operations crew."),
        ]),
        ("changelog_rss", "rss", [
            ("Bug fixes and performance improvements", "2026-12-10", "Smaller fixes across the app."),
            ("Introducing the Shipment Tracking API", "2026-11-17", "Customers can now pull live shipment status into their own systems."),
        ]),
    ],
    "quillon": [
        ("changelog_rss", "rss", [
            ("Announcing our Series D", "2026-11-30", "New funding to expand in Europe and Asia."),
        ]),
    ],
    "glasshouse": [
        ("blog_rss", "atom", [
            ("Migrating our warehouse to streaming: lessons so far", "2026-12-15", "What broke when we moved our dbt models closer to real time."),
            ("Five dashboards we deleted this year", "2026-11-02", "Less is more."),
        ]),
    ],
    "sable": [
        ("blog_rss", "rss", [
            ("Sable Systems appoints a new VP of Engineering", "2026-12-10", "A new leader for our platform and data teams."),
        ]),
    ],
    "orchardmedia": [
        ("blog_rss", "rss", [
            ("Our favourite reads of 2026", "2026-12-18", "The team's picks."),
        ]),
    ],
}

# Public GitHub organisations: domain key -> (org, [(repo name, created, description, language, topics, fork)])
GITHUB = {
    "tessellate": ("tessellate-games", [
        ("telemetry-sink", "2026-12-09", "Ship gameplay events from Spark jobs into ClickHouse for live dashboards", "Go",
         ["clickhouse", "spark", "telemetry"], False),
        ("ui-toolkit", "2026-12-18", "Our fork of an open-source UI toolkit", "C#", [], True),
        ("level-editor", "2026-06-02", "Tools for building levels", "C#", ["gamedev"], False),
    ]),
    "embergames": ("embergames", [
        ("bq-event-schemas", "2026-12-03", "Shared event schemas for our BigQuery pipeline", "Python", ["bigquery", "analytics"], False),
        ("discord-bot", "2026-11-20", "The bot that runs our community server", "JavaScript", [], False),
    ]),
    "corvid": ("corvid-security", [
        ("detection-rules", "2026-12-11", "Open detection rules for our threat platform", "YARA", ["security"], False),
    ]),
}

# account, type, claim, published, confidence, snippet
EVIDENCE = [
    ("Quarry Retail Group", "launch.product", "Launched same-day delivery in 12 cities", "2026-12-08", "confirmed", "Newsroom"),
    ("Fernvale Insurance", "leadership.new_data_leader", "Appointed a new Chief Data Officer", "2026-11-25", "confirmed", "Press release"),
    ("Pallas Health", "funding.round", "Raised a Series C round", "2026-12-03", "confirmed", "Press release"),
    ("Nimbus Grocers", "launch.product",
     "Launched online grocery delivery in two new countries, which likely means more order data to handle",
     "2026-11-28", "inferred", "The launch is in the newsroom; the extra data is a reading of it"),
    ("Pebble Pay", "funding.round", "Raised a Series A round", "2026-12-15", "confirmed", "Press release"),
]


def ts(day: str) -> str:
    return f"{day}T09:00:00Z"


def board_json(board: str, token: str, jobs):
    out = []
    for i, (title, dept, loc, day, desc) in enumerate(jobs, start=1):
        url = f"https://example.com/demo/{token}/jobs/{i}"
        if board == "greenhouse":
            out.append({"id": i, "title": title, "absolute_url": url, "first_published": ts(day), "updated_at": ts(day),
                        "location": {"name": loc}, "departments": [{"name": dept}],
                        "content": f"&lt;p&gt;{desc}&lt;/p&gt;"})
        elif board == "lever":
            ms = int(datetime.fromisoformat(ts(day).replace("Z", "+00:00")).timestamp() * 1000)
            out.append({"id": f"{token}-{i}", "text": title, "hostedUrl": url, "createdAt": ms,
                        "categories": {"team": dept, "location": loc}, "descriptionPlain": desc})
        else:
            out.append({"id": f"{token}-{i}", "title": title, "jobUrl": url, "publishedAt": ts(day), "isListed": True,
                        "department": dept, "location": loc, "descriptionPlain": desc})
    return {"jobs": out} if board in ("greenhouse", "ashby") else out


def feed_xml(fmt: str, site: str, posts) -> str:
    from xml.sax.saxutils import escape
    if fmt == "atom":
        entries = "".join(
            f"<entry><title>{escape(t)}</title><link rel=\"alternate\" href=\"https://example.com/demo/{site}/posts/{i}\"/>"
            f"<id>https://example.com/demo/{site}/posts/{i}</id><published>{d}T08:00:00Z</published>"
            f"<summary>{escape(s)}</summary></entry>\n" for i, (t, d, s) in enumerate(posts, start=1))
        return (f'<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom">'
                f"<title>{site} blog</title>\n{entries}</feed>\n")
    from email.utils import format_datetime
    items = "".join(
        f"<item><title>{escape(t)}</title><link>https://example.com/demo/{site}/posts/{i}</link>"
        f"<pubDate>{format_datetime(datetime.fromisoformat(d + 'T08:00:00+00:00'))}</pubDate>"
        f"<description>{escape(s)}</description></item>\n" for i, (t, d, s) in enumerate(posts, start=1))
    return f'<?xml version="1.0" encoding="utf-8"?>\n<rss version="2.0"><channel><title>{site}</title>\n{items}</channel></rss>\n'


def github_json(org: str, repos):
    """The fields whynow reads from GitHub's /orgs/<org>/repos answer, in the same shape."""
    return [{"name": name, "full_name": f"{org}/{name}", "html_url": f"https://example.com/demo/github/{org}/{name}",
             "description": desc, "fork": fork, "archived": False, "language": lang, "topics": topics,
             "created_at": ts(day), "pushed_at": ts(day)} for name, day, desc, lang, topics, fork in repos]


def feed_url(domain: str, field: str) -> str:
    return f"https://{domain}/{'blog/feed.xml' if field == 'blog_rss' else 'changelog/rss.xml'}"


def main():
    (DEMO / "cache").mkdir(parents=True, exist_ok=True)
    for old in list((DEMO / "cache").glob("*.json")) + list((DEMO / "cache").glob("*.xml")):
        old.unlink()
    with (DEMO / "accounts.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["name", "domain", "industry", "employees", "region", "tech", "careers_url", "blog_rss", "changelog_rss",
                    "github_org"])
        for name, domain, ind, emp, region, tech, board, token in ACCOUNTS:
            careers = {"greenhouse": f"https://boards.greenhouse.io/{token}", "lever": f"https://jobs.lever.co/{token}",
                       "ashby": f"https://jobs.ashbyhq.com/{token}"}.get(board, "")
            key = domain.split(".")[0]
            feeds = {field: feed_url(domain, field) for field, _, _ in FEEDS.get(key, [])}
            for field, fmt, posts in FEEDS.get(key, []):
                feed_cache_path(DEMO / "cache", feeds[field]).write_text(feed_xml(fmt, key, posts), encoding="utf-8")
            org, repos = GITHUB.get(key, ("", []))
            if org:
                (DEMO / "cache" / f"github_{org}.json").write_text(json.dumps(github_json(org, repos), indent=1) + "\n",
                                                                   encoding="utf-8")
            w.writerow([name, domain, ind, emp, region, tech, careers, feeds.get("blog_rss", ""), feeds.get("changelog_rss", ""),
                        org])
            if board:
                path = DEMO / "cache" / f"{board}_{token}.json"
                path.write_text(json.dumps(board_json(board, token, JOBS[token]), indent=1) + "\n", encoding="utf-8")
    with (DEMO / "evidence.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["account", "type", "claim", "source_url", "published_at", "confidence", "snippet"])
        for i, (acc, typ, claim, day, conf, snip) in enumerate(EVIDENCE, start=1):
            w.writerow([acc, typ, claim, f"https://example.com/demo/evidence/{i}", day, conf, snip])

    cfg = (ROOT / "whynow" / "templates" / "whynow.toml").read_text(encoding="utf-8")
    cfg = cfg.replace('name = "Your company"', 'name = "Lumen Data Cloud (fictional)"')
    cfg = cfg.replace('product = "What you sell, in one line"',
                      'product = "One platform for streaming and analytics, so data teams run fewer pipelines"')
    cfg = cfg.replace('as_of = ""', f'as_of = "{AS_OF}"')
    (DEMO / "whynow.toml").write_text("# Demo config for a fictional seller.\n" + cfg, encoding="utf-8")
    print(f"Wrote {len(ACCOUNTS)} accounts, {sum(1 for a in ACCOUNTS if a[6])} job boards, "
          f"{sum(len(v) for v in FEEDS.values())} feeds, {len(GITHUB)} GitHub organisations, "
          f"{len(EVIDENCE)} evidence rows to {DEMO}")


if __name__ == "__main__":
    main()

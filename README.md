# whynow

[![tests](https://github.com/Madangk/whynow/actions/workflows/tests.yml/badge.svg)](https://github.com/Madangk/whynow/actions/workflows/tests.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![No API keys](https://img.shields.io/badge/API%20keys-none%20needed-0f6b4f.svg)](#try-it-in-two-minutes)

**Which accounts should I work this week, and why now?**

whynow ranks your target accounts by **fit** (do they match your ideal customer profile?) and **timing** (is something happening there right now?). Every score links back to dated, public evidence you can open and check: a job post, a launch, a new leader. It is open source, runs on your laptop, and needs no API keys.

**[Open the live demo](https://madangk.github.io/whynow/demo/)** · [Run it in GitHub Codespaces](https://codespaces.new/Madangk/whynow?quickstart=1) · [Suggest a signal](https://github.com/Madangk/whynow/issues/new/choose)

Built by **Madan Gopal Koushik**, Senior Enterprise Account Executive, with AI coding tools.

![whynow ranking on fictional demo data](docs/report.png)

*Fictional demo data. Full output: [`examples/demo-output/ranked.md`](examples/demo-output/ranked.md)*

---

## Why another prospecting tool?

Most prospecting tools are built for volume: find more leads, send more email. Account executives who own a named list of 50 to 300 accounts have a different problem. They know who to sell to; they need to know **who to call this week**, **what changed**, and **proof they can mention without sounding like a robot**.

whynow is built around three rules:

1. **Evidence first.** Every point in a score comes from an item with a date and a source link. If you can't open it, it doesn't count.
2. **Your ICP lives in one config file.** Industries, sizes, regions, technologies and signals are plain settings. A team adapts whynow to its product without touching code.
3. **You stay in control.** whynow never contacts anyone. It tells you where to look and why. You decide what to do.

## Try it in two minutes

You need [Python 3.11 or newer](https://www.python.org/downloads/). Nothing else.

```bash
git clone https://github.com/Madangk/whynow
cd whynow
python -m whynow demo
```

```
  #  Account                Bucket         Priority  Fit  Timing  Why now
  1  Quillon Cloud          Act now              93   91      96  Hiring: VP Data, 1 day ago (+3 more)
  2  Cobalt Pay             Act now              81   95      60  Hiring: Head of Data Platform, 4 days ago (+1 more)
  ...
  6  Harbourline Logistics  Act now              69   78      55  Hiring: Senior Data Engineer, Real-time Pipelines, 9 days ago (+2 more)
  7  Tessellate Games       Act now              68   80      50  Hiring: Data Engineer, Player Telemetry, 17 days ago (+2 more)
  8  Sable Systems          Watch                65   88      30  Blog post: Sable Systems appoints a new VP of Engineering, 12 days ago

Act now: 7   Watch: 6   Opportunistic: 4   Deprioritise: 8
```

Then open `whynow-demo/report.html` in your browser. To see everything behind one account:

```bash
python -m whynow show "Harbourline" --db whynow-demo/demo.db --config whynow-demo/whynow.toml
```

```
Priority 69 = 0.6 x fit 78 + 0.4 x timing 55

Fit: 78 of 100
  Industry   25 of 30  Logistics
  Size       20 of 25  600 employees
  Tech fit   20 of 25  kafka, airflow (job posts)
  Region     13 of 20  North America

Timing: 55 of 100 (as of 2026-12-22)
 + 24.4  Hiring: Senior Data Engineer, Real-time Pipelines
         Hiring data engineers | job board (Ashby) | 2026-12-13 (9 days ago) | weight 30, half-life 30 days
 + 15.7  Blog post: How we cut dashboard latency by moving tracking data off nightly batch jobs
         Engineering blog on a data problem | company blog | 2026-12-01 (21 days ago) | weight 20, half-life 60 days
 + 14.6  Changelog: Introducing the Shipment Tracking API
         Product launch that adds data load | changelog | 2026-11-17 (35 days ago) | weight 25, half-life 45 days
```

The demo seller (Lumen Data Cloud) and all 25 accounts are fictional. Job boards, feeds and GitHub repos are read from saved files, so the demo works offline.

No Python? [Open it in GitHub Codespaces](https://codespaces.new/Madangk/whynow?quickstart=1): the demo runs in your browser (uses your free Codespaces hours).

## Use it on your own accounts

```bash
pip install .                 # adds the `whynow` command (or keep using `python -m whynow`)
whynow init                   # creates whynow.toml, accounts.csv and evidence.csv here
```

1. **Describe your ICP** in `whynow.toml`: industries, size bands, regions, the technologies that suggest a fit, and the signals that matter. Every setting is explained in the file.
2. **List your accounts** in `accounts.csv`. Most CRM exports work as they are: whynow recognises common column names such as `Account Name`, `Website` and `Employee Count`. Add a `careers_url` column with the company's Greenhouse, Lever or Ashby jobs page to collect hiring signals, `blog_rss` or `changelog_rss` with a feed URL to collect launches, funding news, new leaders and engineering posts, and `github_org` with the company's GitHub organisation to spot new public repos.
3. **Run it:**

```bash
whynow import accounts.csv
whynow collect                # reads job boards, feeds and GitHub; saved to .whynow-cache/
whynow evidence evidence.csv  # optional: things you found yourself
whynow rank --out out/        # prints the ranking and writes CSV, Markdown and HTML
whynow show "Account name"    # explains one account
```

`whynow rank --bucket "Act now"` shows just this week's list. `ranked.csv` opens in Excel or Google Sheets, or imports into your CRM.

### Blog and changelog feeds

Most company blogs, changelogs and newsrooms publish an RSS or Atom feed, often at `/feed`, `/rss.xml` or `/blog/rss`. whynow matches each post title against `feed_keywords` in your config:

| Post title | Becomes |
|---|---|
| Announcing our Series C | `funding.round` |
| Introducing the Shipment Tracking API | `launch.product` |
| Acme appoints a new Chief Data Officer | `leadership.new_data_leader` |
| How we cut dashboard latency by moving off nightly batch | `blog.data_pain` |
| Holiday party photos | nothing |

Edit the keywords to match what your buyers write about.

### GitHub organisations

Many tech companies publish code on GitHub. When a company makes a new repository public that names a technology you care about, its engineers are working on that problem right now. Put the organisation in a `github_org` column (`acme` or `https://github.com/acme` both work) and `whynow collect` checks its public repositories through GitHub's public API. No token or account is needed.

| New public repo | Becomes |
|---|---|
| `telemetry-sink`: "Ship gameplay events from Spark jobs into ClickHouse" | `github.new_repo`, and spark and clickhouse count towards fit |
| `website`: "Our marketing site" | nothing |
| A fork of someone else's project | nothing |
| An archived repo, or one made public more than 120 days ago | nothing |

Matching uses `repo_keywords` in `whynow.toml` against the repo's name, description, topics and language. The evidence links to the repo and is dated the day it was created. whynow makes one request per organisation, pauses between them, and caches the answer. GitHub allows 60 requests an hour without a token; if you hit that, whynow skips GitHub for the rest of the run and tells you to try again later. Only repository facts are read, never anything about the people behind them.

### Adding evidence yourself

Not everything is on a job board. If you read about a launch, a funding round or a new data leader, add it to `evidence.csv`:

| account | type | claim | source_url | published_at | confidence |
|---|---|---|---|---|---|
| Acme | `launch.product` | Launched a public API for partners | https://acme.com/changelog | 2026-12-01 | confirmed |

Every row needs a source link and a date, so it can be checked and ages like any other signal. Use `inferred` when the claim is your reading of the source, not something it states.

## How the scoring works

**Fit (0 to 100)** adds four parts from your config: industry, company size, technology fit and region. Technologies come from your accounts file and from the text of relevant job posts, blog posts and GitHub repos.

**Timing (0 to 100)** adds up recent signals. Each signal type has a weight and a half-life, so evidence fades as it ages:

```
points = weight x 0.5 ^ (age in days / half-life)
```

A data-engineer job post (weight 30, half-life 30 days) is worth 30 points today, 15 in a month and 7.5 in two months. Only the strongest item of each type counts, so ten similar job posts can't outweigh three different signals. Items older than the type's `max_age_days` are ignored, and `whynow show` says so.

**Priority** = 0.6 x fit + 0.4 x timing. Accounts are grouped into four buckets:

| Bucket | Rule (default) | What to do |
|---|---|---|
| Act now | Fit at least 70 and timing at least 40 | Reach out this week |
| Watch | Fit at least 70, timing under 40 | Good fit, no trigger yet: wait for one |
| Opportunistic | Fit under 70, timing at least 40 | Something is happening, but the fit is weaker |
| Deprioritise | Both under | Leave alone for now |

All weights and thresholds are in `whynow.toml`.

## What's in the repo

| Path | What it does |
|---|---|
| `whynow/config.py` | Loads and checks `whynow.toml` |
| `whynow/importer.py` | Reads account CSVs, including CRM exports and careers URLs |
| `whynow/store.py` | SQLite storage for accounts and evidence (one local file) |
| `whynow/sources/jobs.py` | Greenhouse, Lever and Ashby public job boards, with a cache |
| `whynow/sources/feeds.py` | RSS and Atom feeds from company blogs, changelogs and newsrooms |
| `whynow/sources/github.py` | New public repositories from a company's GitHub organisation, with a cache |
| `whynow/sources/manual.py` | Evidence you add yourself |
| `whynow/signals.py` | Turns job posts, feed posts and GitHub repos into evidence: signal type and technologies named |
| `whynow/scoring.py` | Fit, timing decay, priority and buckets |
| `whynow/report.py` | Terminal table, account explanations, CSV, Markdown and HTML |
| `whynow/demo/` | The fictional demo: 25 accounts, saved job boards, feeds and GitHub repos, evidence, config |
| `docs/` | The landing page and live demo on GitHub Pages |
| `tests/` | 39 tests. They run offline and fail if anything touches the network |

The job-board code comes from [buying-signal-tracker](https://github.com/Madangk/buying-signal-tracker) and the ICP scoring from [territory-planner](https://github.com/Madangk/territory-planner). No packages to install: whynow uses only Python's standard library.

## Roadmap

- [x] **v0.1:** import, job-board signals, evidence you add yourself, fit and timing scoring, ranked list with evidence, offline demo
- [x] **v0.2:** company blogs, changelogs and newsrooms via RSS and Atom; live demo page; Codespaces
- [ ] **v0.3:** GitHub organisation activity; a local web page to review accounts
  - [x] **v0.3.0:** new public GitHub repos that name your fit technologies, as dated evidence
  - [ ] a local web page (`whynow serve`) to review the ranked list and each account's evidence
- [ ] **v0.4:** outreach drafts where every factual sentence cites its evidence, with checks that block invented facts; you approve and export, whynow never sends
- [ ] **v0.5:** outcome logging and one-variable message experiments with honest small-sample statistics

Good first contributions: a new evidence source (see [docs/adding-a-source.md](docs/adding-a-source.md)), a CRM export format, or signal presets for other industries.

## Principles for contributors

- **Public, permitted data only.** Respect robots.txt and rate limits, cache what you fetch, and identify whynow in the user agent.
- **No personal data about individuals.** whynow is about companies. No scraping of LinkedIn or personal profiles.
- **Every signal carries its source URL and date.** No source, no points.
- **Tests never touch the network.** Add saved responses to the test fixtures instead.

See [CONTRIBUTING.md](CONTRIBUTING.md).

## If this is useful

Star the repo so other sellers can find it, and tell me which signal you'd add next: [suggest a signal](https://github.com/Madangk/whynow/issues/new/choose). The best ideas go into the next version.

## License

[Apache-2.0](LICENSE). Use it, change it, and run it inside your company.

---

📫 [LinkedIn](https://www.linkedin.com/in/madankoushik/) · 🌐 [Portfolio](https://madangk.github.io/madankoushikportfolio/)

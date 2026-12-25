# Changelog

## 0.3.0 (2026-12-25)

- **GitHub signals.** Add a `github_org` column (an organisation name or its github.com link) and `whynow collect` reads the organisation's public repositories from GitHub's REST API, with no token. A repository made public recently whose name, description, topics or language match `repo_keywords` in `whynow.toml` becomes evidence of type `github.new_repo`, with the repo link and its creation date. Forks, archived repos and repos older than `max_age_days` are left out. Technologies a repo names also count towards fit.
- One request per organisation, cached in `.whynow-cache/`, with `--offline` support. If GitHub's limit of 60 requests an hour is reached, whynow stops asking GitHub for the rest of the run and says when to try again.
- Only repository facts are read. Nothing about the people who own or contribute to a repository is stored.
- Demo: three fictional accounts now have a GitHub organisation. Tessellate Games moves from Watch to Act now (timing 37 to 50) because of a new telemetry repo using Spark and ClickHouse. Harbourline Logistics is unchanged.
- Fix: `pip install .` now includes the demo's saved blog and changelog feeds.

## 0.2.0 (2026-12-25)

- **Blog and changelog signals.** Add `blog_rss` or `changelog_rss` to an account and `whynow collect` reads its RSS or Atom feed. Post titles are matched to signal types with `feed_keywords` in `whynow.toml`: launches, funding, new leaders and engineering posts about data problems.
- Live demo page and landing page on GitHub Pages.
- One-click GitHub Codespaces setup that runs the demo.
- Issue templates for suggesting signals and reporting bugs.

## 0.1.0 (2026-12-22)

- Import accounts from CSV, including CRM exports and careers URLs.
- Hiring signals from public Greenhouse, Lever and Ashby job boards, cached, with an offline mode.
- Evidence you add yourself, with a source URL and date on every row.
- Fit and time-decayed timing scores, four buckets, and output as a terminal table, CSV, Markdown and HTML.
- Fictional offline demo.

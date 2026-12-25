# Changelog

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

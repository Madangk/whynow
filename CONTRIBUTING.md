# Contributing to whynow

Thanks for helping. whynow is for sellers and GTM teams, so contributions from people who sell are as welcome as code: better signal presets, clearer wording, and reports of rankings that felt wrong are all useful.

## Set up

```bash
git clone https://github.com/Madangk/whynow
cd whynow
python -m unittest discover tests -v   # Python 3.11+, nothing to install
python -m whynow demo
```

## Ground rules

1. **Evidence first.** Anything that adds points must create an `Evidence` item with a source URL and a date.
2. **Public, permitted data only.** Respect robots.txt, terms of service and rate limits. Cache responses. No scraping of LinkedIn or personal profiles, and no personal data about individuals.
3. **No network in tests.** The test suite blocks network calls. Save a small example response as a fixture instead.
4. **Standard library first.** whynow has no dependencies today. If you need a package, explain why in the pull request.
5. **Fictional demo data.** Never add real companies' internal or customer data to the demo or tests.

## Good first contributions

- A new evidence source: see [docs/adding-a-source.md](docs/adding-a-source.md)
- Signal presets for an industry (security, fintech, devtools) as a sample `whynow.toml`
- Export formats for a CRM or sequencer
- Clearer messages when an import or config file has a problem

## Pull requests

- Keep each pull request to one change, with tests.
- Run `python -m unittest discover tests` before you push. CI runs the same tests on Python 3.11, 3.12 and 3.13.
- If you change the demo data, regenerate it with `python scripts/make_demo.py` and say how the demo ranking changed.

By contributing you agree that your contribution is licensed under Apache-2.0.

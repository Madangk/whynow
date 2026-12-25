# Adding an evidence source

A source turns something public about a company into `Evidence` items. The job-board source in `whynow/sources/jobs.py` is the reference example; `whynow/sources/github.py` shows how to handle an API rate limit.

## What a source must do

1. **Fetch** raw items for one account, using a field from the accounts file (for example `blog_rss` or `github_org`).
2. **Cache** every response under the cache folder, and support `offline=True`, which reads only the cache. This is what the demo and the tests use.
3. **Convert** each relevant item into an `Evidence` record:

```python
Evidence(
    account_id=account.id,
    type="launch.product",            # must be a signal type in whynow.toml
    claim="Launched a Shipment Tracking API",  # one plain sentence, no opinions
    source="changelog",               # where it came from, shown to the user
    source_url="https://...",         # required: the page that proves it
    published_at=date(2026, 11, 17),  # when it happened, if known
    fetched_at=today,
    confidence="confirmed",           # or "inferred" if it is a reading of the source
    snippet="",                       # optional: a short excerpt, under 25 words
)
```

4. **Refresh cleanly.** Use `store.replace_evidence(account_id, "<your source name>", items)`, so items that disappear at the source (closed roles, deleted posts) also disappear from whynow.

## Rules

- Only public pages and APIs that allow automated access. Check robots.txt and the terms.
- Set the whynow user agent (`whynow.sources.jobs.USER_AGENT`) and pause between requests.
- Never collect personal data about individuals.
- Keep `claim` factual. Something the source does not state outright is `inferred`.

## Tests

Add a small saved response to the test fixtures and test the conversion offline: which items become evidence, which are skipped, and what the dates and types are. The test suite fails on any network call.

## Wiring it in

Add a `collect` step for the new source in `whynow/cli.py` (see `do_collect`), and a signal type for it in `whynow/templates/whynow.toml` if none fits. If the demo should show it, add saved responses in `whynow/demo/cache/` through `scripts/make_demo.py`.

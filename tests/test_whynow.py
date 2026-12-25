"""Tests run offline: the demo cache stands in for the job boards, and any network call fails the test."""
import contextlib
import io
import json
import tempfile
import unittest
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path
from unittest import mock

from whynow import cli, report
from whynow.config import TEMPLATE, ConfigError, load, parse
from whynow.importer import parse_careers_url, read_accounts
from whynow.models import Account, Evidence
from whynow.scoring import ACT_NOW, DEPRIORITISE, OPPORTUNISTIC, WATCH, bucket, decay, fit, timing
from whynow.signals import feed_evidence, find_tech, github_evidence, job_evidence, match_feed_item, match_job, match_repo
from whynow.sources import feeds, github
from whynow.sources.jobs import Job, SourceError, get_jobs, normalise
from whynow.sources.manual import read_evidence
from whynow.store import Store

DEMO = Path(cli.__file__).parent / "demo"
TODAY = date(2026, 12, 22)


def no_network(*a, **k):
    raise AssertionError("tests must not touch the network")


def cfg():
    return load(DEMO / "whynow.toml")


def ev(type_, published, account="acme", source="added by you", claim="x", tech=None):
    return Evidence(account, type_, claim, source, "https://example.com", published, TODAY, tech=tech or [])


def write(tmp, name, text):
    p = Path(tmp) / name
    p.write_text(text, encoding="utf-8")
    return p


class TestConfig(unittest.TestCase):
    def test_template_and_demo_load(self):
        self.assertEqual(load(TEMPLATE).as_of, None)
        c = cfg()
        self.assertEqual(c.as_of, TODAY)
        self.assertIn("hiring.data_engineering", c.signals)

    def test_fit_maxima_must_add_to_100(self):
        import tomllib
        data = tomllib.loads(TEMPLATE.read_text())
        data["fit"]["region"]["max_points"] = 30
        with self.assertRaises(ConfigError):
            parse(data)

    def test_missing_file_explains_next_step(self):
        with self.assertRaisesRegex(ConfigError, "whynow init"):
            load("/nonexistent/whynow.toml")


class TestImport(unittest.TestCase):
    def test_careers_urls(self):
        self.assertEqual(parse_careers_url("https://boards.greenhouse.io/acme"), ("greenhouse", "acme"))
        self.assertEqual(parse_careers_url("https://job-boards.greenhouse.io/acme/jobs/123"), ("greenhouse", "acme"))
        self.assertEqual(parse_careers_url("https://jobs.lever.co/acme-co"), ("lever", "acme-co"))
        self.assertEqual(parse_careers_url("https://jobs.ashbyhq.com/acme"), ("ashby", "acme"))
        self.assertEqual(parse_careers_url("https://acme.com/careers"), ("", ""))

    def test_crm_style_columns_and_warnings(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = write(tmp, "a.csv", "Account Name,Website,Industry,Employee Count,Region,Careers URL\n"
                                    "Acme,https://www.acme.com/about,SaaS,\"1,200\",India,https://jobs.lever.co/acme\n"
                                    ",x.com,SaaS,10,India,\n"
                                    "Beta,beta.io,SaaS,lots,India,https://beta.io/careers\n"
                                    "Acme,acme.com,SaaS,10,India,\n")
            accounts, warnings = read_accounts(p)
        self.assertEqual([a.name for a in accounts], ["Acme", "Beta"])
        a = accounts[0]
        self.assertEqual((a.domain, a.employees, a.job_board, a.job_board_token), ("acme.com", 1200, "lever", "acme"))
        self.assertEqual(len(warnings), 4)  # no name, bad number, unknown careers URL, duplicate

    def test_needs_a_name_column(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(Exception):
                read_accounts(write(tmp, "a.csv", "domain\nacme.com\n"))


class TestSignals(unittest.TestCase):
    def test_first_matching_type_wins(self):
        c = cfg()
        self.assertEqual(match_job(Job("Data Engineering Manager", "", "", "", None), c).type, "hiring.data_leadership")
        self.assertEqual(match_job(Job("Senior Data Engineer", "", "", "", None), c).type, "hiring.data_engineering")
        self.assertIsNone(match_job(Job("Account Executive", "Sales", "", "", None), c))

    def test_tech_matches_whole_words_only(self):
        c = cfg()
        self.assertEqual(find_tech("We use Spark and Kafka.", c), ["kafka", "spark"])
        self.assertEqual(find_tech("A sparkly team", c), [])

    def test_job_boards_normalise(self):
        cache = DEMO / "cache"
        for board, token in (("greenhouse", "cobaltpay"), ("lever", "atlasremit"), ("ashby", "harbourline")):
            jobs = get_jobs(board, token, cache_dir=cache, offline=True)
            self.assertTrue(jobs and all(j.title and j.url and j.posted_at for j in jobs), board)
        gh = get_jobs("greenhouse", "cobaltpay", cache_dir=cache, offline=True)
        self.assertNotIn("<p>", gh[1].description)  # escaped HTML is stripped

    def test_offline_without_cache_is_a_clear_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(SourceError, "nothing cached"):
                get_jobs("lever", "nobody", cache_dir=Path(tmp), offline=True)

    def test_job_evidence_keeps_only_relevant_roles(self):
        c = cfg()
        acc = Account("h", "Harbourline", job_board="ashby", job_board_token="harbourline")
        jobs = get_jobs("ashby", "harbourline", cache_dir=DEMO / "cache", offline=True)
        items = job_evidence(acc, jobs, c, TODAY)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].tech, ["kafka", "airflow"])
        self.assertEqual(items[0].source, "job board (Ashby)")


RSS = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>Acme</title>
<item><title>Announcing our Series B</title><link>https://acme.com/b</link><pubDate>Mon, 14 Dec 2026 09:00:00 GMT</pubDate>
<description>&lt;p&gt;We raised money.&lt;/p&gt;</description></item>
<item><title>Introducing the Acme API</title><link>https://acme.com/api</link><pubDate>Tue, 01 Dec 2026 09:00:00 +0000</pubDate></item>
<item><title>Holiday party photos</title><link>https://acme.com/party</link><pubDate>Fri, 18 Dec 2026 09:00:00 GMT</pubDate></item>
<item><title></title><link>https://acme.com/empty</link></item>
</channel></rss>"""

ATOM = b"""<?xml version="1.0" encoding="utf-8"?><feed xmlns="http://www.w3.org/2005/Atom"><title>Eng</title>
<entry><title>Migrating off nightly batch to Kafka</title><link rel="alternate" href="https://acme.com/eng/1"/>
<updated>2026-12-10T08:00:00Z</updated><summary>We moved to streaming with Kafka and Flink.</summary></entry>
</feed>"""


class TestFeeds(unittest.TestCase):
    def test_rss_parses_newest_first_and_skips_untitled(self):
        items = feeds.parse(RSS)
        self.assertEqual([i.title for i in items], ["Holiday party photos", "Announcing our Series B", "Introducing the Acme API"])
        self.assertEqual(items[1].published, date(2026, 12, 14))
        self.assertEqual(items[1].summary, "We raised money.")

    def test_atom_parses_link_date_and_summary(self):
        (item,) = feeds.parse(ATOM)
        self.assertEqual((item.url, item.published), ("https://acme.com/eng/1", date(2026, 12, 10)))

    def test_titles_map_to_signal_types_in_config_order(self):
        c = cfg()
        items = {i.title: i for i in feeds.parse(RSS) + feeds.parse(ATOM)}
        self.assertEqual(match_feed_item(items["Announcing our Series B"], c).type, "funding.round")  # not launch
        self.assertEqual(match_feed_item(items["Introducing the Acme API"], c).type, "launch.product")
        self.assertEqual(match_feed_item(items["Migrating off nightly batch to Kafka"], c).type, "blog.data_pain")
        self.assertIsNone(match_feed_item(items["Holiday party photos"], c))

    def test_feed_evidence_carries_source_link_and_tech(self):
        acc = Account("acme", "Acme", blog_rss="https://acme.com/eng/feed")
        (e,) = feed_evidence(acc, feeds.parse(ATOM), "blog_rss", cfg(), TODAY)
        self.assertEqual((e.source, e.source_url, e.claim), ("company blog", "https://acme.com/eng/1",
                                                            "Blog post: Migrating off nightly batch to Kafka"))
        self.assertEqual(sorted(e.tech), ["flink", "kafka"])

    def test_unsafe_or_broken_feeds_are_refused_clearly(self):
        with self.assertRaisesRegex(SourceError, "entities"):
            feeds.parse(b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><rss></rss>')
        with self.assertRaisesRegex(SourceError, "not a valid"):
            feeds.parse(b"<html><body>not a feed")

    def test_feed_cache_and_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            url = "https://acme.com/eng/feed"
            with self.assertRaisesRegex(SourceError, "nothing cached"):
                feeds.get_feed(url, cache_dir=Path(tmp), offline=True)
            feeds.cache_path(Path(tmp), url).write_bytes(ATOM)
            self.assertEqual(len(feeds.get_feed(url, cache_dir=Path(tmp), offline=True)), 1)


def repo(name, created, description="", language="", topics=None, fork=False, archived=False):
    return {"name": name, "html_url": f"https://github.com/acme/{name}", "description": description,
            "language": language, "topics": topics or [], "fork": fork, "archived": archived,
            "created_at": f"{created}T10:00:00Z" if created else None, "pushed_at": None}


REPOS = [
    repo("kafka-connect-tracking", "2026-12-12", "Stream tracking events", "Java", ["kafka"]),
    repo("dbt_models", "2026-11-30", None, "Python"),
    repo("website", "2026-12-20", "Our marketing site", "TypeScript"),
    repo("spark", "2026-12-18", "Our fork of Apache Spark", "Scala", fork=True),
    repo("old-etl", "2026-12-01", "ETL scripts", "Python", archived=True),
    repo("airflow-dags", "2026-03-01", "Airflow DAGs", "Python"),
    repo("no-date-flink", None, "Flink jobs"),
    {"name": "broken"},
]


class TestGitHub(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(urllib.request, "urlopen", no_network)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_org_names_and_urls_are_cleaned(self):
        self.assertEqual(github.clean_org("https://github.com/Acme-Inc/"), "acme-inc")
        self.assertEqual(github.clean_org("github.com/acme/some-repo"), "acme")
        self.assertEqual(github.clean_org("@acme"), "acme")
        self.assertEqual(github.clean_org("acme"), "acme")
        self.assertEqual(github.clean_org("not an org!"), "")
        self.assertEqual(github.clean_org("-acme"), "")

    def test_normalise_skips_broken_items_and_sorts_newest_first(self):
        repos = github.normalise(REPOS)
        self.assertEqual(len(repos), 7)
        self.assertEqual(repos[0].name, "website")
        self.assertEqual(repos[-1].name, "no-date-flink")
        self.assertIn("dbt models", next(r for r in repos if r.name == "dbt_models").text)
        with self.assertRaises(SourceError):
            github.normalise({"message": "Not Found"})

    def test_only_new_dated_company_repos_that_match_become_evidence(self):
        c = cfg()
        acc = Account("acme", "Acme", github_org="acme")
        items = github_evidence(acc, github.normalise(REPOS), c, TODAY)
        self.assertEqual([e.claim for e in items], ["New public repo: kafka-connect-tracking (kafka)",
                                                    "New public repo: dbt_models (dbt)"])
        e = items[0]
        self.assertEqual((e.type, e.source, e.source_url, e.published_at),
                         ("github.new_repo", "GitHub", "https://github.com/acme/kafka-connect-tracking", date(2026, 12, 12)))
        self.assertEqual(e.tech, ["kafka"])
        self.assertIsNone(match_repo(github.normalise([repo("website", "2026-12-20", "Our marketing site")])[0], c))

    def test_github_tech_counts_towards_fit(self):
        acc = Account("acme", "Acme", industry="SaaS", employees=500, region="India", github_org="acme")
        f = fit(acc, github_evidence(acc, github.normalise(REPOS), cfg(), TODAY), cfg())
        self.assertIn("(GitHub)", f.parts[2].reason)
        self.assertEqual(f.parts[2].points, 20)

    def test_cache_and_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(SourceError, "nothing cached"):
                github.get_repos("acme", cache_dir=Path(tmp), offline=True)
            github.cache_path(Path(tmp), "https://github.com/Acme").write_text(json.dumps(REPOS))
            self.assertEqual(len(github.get_repos("acme", cache_dir=Path(tmp), offline=True)), 7)
        self.assertEqual(len(github.get_repos("tessellate-games", cache_dir=DEMO / "cache", offline=True)), 3)

    def test_rate_limit_and_missing_org_are_clear(self):
        def limited(*a, **k):
            raise urllib.error.HTTPError("u", 403, "rate limited", {"X-RateLimit-Remaining": "0"}, None)

        def missing(*a, **k):
            raise urllib.error.HTTPError("u", 404, "not found", {}, None)
        with mock.patch.object(urllib.request, "urlopen", limited):
            with self.assertRaisesRegex(github.RateLimited, "60 requests an hour"):
                github.fetch_raw("acme")
        with mock.patch.object(urllib.request, "urlopen", missing):
            with self.assertRaisesRegex(SourceError, "no public GitHub organisation"):
                github.fetch_raw("acme")
        with self.assertRaisesRegex(SourceError, "not a GitHub organisation"):
            github.fetch_raw("bad name/../x")  # refused before any request

    def test_collect_stops_asking_github_after_the_rate_limit(self):
        calls = []

        def limited(*a, **k):
            calls.append(a)
            raise urllib.error.HTTPError("u", 403, "rate limited", {"X-RateLimit-Remaining": "0"}, None)
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(urllib.request, "urlopen", limited):
            with Store(Path(tmp) / "w.db") as store:
                store.upsert_accounts([Account("a", "A", github_org="a-co"), Account("b", "B", github_org="b-co")])
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    cli.do_collect(store, cfg(), Path(tmp) / "cache", False, TODAY)
        self.assertEqual(len(calls), 1)
        self.assertIn("from 0 of 2 sources", buf.getvalue())

    def test_import_reads_github_column(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = write(tmp, "a.csv", "name,GitHub URL\nAcme,https://github.com/Acme\nBeta,not valid!\nGamma,\n")
            accounts, warnings = read_accounts(p)
        self.assertEqual([a.github_org for a in accounts], ["acme", "", ""])
        self.assertEqual(len(warnings), 1)

    def test_config_has_a_github_signal(self):
        self.assertEqual([s.type for s in cfg().repo_signals], ["github.new_repo"])
        self.assertEqual([s.type for s in load(TEMPLATE).repo_signals], ["github.new_repo"])


class TestScoring(unittest.TestCase):
    def test_decay_halves_each_half_life(self):
        self.assertAlmostEqual(decay(40, 0, 30), 40)
        self.assertAlmostEqual(decay(40, 30, 30), 20)
        self.assertAlmostEqual(decay(40, 60, 30), 10)
        self.assertAlmostEqual(decay(40, -3, 30), 40)  # future dates count as today

    def test_strongest_item_per_type_counts_and_old_items_are_ignored(self):
        c = cfg()
        items, total = timing([ev("hiring.data_engineering", date(2026, 12, 21)),
                               ev("hiring.data_engineering", date(2026, 12, 1)),
                               ev("hiring.data_engineering", date(2026, 8, 1)),
                               ev("funding.round", date(2026, 12, 22))], c, TODAY)
        counted = [t for t in items if t.counted]
        self.assertEqual(len(counted), 2)
        self.assertAlmostEqual(total, decay(30, 1, 30) + 25)
        self.assertIn("ignored", items[2].note)
        self.assertIn("stronger item", items[1].note)

    def test_timing_is_capped_at_100(self):
        c = cfg()
        types = ["hiring.data_leadership", "hiring.data_engineering", "leadership.new_data_leader",
                 "launch.product", "funding.round"]
        _, total = timing([ev(t, TODAY) for t in types], c, TODAY)
        self.assertEqual(total, 100)

    def test_unknown_industry_is_flagged_not_hidden(self):
        f = fit(Account("m", "Monsoon", industry="Mobility", employees=2500, region="India"), [], cfg())
        self.assertEqual(f.parts[0].points, 0)
        self.assertIn("not in your ICP list", f.parts[0].reason)

    def test_tech_from_file_and_job_posts_is_capped(self):
        acc = Account("q", "Q", industry="SaaS", employees=1600, region="North America", tech=["databricks", "dbt", "oracle"])
        f = fit(acc, [ev("hiring.data_engineering", TODAY, source="job board (Greenhouse)", tech=["kafka", "dbt"])], cfg())
        tech = f.parts[2]
        self.assertEqual(tech.points, 25)
        self.assertIn("job posts", tech.reason)

    def test_buckets(self):
        c = cfg()
        self.assertEqual(bucket(70, 40, c), ACT_NOW)
        self.assertEqual(bucket(70, 39.9, c), WATCH)
        self.assertEqual(bucket(69.9, 40, c), OPPORTUNISTIC)
        self.assertEqual(bucket(10, 10, c), DEPRIORITISE)


class TestEvidenceFile(unittest.TestCase):
    def test_rows_need_a_source_url_a_date_and_a_known_type(self):
        c = cfg()
        acc = Account("acme", "Acme")
        with tempfile.TemporaryDirectory() as tmp:
            p = write(tmp, "e.csv", "account,type,claim,source_url,published_at,confidence\n"
                                    "Acme,funding.round,Raised a Series B,https://acme.com/news,2026-12-01,confirmed\n"
                                    "Acme,funding.round,No link,,2026-12-01,\n"
                                    "Acme,made.up,Something,https://acme.com,2026-12-01,\n"
                                    "Acme,funding.round,Bad date,https://acme.com,last week,\n"
                                    "Nobody,funding.round,Who,https://acme.com,2026-12-01,\n"
                                    "Acme,launch.product,Maybe,https://acme.com,2026-12-01,guess\n")
            items, problems = read_evidence(p, lambda t: acc if t == "Acme" else None, c.signals, TODAY)
        self.assertEqual(len(items), 1)
        self.assertEqual(len(problems), 5)


class TestEndToEnd(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(urllib.request, "urlopen", no_network)
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_demo(self, tmp):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cli.main(["demo", "--out", tmp])
        self.assertEqual(code, 0)
        return buf.getvalue()

    def test_demo_matches_the_worked_example(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self.run_demo(tmp)
            self.assertIn("Act now: 7", out)
            with Store(Path(tmp) / "demo.db") as store:
                ranked = cli.do_rank(store, cfg(), TODAY)
            h = next(r for r in ranked if r.account.name == "Harbourline Logistics")
            self.assertEqual((round(h.fit.score), round(h.timing), round(h.priority), h.bucket), (78, 55, 69, ACT_NOW))
            self.assertEqual([round(t.contribution, 1) for t in h.counted], [24.4, 15.7, 14.6])
            self.assertEqual([t.evidence.source for t in h.counted], ["job board (Ashby)", "company blog", "changelog"])
            n = next(r for r in ranked if r.account.name == "Nimbus Grocers")
            self.assertEqual(n.top.evidence.confidence, "inferred")
            t = next(r for r in ranked if r.account.name == "Tessellate Games")
            self.assertEqual((t.bucket, round(t.timing)), (ACT_NOW, 50))  # its new public repo lifted timing past 40
            self.assertIn("GitHub", [x.evidence.source for x in t.counted])
            g = next(r for r in ranked if r.account.name == "Glasshouse Analytics")
            self.assertEqual(g.bucket, OPPORTUNISTIC)  # its blog post lifted timing past 40
            for name in ("ranked.csv", "ranked.md", "report.html"):
                self.assertTrue((Path(tmp) / name).stat().st_size > 500, name)
            page = (Path(tmp) / "report.html").read_text()
            self.assertIn("Demo data", page)
            self.assertIn("https://example.com/demo/harbourline/jobs/1", page)

    def test_demo_runs_twice_in_the_same_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.run_demo(tmp)
            self.assertIn("Act now: 7", self.run_demo(tmp))

    def test_full_cli_flow_with_your_own_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(cli.main(["init", "--dir", tmp]), 0)
                cfgp, db = str(t / "whynow.toml"), str(t / "w.db")
                self.assertEqual(cli.main(["import", str(DEMO / "accounts.csv"), "--db", db]), 0)
                self.assertEqual(cli.main(["collect", "--offline", "--cache", str(DEMO / "cache"), "--db", db, "--config", cfgp]), 0)
                self.assertEqual(cli.main(["evidence", str(DEMO / "evidence.csv"), "--db", db, "--config", cfgp]), 0)
                self.assertEqual(cli.main(["rank", "--as-of", "2026-12-22", "--out", str(t / "out"), "--db", db, "--config", cfgp]), 0)
                self.assertEqual(cli.main(["show", "harbourline", "--as-of", "2026-12-22", "--db", db, "--config", cfgp]), 0)
            out = buf.getvalue()
            self.assertIn("Priority 69 = 0.6 x fit 78 + 0.4 x timing 55", out)
            rows = (t / "out" / "ranked.csv").read_text().splitlines()
            self.assertEqual(len(rows), 26)

    def test_collect_refresh_drops_closed_roles(self):
        c = cfg()
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "cache"
            cache.mkdir()
            (cache / "lever_acme.json").write_text(json.dumps([
                {"text": "Data Engineer", "hostedUrl": "https://example.com/1", "createdAt": 1797638400000, "categories": {}}]))
            with Store(Path(tmp) / "w.db") as store:
                store.upsert_accounts([Account("acme", "Acme", job_board="lever", job_board_token="acme")])
                with contextlib.redirect_stdout(io.StringIO()):
                    cli.do_collect(store, c, cache, True, TODAY)
                    self.assertEqual(len(store.evidence("acme")), 1)
                    (cache / "lever_acme.json").write_text("[]")
                    cli.do_collect(store, c, cache, True, TODAY)
                self.assertEqual(store.evidence("acme"), [])

    def test_friendly_errors(self):
        err = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = cli.main(["rank", "--db", str(Path(tmp) / "w.db"), "--config", str(DEMO / "whynow.toml")])
        self.assertEqual(code, 2)
        self.assertIn("whynow import", err.getvalue())

    def test_html_escapes_text_from_sources(self):
        c = cfg()
        acc = Account("x", "<script>alert(1)</script>")
        from whynow.scoring import rank
        r = rank([acc], [ev("funding.round", TODAY, account="x", claim="<b>raised</b>")], c, TODAY)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "r.html"
            report.write_html(r, p, c, TODAY)
            page = p.read_text()
        self.assertNotIn("<script>alert", page)
        self.assertNotIn("<b>raised", page)


if __name__ == "__main__":
    unittest.main()

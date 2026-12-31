from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.error import URLError
from zoneinfo import ZoneInfo

import briefing
import learning_history
from sample_issue import sample_issue


APP = Path(__file__).resolve().parents[1] / "app"
CONFIG = json.loads((APP / "config/sources.json").read_text())
FIXTURE = APP / "fixtures/rsi.json"
UTC = timezone.utc


class BriefingTest(unittest.TestCase):
    def test_paper_versions_and_x_aliases(self):
        self.assertEqual(
            briefing.canonical("https://arxiv.org/pdf/2612.06167v2.pdf?utm_medium=rss"),
            briefing.canonical("https://arxiv.org/abs/2612.06167v1")
        )
        self.assertEqual(briefing.canonical("javascript:alert(1)"), "")
        self.assertEqual(
            briefing.social_links("https://twitter.com/example/status/997 https://x.com/example/status/997?t=1"),
            ["https://x.com/example/status/997"]
        )

    def test_feed_uses_public_post_as_a_lead(self):
        rss = b"""<rss><channel><item><title>Long-horizon agent update</title>
        <link>https://example.org/results</link><pubDate>Wed, 30 Dec 2026 15:00:00 GMT</pubDate>
        <description><![CDATA[<a href="https://x.com/lab/status/683">Discussion</a>]]></description>
        </item></channel></rss>"""
        spec = {"name":"Test RSS","tier":"commentary","topic":"Builders"}
        item, = briefing.parse_feed(rss,spec)
        self.assertEqual(item.social, ["https://x.com/lab/status/683"])
        self.assertEqual(item.excerpt, "Discussion")
        self.assertFalse(item.watch)

    def test_github_discussion_requires_maintainer_participation(self):
        repo = "org/sdk"
        day = "2026-12-30T12:15:00Z"
        issue = {"number":7, "title":"Harness recovery", "html_url":"https://github.com/org/sdk/issues/7",
                 "author_association":"NONE", "comments":1, "created_at":day, "body":"Original report"}
        outsider = {"number":8,"title":"Unconfirmed","html_url":"https://github.com/org/sdk/issues/8",
                    "author_association":"NONE", "comments":0, "created_at":day}
        maintainer = {"author_association":"MEMBER", "user":{"login":"maintainer"},
                      "body":"We confirmed the recovery issue.", "created_at":day,
                      "html_url":"https://github.com/org/sdk/issues/7#issuecomment-18"}
        def github(path):
            if "/issues/7/comments" in path:
                return [maintainer]
            if "/releases?" in path:
                return []
            return [issue, outsider]
        with patch.object(briefing, "github_json", github):
            item, = briefing.github_items({"repo":repo,"topic":"Builders"})
        self.assertEqual(item.tier, "maintainer")
        self.assertTrue(item.excerpt.startswith("Maintainer comment:"))
        self.assertIn("confirmed the recovery", item.excerpt)

    def test_feed_errors_are_visible_and_total_failure_stops(self):
        specs = [
            {"name":"Good","url":"https://good.example/news","tier":"primary","topic":"Frontier"},
            {"name":"Down","url":"https://bad.example/news","tier":"primary","topic":"Frontier"}
        ]
        config = {"feeds":specs, "github":[]}
        def request(url):
            if url == specs[1]["url"]:
                raise URLError("offline")
            return b"<rss><channel></channel></rss>"
        with patch.object(briefing, "response", request):
            items, failures = briefing.collect(config)
        self.assertEqual(items, [])
        self.assertEqual(failures, [{"source":"Down","error":"URLError"}])
        with patch.object(briefing, "response", side_effect=URLError("offline")):
            with self.assertRaises(RuntimeError):
                briefing.collect(config)

    def test_editorial_rejects_fabricated_ids(self):
        items = briefing.parse_fixture(FIXTURE)
        with self.assertRaises(ValueError):
            briefing.validate_editorial({"headline":"Test","cards":[{"id":"made-up"}],"deep_dive":[]},items)

    def test_issue_retry_restores_html_without_calling_model_again(self):
        with TemporaryDirectory() as local:
            archive = briefing.Archive(local)
            arg = SimpleNamespace(fixture=FIXTURE, use_model=True)
            day = date(2026,12,30)
            key = f"issues/{day}/issue"
            tz = ZoneInfo(CONFIG["timezone"])
            with patch.object(briefing, "use_model", side_effect=ValueError("bad model response")) as model:
                briefing.build_issue(arg, CONFIG, archive, day, tz)
                before = archive.read(key + ".json")
                html = archive.read(key + ".html")
                self.assertIn(b"fallback_ValueError", before)
                self.assertIn("X · Benchmark discussion".encode(), html)
                (Path(local) / (key + ".html")).unlink()
                coverage = Path(local) / f"issues/{day}/coverage.json"
                covered_before = coverage.read_bytes()
                coverage.unlink()
                briefing.build_issue(arg, CONFIG, archive, day, tz)
            self.assertEqual(model.call_count, 1)
            self.assertEqual(archive.read(key + ".json"), before)
            self.assertEqual(archive.read(key + ".html"), html)
            self.assertEqual(coverage.read_bytes(), covered_before)

    def test_history_reaches_the_editor_after_seven_days(self):
        now = date(2027, 1, 6)
        followup = briefing.evidence(
            "How a new long-horizon evaluation uses an 80% threshold", "https://example.org/new-eval",
            "2027-01-06T14:00:00Z", "Research team", "independent", "Safety",
            "The long-horizon agent evaluation published an 80% reliability threshold.")
        with TemporaryDirectory() as local:
            archive = briefing.Archive(local)
            archive.put_once("issues/2026-12-30/coverage.json",
                             briefing.dumps(learning_history.snapshot(sample_issue())))
            outside = learning_history.snapshot(sample_issue())
            outside["day"] = "2026-12-01"
            archive.put_once("issues/2026-12-01/coverage.json", briefing.dumps(outside))
            with patch.object(briefing, "parse_fixture", return_value=[followup]):
                with patch.object(briefing, "use_model", side_effect=ValueError) as model:
                    briefing.build_issue(SimpleNamespace(fixture=True, use_model=True),
                                         CONFIG, archive, now, ZoneInfo(CONFIG["timezone"]))
            _, memory = model.call_args.args
            self.assertEqual([row["concept"] for row in memory], ["time-horizon"])
            self.assertEqual(memory[0]["last"], "2026-12-30")
            self.assertEqual(memory[0]["count"], 1)
            self.assertLessEqual(len(memory[0]["takeaway"]), 140)

    def test_recurring_concept_requires_a_new_angle(self):
        item = briefing.evidence(
            "New agent time horizon result", "https://example.org/new-result", "2027-01-06",
            "Research team", "independent", "Safety", "The article reports a reliability threshold.")
        memory = [{"concept":"time-horizon", "term":"Time horizon", "takeaway":"Use human task duration."}]
        data = {"headline":"A fresh estimate", "deck":"A short test.",
                "cards":[{"id":item.id,"headline":"New estimate","why":"The study reports a threshold.",
                          "caveat":"The setting matters."}],
                "deep_dive":[{"concept":"time-horizon","title":"Threshold choice",
                              "method":"Measure reliability across task lengths.","example":"A study selected 80%.",
                              "check":"Check which threshold was used.","ids":[item.id]}]}
        with self.assertRaises(ValueError):
            briefing.validate_editorial(data, [item], memory)
        data["deep_dive"][0]["advance"] = "Use human task duration."
        with self.assertRaises(ValueError):
            briefing.validate_editorial(data, [item], memory)
        data["deep_dive"][0]["advance"] = "Changing the threshold changes the inferred horizon."
        valid = briefing.validate_editorial(data, [item], memory)
        current = {"day":"2027-01-06","evidence":[briefing.asdict(item)],"editorial":valid,
                   "previous_coverage":memory,"coverage_failures":[]}
        webpage = briefing.render(current)
        self.assertIn("Previously covered", webpage)
        self.assertIn("What’s new here", webpage)
        self.assertIn("Changing the threshold", webpage)

    def test_sample_has_two_views_and_visuals_for_every_card(self):
        webpage = briefing.render(sample_issue())
        self.assertIn('aria-label="Catch-up"', webpage)
        self.assertIn('aria-label="Front page"', webpage)
        self.assertNotIn("Evidence brief", webpage)
        self.assertNotIn("<script", webpage)
        self.assertEqual(webpage.count('class="catch-card"'), 5)
        self.assertEqual(webpage.count('<figure class="picture">'), 6)
        self.assertEqual(webpage.count('class="picture-flow"'), 1)
        self.assertEqual(webpage.count('class="picture-bars"'), 2)
        self.assertIn("98%", webpage)
        self.assertIn("70%", webpage)
        self.assertIn("X · Benchmark discussion", webpage)
        self.assertIn('class="source-chip chip-anthropic"', webpage)
        self.assertIn('class="picture-timeline"', webpage)
        self.assertIn('class="range-track"', webpage)
        self.assertIn("grid-template-rows:5.35rem 10.3rem minmax(0,1fr) 3rem", webpage)
        self.assertNotIn("OpenHands", webpage)
        self.assertEqual(webpage.count("<details>"), 10)

    def test_maintainer_threads_stay_in_discovery(self):
        common = ("2026-12-30", "Project", "maintainer", "Builders")
        thread = briefing.evidence("Routine PR", "https://github.com/org/project/pull/1",
                                   *common, "Lead: https://x.com/example/status/683")
        release = briefing.evidence("New agent release", "https://github.com/org/project/releases/tag/v2",
                                    *common, "A published change.")
        self.assertEqual([card["id"] for card in briefing.fallback([thread, release])["cards"]], [release.id])
        self.assertEqual(briefing.origins([thread])[0]["evidence_id"], thread.id)
        editorial = {"headline":"Builder notes","deck":"A release and a PR.","deep_dive":[],
                     "cards":[{"id":thread.id,"headline":"Routine change","why":"A fix.","caveat":"A detail."}]}
        with self.assertRaisesRegex(ValueError, "discovery lead"):
            briefing.validate_editorial(editorial, [thread, release])

    def test_daily_editor_keeps_at_most_one_flowchart(self):
        items = [briefing.evidence("A new model", f"https://example.org/story{i}", "2026-12-30",
                                   "Research team","primary","Frontier","A published story")
                 for i in range(2)]
        flow = {"label":"A test", "caption":"The method.",
                "steps":[{"label":"Inputs","detail":"Samples"},{"label":"Output","detail":"Measurements"}]}
        editorial = {"headline":"Research updates","deck":"Two results.","deep_dive":[],
                     "cards":[{"id":item.id,"headline":"New result","why":"Evidence",
                               "caveat":"Limited setup","visual":flow} for item in items]}
        cards = briefing.validate_editorial(editorial, items)["cards"]
        self.assertEqual(sum("visual" in card for card in cards), 1)

    def test_instinct_packet_keeps_distinct_visuals_and_x_evidence(self):
        from reader import instinct_packet
        packet = instinct_packet(sample_issue())
        self.assertEqual(packet.count("Visual: "), 5)
        self.assertEqual(packet.count("Process diagram ·"), 1)
        self.assertIn("Two-lane timeline", packet)
        self.assertIn("Dot-and-whisker chart", packet)
        self.assertIn("plain-text logline", packet)
        self.assertIn("FIXED CARD FRAME", packet)
        self.assertIn("Source chip · Anthropic · Safety pilot", packet)
        self.assertNotIn("VERIFIED BREAKING ·", packet)
        self.assertIn("Visible load checks alone: 98% | Final judge with held-out loads: 70%", packet)
        self.assertIn("CONVERSATION LEADS", packet)
        self.assertIn("https://artificialanalysis.ai/models/claude-opus-5-6", packet)
        self.assertNotIn("OpenHands", packet)

    def test_breaking_packet_labels_replay_and_keeps_logline(self):
        from reader import instinct_packet
        issue = sample_issue()
        issue["breaking"] = {"headline":"Anthropic releases Claude Opus and Sonnet 5.6",
                             "date":"Dec 21, 2026","evidence_id":"release","replay":True}
        packet = instinct_packet(issue)
        self.assertIn("VERIFIED BREAKING ·", packet)
        self.assertIn("🚨 TEST REPLAY · BREAKING AI: Anthropic releases Claude Opus and Sonnet 5.6 (Dec 21, 2026)", packet)
        self.assertIn("native bold if supported", packet)
        self.assertIn("Suggested plain-text logline:", packet)

    def test_watch_queues_once_and_rejects_social_signal(self):
        now = datetime.now(UTC)
        primary = briefing.evidence("Introducing GPT-9","https://example.com/official",
                    (now-timedelta(minutes=3)).isoformat(),"Official","primary","Frontier","Release",True)
        social = briefing.evidence("Report about GPT-9","https://example.com/commentary",
                    (now-timedelta(minutes=3)).isoformat(),"Public post","commentary","Frontier","Unsourced",True)
        with TemporaryDirectory() as local:
            archive = briefing.Archive(local)
            archive.put_once("watch/started.json", briefing.dumps({"started":(now-timedelta(hours=2)).isoformat()}))
            with patch.object(briefing,"collect",return_value=([primary,social],[])):
                for _ in range(2):
                    briefing.watch(SimpleNamespace(fixture=None),CONFIG,archive)
            items = list((Path(local)/"watch/candidates").glob("*.json"))
            self.assertEqual(len(items),1)
            self.assertEqual(json.loads(items[0].read_text())["id"],primary.id)


if __name__ == "__main__":
    unittest.main()

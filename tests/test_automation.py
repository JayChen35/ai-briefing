from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

import briefing
import gmail_delivery
import learning_history
import release_watch


UTC = timezone.utc
APP = Path(__file__).resolve().parents[1] / "app"
CONFIG = json.loads((APP / "config/sources.json").read_text())


class AutomationTest(TestCase):
    def test_two_day_cadence_does_not_reset_at_month_boundary(self):
        anchor = date(2027, 1, 31)
        self.assertFalse(briefing.edition_due(date(2027, 1, 30), anchor))
        self.assertTrue(briefing.edition_due(anchor, anchor))
        self.assertFalse(briefing.edition_due(date(2027, 2, 1), anchor))
        self.assertTrue(briefing.edition_due(date(2027, 2, 2), anchor))

    def test_identity_mismatch_stops_before_sending(self):
        with self.assertRaisesRegex(ValueError, "personal sender"):
            gmail_delivery.verify_identity({"email":"wrong@gmail.com","email_verified":True}, "right@gmail.com")

    def test_gmail_delivery_is_once_per_key(self):
        with TemporaryDirectory() as tmp:
            archive = briefing.Archive(tmp)
            sender = Mock()
            sender.send.return_value = "gmail-message-1"
            for _ in range(2):
                self.assertEqual(gmail_delivery.deliver_once(archive,sender,"issue/2027-02-02",
                                 "[AI Briefing] Catch-up","The full packet"), "gmail-message-1")
            sender.send.assert_called_once()
            sender.prepare.assert_called_once()

    def test_failed_auth_can_retry_but_ambiguous_send_stays_claimed(self):
        with TemporaryDirectory() as tmp:
            archive = briefing.Archive(tmp)
            sender = Mock()
            sender.prepare.side_effect = OSError("refresh failed")
            with self.assertRaises(OSError):
                gmail_delivery.deliver_once(archive,sender,"alert/openai-gpt-7","[AI Alert]","Breaking")
            self.assertIsNone(archive.read("deliveries/alert/openai-gpt-7/claim.json"))
            sender.prepare.side_effect = None
            sender.send.side_effect = OSError("response lost")
            with self.assertRaises(OSError):
                gmail_delivery.deliver_once(archive,sender,"alert/openai-gpt-7","[AI Alert]","Breaking")
            with self.assertRaisesRegex(RuntimeError, "unresolved"):
                gmail_delivery.deliver_once(archive,sender,"alert/openai-gpt-7","[AI Alert]","Breaking")
            sender.send.assert_called_once()

    def test_email_issue_has_durable_packet_and_successful_delivery_enters_history(self):
        with TemporaryDirectory() as tmp:
            archive = briefing.Archive(tmp)
            day = date(2026,12,30)
            args = SimpleNamespace(fixture=APP / "fixtures/rsi.json", use_model=False, send=True)
            tz = ZoneInfo(CONFIG["timezone"])
            sender = Mock()
            sender.prepare.side_effect = OSError("refresh failed")
            with patch.object(gmail_delivery.GmailSender,"from_env",return_value=sender):
                with self.assertRaises(OSError):
                    briefing.build_issue(args,CONFIG,archive,day,tz)
                self.assertIn(b"FIXED CARD FRAME",archive.read("issues/2026-12-30/instinct.txt"))
                self.assertEqual(learning_history.earlier(archive,day+timedelta(days=2))[0],set())
                sender.prepare.side_effect = None
                sender.send.return_value = "gmail-message-2"
                briefing.build_issue(args,CONFIG,archive,day,tz)
                briefing.build_issue(args,CONFIG,archive,day,tz)
            self.assertTrue(learning_history.earlier(archive,day+timedelta(days=2))[0])
            sender.send.assert_called_once()
            self.assertTrue(sender.send.call_args.args[0].startswith("[AI Briefing]"))

    def test_commissioning_test_keeps_the_sample_out_of_editorial_history(self):
        with TemporaryDirectory() as tmp:
            archive = briefing.Archive(tmp)
            sender = Mock()
            sender.send.return_value = "valid-test"
            day = date(2027,1,1)
            for _ in range(2):
                briefing.send_commissioning_test(archive,day,sender)
            sender.send.assert_called_once()
            subject, body = sender.send.call_args.args
            self.assertEqual(subject, "[AI Briefing] Catch-up — commissioning test")
            self.assertIn("COMMISSIONING TEST", body)
            self.assertIn("FIXED CARD FRAME", body)
            self.assertIsNone(archive.read(f"issues/{day}/coverage.json"))
            self.assertIsNone(archive.read(f"deliveries/issue/{day}/sent.json"))
            self.assertTrue(archive.read(f"deliveries/commissioning/{day}/sent.json"))

    def test_breaking_source_and_launch_are_both_required(self):
        self.assertEqual(release_watch.flagship_key("https://www.anthropic.com/opus-5-6",
                         "Introducing Claude Opus 5.6 and Claude Sonnet 5.6"),"anthropic-5.6")
        self.assertEqual(release_watch.flagship_key("https://www.openai.com/index/gpt-7",
                         "Introducing GPT-7"),"openai-gpt-7")
        for title in ("Introducing GPT-7 mini","Introducing GPT-7 Enterprise",
                      "Introducing GPT-7 Research Preview","Updates to GPT-7", "Introducing GPT-7 Thinking"):
            self.assertIsNone(release_watch.flagship_key("https://openai.com/index/anything",title))
        self.assertIsNone(release_watch.flagship_key("https://unaffiliated.example/gpt",
                                                    "Introducing GPT-7"))

    def test_newsroom_adapter_uses_article_headline_and_publication_date(self):
        pages = {
            "https://www.anthropic.com/news": b'<a href="/opus-5-6">Introducing Claude Opus 5.6 and Claude Sonnet 5.6 Model update.</a>',
            "https://www.anthropic.com/opus-5-6": b"<h1>Introducing Claude Opus 5.6 and Claude Sonnet 5.6</h1><p>Published</p><p>Dec 21, 2026</p>",
        }
        item, = release_watch.anthropic_items(pages.__getitem__,briefing.evidence)
        self.assertEqual(item.date,"2026-12-21T00:00:00+00:00")

    def test_watch_suppresses_baseline_and_noise_and_sends_new_major_once(self):
        now = datetime(2026,12,30,19,tzinfo=UTC)
        def entry(title, slug, hour, source="OpenAI News"):
            return briefing.evidence(title, "https://openai.com/index/" + slug,
                                     hour.isoformat(), source,"primary","Frontier","Release",True)
        baseline = entry("Introducing GPT-6","gpt-6",now-timedelta(minutes=2))
        major = entry("Introducing GPT-7","gpt-7",now+timedelta(minutes=44))
        minor = entry("Introducing GPT-7 mini","gpt-7-mini",now+timedelta(minutes=43))
        sender = Mock()
        sender.send.return_value = "gmail-alert"
        with TemporaryDirectory() as tmp:
            archive = briefing.Archive(tmp)
            args = SimpleNamespace(fixture=None)
            with patch.object(briefing,"collect",return_value=([baseline],[])):
                briefing.send_breaking(args,CONFIG,archive,sender,now)
            sender.send.assert_not_called()
            with patch.object(briefing,"collect",return_value=([baseline,major,minor],[])):
                briefing.send_breaking(args,CONFIG,archive,sender,now+timedelta(minutes=50))
                briefing.send_breaking(args,CONFIG,archive,sender,now+timedelta(minutes=80))
            sender.send.assert_called_once()
            subject, body = sender.send.call_args.args
            self.assertEqual(subject,"[AI Alert] 🚨 Introducing GPT-7")
            self.assertIn("VERIFIED BREAKING",body)
            self.assertTrue(archive.read("deliveries/alert/openai-gpt-7/sent.json"))

#!/usr/bin/env python3
"""Collect public evidence, write one portable edition, or queue alert candidates."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import tempfile
import time
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import date, datetime, time as day_time, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

import learning_history
import local_editor
import gmail_delivery
import release_watch
from reader import instinct_packet, render


HERE = Path(__file__).resolve().parent
UTC = timezone.utc
GITHUB_API = "https://api.github.com"
MAINTAINER_ROLES = {"OWNER", "MEMBER", "COLLABORATOR"}
TRUST = {"independent": 5, "primary": 4, "maintainer": 4, "preprint": 3, "commentary": 2}
X_POST = re.compile(r"https?://(?:www\.)?(?:x\.com|twitter\.com)/([A-Za-z0-9_]+|i/web)/status/(\d+)", re.I)
OPENER = {"accept": "application/json", "user-agent": "Portable-AI-Briefing/1.0"}


@dataclass(frozen=True)
class Evidence:
    id: str
    title: str
    url: str
    date: str
    source: str
    tier: str
    topic: str
    excerpt: str
    social: list[str]
    watch: bool = False


class Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def clip(value, size):
    return " ".join(value.split())[:size].strip()


def plain(value, size=600):
    parser = Text()
    parser.feed(value or "")
    return clip(" ".join(parser.parts), size)


def timestamp(value, default=None):
    if value:
        try:
            result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            try:
                result = parsedate_to_datetime(value)
            except (TypeError, ValueError):
                return default
        return result.astimezone(UTC) if result.tzinfo else result.replace(tzinfo=UTC)
    return default


def canonical(url):
    u = urlsplit((url or "").strip())
    if u.scheme not in ("http", "https") or not u.hostname or u.username or u.password:
        return ""
    host = u.hostname.lower()
    path = u.path.rstrip("/") or "/"
    if host in ("arxiv.org", "www.arxiv.org"):
        if path.startswith(("/abs/", "/pdf/", "/html/")):
            key = path.split("/", 2)[-1].removesuffix(".pdf")
            return "https://arxiv.org/abs/" + re.sub(r"v\d+$", "", key)
    tracking = {"fbclid", "gclid", "source", "ref"}
    params = [(k, v) for k, v in parse_qsl(u.query) if not k.startswith("utm_") and k not in tracking]
    return urlunsplit((u.scheme, u.netloc.lower(), path, urlencode(sorted(params)), ""))


def social_links(body):
    posts = {}
    for match in X_POST.finditer(html.unescape(body or "")):
        handle, post_id = match.groups()
        posts.setdefault(post_id, "https://x.com/" + handle + "/status/" + post_id)
    return list(posts.values())[:5]


def evidence(title, url, date_value, source, tier, topic, raw, watch=False):
    link = canonical(url)
    when = timestamp(date_value)
    if not link or not when or not plain(title, 180):
        return None
    key = hashlib.sha256(link.encode()).hexdigest()[:20]
    return Evidence(key, plain(title, 180), link, when.isoformat(), source, tier, topic,
                    plain(raw), social_links(raw), watch)


def response(url, *, headers=None, payload=None):
    req = Request(url, data=payload, headers={**OPENER, **(headers or {})})
    for attempt in range(2):
        try:
            with urlopen(req, timeout=12) as res:
                data = res.read(3_000_001)
                if len(data) > 3_000_000:
                    raise ValueError("response exceeded the configured byte limit")
                return data
        except HTTPError as error:
            if attempt or error.code not in (502, 503, 504):
                raise
        except (TimeoutError, URLError):
            if attempt:
                raise
        time.sleep(1)


def xml_node(element, *names):
    for name in names:
        for child in element:
            if child.tag.rsplit("}", 1)[-1] == name:
                return child
    return None


def xml_text(element, *names):
    child = xml_node(element, *names)
    return "".join(child.itertext()).strip() if child is not None else ""


def parse_feed(data, spec):
    if b"<!DOCTYPE" in data.upper():
        raise ValueError("feeds with a DOCTYPE are unsupported")
    root = ElementTree.fromstring(data)
    for entry in list(node for node in root.iter()
                      if node.tag.rsplit("}", 1)[-1] in ("item", "entry"))[:35]:
        target = next((n for n in entry if n.tag.rsplit("}", 1)[-1] == "link"
                       and n.get("rel", "alternate") == "alternate"), None)
        url = (target.get("href") or target.text or "") if target is not None else ""
        title = xml_text(entry, "title")
        raw = xml_text(entry, "encoded", "content", "description", "summary")
        body_node = xml_node(entry, "encoded", "content", "description", "summary")
        if body_node is not None and len(body_node):
            raw = ElementTree.tostring(body_node, encoding="unicode")
        eligible = bool(spec.get("watch") and re.search(spec["watch"], title))
        yield evidence(title, url, xml_text(entry, "published", "pubDate", "date", "updated"),
                       spec["name"], spec["tier"], spec["topic"], raw, eligible)


def github_json(path):
    headers = {"accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["authorization"] = "Bearer " + token
    return json.loads(response(GITHUB_API + path, headers=headers))


def github_items(spec):
    repo = spec["repo"]
    recent = github_json("/repos/" + repo + "/issues?state=all&sort=updated&direction=desc&per_page=12")
    inspected = 0
    for item in recent:
        body = item.get("body") or ""
        first_party = item.get("author_association") in MAINTAINER_ROLES
        maintainer_comment = None
        if item.get("comments") and not first_party and inspected < 2:
            inspected += 1
            route = f"/repos/{repo}/issues/{item['number']}/comments?per_page=30"
            comments = github_json(route)
            maintainer_comment = next((c for c in reversed(comments)
                                       if c.get("author_association") in MAINTAINER_ROLES
                                       and not (c.get("user") or {}).get("login", "").endswith("[bot]")), None)
        if first_party or maintainer_comment:
            author = maintainer_comment or item
            if (author.get("user") or {}).get("login", "").endswith("[bot]"):
                continue
            link = maintainer_comment.get("html_url") if maintainer_comment else item.get("html_url")
            if maintainer_comment:
                body = "Maintainer comment: " + (maintainer_comment.get("body") or "") + "\nOriginal report: " + body
            yield evidence(item["title"], link, author.get("created_at"), repo, "maintainer", spec["topic"], body)
    for release in github_json("/repos/" + repo + "/releases?per_page=5"):
        if not release.get("prerelease") and not release.get("draft"):
            yield evidence(release.get("name") or release.get("tag_name"), release.get("html_url"),
                           release.get("published_at"), repo, "maintainer", spec["topic"],
                           release.get("body") or "")


def collect(config, watch=False):
    items, failed = [], []
    feeds = [spec for spec in config["feeds"] if not watch or spec.get("watch")]
    github = [] if watch else config["github"]
    for spec in feeds:
        try:
            items.extend(x for x in parse_feed(response(spec["url"]), spec) if x)
        except (ValueError, OSError, ElementTree.ParseError) as error:
            failed.append({"source":spec["name"], "error":type(error).__name__})
    for spec in github:
        try:
            items.extend(x for x in github_items(spec) if x)
        except (ValueError, OSError, KeyError) as error:
            failed.append({"source":spec["repo"], "error":type(error).__name__})
    news = config.get("anthropic_news", False)
    if news:
        try:
            items.extend(release_watch.anthropic_items(response, evidence))
        except (ValueError, OSError) as error:
            failed.append({"source":"Anthropic News", "error":type(error).__name__})
    if len(failed) == len(feeds) + len(github) + int(news) and not items:
        raise RuntimeError("Every configured source failed or no sources were configured")
    return items, failed


class Archive:
    """Create immutable objects. The surrounding job may safely retry a run."""

    def __init__(self, directory, bucket_name=None):
        self.directory = Path(directory)
        self.bucket = None
        if bucket_name:
            from google.cloud import storage
            self.bucket = storage.Client().bucket(bucket_name)

    def read(self, key):
        if self.bucket:
            from google.api_core.exceptions import NotFound
            try:
                return self.bucket.blob(key).download_as_bytes()
            except NotFound:
                return None
        path = self.directory / key
        return path.read_bytes() if path.is_file() else None

    def put_once(self, key, contents, content_type="application/json"):
        if self.bucket:
            from google.api_core.exceptions import PreconditionFailed
            try:
                self.bucket.blob(key).upload_from_string(contents, content_type=content_type, if_generation_match=0)
                return True
            except PreconditionFailed:
                return False
        path = self.directory / key
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent) as temp:
            temp.write(contents)
            temp.flush()
            try:
                os.link(temp.name, path)
                return True
            except FileExistsError:
                return False


def rank(items, config, start, through, already_seen):
    rules = {key: re.compile(value) for key, value in config["topic_rules"].items()}
    by_id = {}
    for item in items:
        text = item.title + " " + item.excerpt
        if item.id in already_seen or not start <= timestamp(item.date) < through:
            continue
        if not rules["include"].search(text) or rules["routine_aerospace"].search(text):
            continue
        older = by_id.get(item.id)
        if older is None or TRUST[item.tier] > TRUST[older.tier]:
            by_id[item.id] = item
    def priority(item):
        return (TRUST[item.tier] + 3 * bool(rules["boost"].search(item.title)), item.date)
    return sorted(by_id.values(), key=priority, reverse=True)[:25]


def card_eligible(item):
    url = urlsplit(item.url)
    return url.hostname != "github.com" or not re.search(
        r"/(?:issues|pull|discussions)/\d+(?:/|$)", url.path
    )


def fallback(items):
    cards, topics, publishers = [], Counter(), Counter()
    for item in items:
        if not card_eligible(item) or topics[item.topic] >= 2 or publishers[item.source] >= 2:
            continue
        cards.append({"id":item.id, "headline":item.title, "why":item.excerpt,
                      "caveat":"Open the source for methods and limitations."})
        topics[item.topic] += 1
        publishers[item.source] += 1
        if len(cards) == 5:
            break
    return {"headline":"What changed in AI", "cards":cards, "deep_dive":[]}


def field(fields, key, limit):
    value = fields.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing editorial field: {key}")
    return learning_history.compact(value, limit)


def validate_visual(data):
    if not isinstance(data, dict) or not isinstance(data.get("steps"), list):
        return None
    steps = data["steps"]
    if not 2 <= len(steps) <= 3:
        return None
    try:
        labels = [{"label": field(step, "label", 27), "detail": field(step, "detail", 65)}
                  for step in steps]
        return {"kind": "flow", "label": field(data, "label", 60), "steps": labels,
                "caption": field(data, "caption", 105)}
    except (AttributeError, ValueError):
        return None


def validate_editorial(data, items, previous=()):
    allowed = {item.id: item for item in items}
    known = {row["concept"]: row["takeaway"] for row in previous}
    if not isinstance(data, dict) or not isinstance(data.get("cards"), list) or not isinstance(data.get("deep_dive"), list):
        raise ValueError("Missing editorial fields")
    if not 1 <= len(data["cards"]) <= 6:
        raise ValueError("Expected one to six cards")
    taken, counts, publishers = set(), Counter(), Counter()
    out = []
    used_flow = False
    for card in data["cards"]:
        key = card.get("id")
        if key not in allowed or key in taken:
            raise ValueError("Unknown or duplicate evidence ID")
        item = allowed[key]
        if not card_eligible(item):
            raise ValueError("An isolated GitHub thread is a discovery lead")
        taken.add(key)
        counts[item.topic] += 1
        publishers[item.source] += 1
        if counts[item.topic] > 2 or publishers[item.source] > 2:
            raise ValueError("Card diversity limit")
        lengths = (("headline", 115), ("why", 280), ("caveat", 180))
        fields = {key: field(card, key, limit) for key, limit in lengths}
        visual = validate_visual(card.get("visual")) if not used_flow else None
        if visual:
            used_flow = True
        out.append({"id": key, **fields, **({"visual": visual} if visual else {})})
    deep, taught = [], set()
    for section in data["deep_dive"][:6]:
        ids = section.get("ids")
        if not isinstance(ids, list) or not ids or not set(ids) <= taken:
            raise ValueError("Deep dive must reference published card IDs")
        concept = field(section, "concept", 60)
        if not learning_history.CONCEPT_ID.fullmatch(concept) or concept in taught:
            raise ValueError("Invalid or duplicate lesson concept")
        taught.add(concept)
        lesson = {key: field(section, key, limit) for key, limit in
                  (("title", 100), ("method", 270), ("example", 300), ("check", 230))}
        if concept in known:
            advance = field(section, "advance", 220)
            if advance.casefold().strip(".… ") == known[concept].casefold().strip(".… "):
                raise ValueError("A recurring lesson needs a different takeaway")
            lesson["advance"] = advance
        deep.append({"concept": concept, **lesson, "ids": list(dict.fromkeys(ids))[:4]})
    return {"headline": field(data, "headline", 95), "deck": field(data, "deck", 195),
            "cards": out, "deep_dive": deep}


def use_model(items, previous):
    policies = (HERE / "editor_prompt.txt").read_text()
    packet = [{"id":x.id, "title":x.title, "source":x.source, "tier":x.tier,
               "topic":x.topic, "excerpt":x.excerpt, "card_eligible":card_eligible(x),
               "concept_keys":learning_history.concepts_of(x)} for x in items]
    evidence_packet = {"evidence":packet,"previous_coverage":previous}
    socket_path = os.environ.get("BRIEFING_EDITOR_SOCKET")
    if socket_path:
        data = local_editor.request(socket_path, evidence_packet)
        return validate_editorial(data, items, previous)
    token = os.environ["BRIEFING_MODEL_KEY"]
    model = os.environ["BRIEFING_MODEL"]
    endpoint = os.environ.get("BRIEFING_MODEL_BASE", "https://api.openai.com/v1").rstrip("/")
    body = json.dumps({"model":model, "response_format":{"type":"json_object"}, "messages":[
        {"role":"system", "content":policies}, {"role":"user", "content":json.dumps(evidence_packet)}
    ]}).encode()
    headers = {"authorization":"Bearer " + token, "content-type":"application/json"}
    request = Request(endpoint + "/chat/completions", data=body, headers={**OPENER, **headers})
    with urlopen(request, timeout=60) as res:
        content = res.read(1_000_001)
        if len(content) > 1_000_000:
            raise ValueError("oversized model response")
    data = json.loads(content)["choices"][0]["message"]["content"]
    return validate_editorial(json.loads(data), items, previous)


def dumps(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def parse_fixture(path):
    return [Evidence(**item) for item in json.loads(Path(path).read_text())]


def origins(items):
    found = {}
    for item in items:
        for link in item.social:
            for valid in social_links(link):
                found.setdefault(valid.rsplit("/",1)[-1], {"url":valid, "evidence_id":item.id})
    return list(found.values())[:10]


def write_issue_views(archive, destination, issue, send=False):
    archive.put_once(destination + "/issue.html", render(issue).encode(), "text/html; charset=utf-8")
    text_key = destination + "/instinct.txt"
    archive.put_once(text_key, instinct_packet(issue).encode(), "text/plain; charset=utf-8")
    if send:
        key = "issue/" + issue["day"]
        subject = f'[AI Briefing] Catch-up — {issue["day"]}'
        gmail_delivery.deliver_once(archive, gmail_delivery.GmailSender.from_env(), key,
                                    subject, archive.read(text_key).decode())
    if not issue.get("mail_delivery") or send or archive.read(f'deliveries/issue/{issue["day"]}/sent.json'):
        archive.put_once(destination + "/coverage.json", dumps(learning_history.snapshot(issue)))


def edition_due(day, first_day, interval=2):
    offset = (day - first_day).days
    return offset >= 0 and offset % interval == 0


def build_issue(args, config, archive, day, timezone_value):
    send = bool(getattr(args, "send", False))
    destination = f"issues/{day}"
    json_key = destination + "/issue.json"
    existing = archive.read(json_key)
    if existing is not None:
        write_issue_views(archive, destination, json.loads(existing), send)
        print(f"Existing issue: {destination}/issue.html")
        return
    through = datetime.combine(day + timedelta(days=1), day_time(), timezone_value).astimezone(UTC)
    if not args.fixture:
        through = min(through, datetime.now(UTC) + timedelta(seconds=1))
    start = (through.astimezone(timezone_value) - timedelta(days=30 if args.fixture else 2)).astimezone(UTC)
    prior, history = learning_history.earlier(archive, day)
    received, failed = (parse_fixture(args.fixture), []) if args.fixture else collect(config)
    selected = rank(received, config, start, through, prior)
    previous = learning_history.relevant(selected, history)
    editorial = fallback(selected)
    mode = "deterministic"
    if args.use_model and any(card_eligible(item) for item in selected):
        try:
            editorial = use_model(selected, previous)
            mode = "model"
        except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError) as failure:
            mode = "fallback_" + type(failure).__name__
    issue = {"schema_version":2, "day":day.isoformat(), "mode":mode, "editorial":editorial,
             "evidence":[asdict(item) for item in selected], "social_leads":origins(selected),
             "coverage_failures":failed, "previous_coverage":previous, "mail_delivery":send}
    archive.put_once(json_key, dumps(issue))
    winner = json.loads(archive.read(json_key))
    write_issue_views(archive, destination, winner, send)
    print(f"Issue: {destination}/issue.html ({winner['mode']}, {len(winner['editorial']['cards'])} cards)")


def launch_is_fresh(item, since, now):
    published = timestamp(item.date)
    if item.source == "Anthropic News" and published.time() == day_time():
        # A date-only publisher stamp is a calendar date. The initial observed IDs
        # distinguish historical posts from same-day announcements after activation.
        coast = ZoneInfo("America/Los_Angeles")
        today = now.astimezone(coast).date()
        return max(since.astimezone(coast).date(), today - timedelta(days=1)) <= published.date() <= today
    return max(since, now - timedelta(hours=24)) < published <= now + timedelta(minutes=5)


def send_breaking(args, config, archive, sender=None, now=None):
    now = now or datetime.now(UTC)
    received, failed = (parse_fixture(args.fixture), []) if args.fixture else collect(config, watch=True)
    sources = {spec["name"] for spec in config["feeds"] if spec.get("watch")}
    if config.get("anthropic_news"):
        sources.add("Anthropic News")
    candidates = {}
    for item in received:
        key = release_watch.flagship_key(item.url, item.title)
        if key and item.watch and item.tier == "primary" and item.source in sources:
            candidates.setdefault(item.source, {})[key] = item
    errors = []
    for source in sorted(sources - {problem["source"] for problem in failed}):
        items = candidates.get(source, {})
        marker = "watch/baselines/" + hashlib.sha256(source.encode()).hexdigest()[:16] + ".json"
        archive.put_once(marker, dumps({"started":now.isoformat(), "known":sorted(items)}))
        baseline = json.loads(archive.read(marker))
        since = timestamp(baseline["started"])
        for key, item in items.items():
            if key in baseline["known"] or not launch_is_fresh(item, since, now):
                continue
            archive.put_once(f"watch/candidates/{item.id}.json", dumps(asdict(item)))
            subject = f"[AI Alert] 🚨 {item.title}"
            body = (
                "VERIFIED BREAKING · PERSONAL AI BRIEFING\n\n"
                f"🚨 BREAKING AI: {item.title}\n"
                f"First-party source: {item.url}\n"
                f"Publisher timestamp: {item.date}\n\n"
                "Send the headline to Jason in iMessage as a separate alert, with native bold "
                "when supported. Follow it with the official source link. "
                "Use this headline and source as supplied. Record the alert as handled."
            )
            try:
                sender = sender or gmail_delivery.GmailSender.from_env()
                gmail_delivery.deliver_once(archive, sender, f"alert/{key}", subject, body)
            except (OSError, RuntimeError, KeyError, ValueError) as failure:
                errors.append(key)
                print(f"Alert {key} delivery requires attention ({type(failure).__name__})")
    if failed:
        print("Watch coverage gaps: " + ", ".join(row["source"] for row in failed))
    if errors:
        raise RuntimeError("One or more breaking alerts did not complete")


def watch(args, config, archive):
    if getattr(args, "send", False):
        send_breaking(args, config, archive)
        return
    received, failed = (parse_fixture(args.fixture), []) if args.fixture else collect(config, watch=True)
    watermark = archive.read("watch/started.json")
    supported = [item for item in received if item.watch and item.tier == "primary"]
    if failed:
        print("Watch coverage gaps: " + ", ".join(row["source"] for row in failed))
    if watermark is None:
        archive.put_once("watch/started.json", dumps({"started":datetime.now(UTC).isoformat()}))
        print("Watch initialized. Existing headlines were excluded.")
        return
    started = timestamp(json.loads(watermark)["started"])
    horizon = datetime.now(UTC) - timedelta(hours=40)
    for item in supported:
        published = timestamp(item.date)
        if published > max(started, horizon):
            if archive.put_once(f"watch/candidates/{item.id}.json", dumps(asdict(item))):
                print(f"Alert candidate: {item.title}")


def send_commissioning_test(archive, day, sender):
    packet = (HERE / "AI_Briefing_Instinct.txt").read_text(encoding="utf-8")
    label = "\n\nCOMMISSIONING TEST · This is the accepted sample, sent to verify your personal Gmail and Instinct setup.\n"
    body = packet.replace("\n\n", label + "\n", 1)
    key = f"commissioning/{day}"
    return gmail_delivery.deliver_once(archive, sender, key, "[AI Briefing] Catch-up — commissioning test", body)



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=("issue", "watch", "gmail-check", "gmail-test"))
    parser.add_argument("--config", type=Path, default=HERE / "sources.json")
    parser.add_argument("--archive", type=Path, default=Path("out"))
    parser.add_argument("--bucket", default=os.environ.get("BRIEFING_BUCKET"))
    parser.add_argument("--fixture", type=Path)
    parser.add_argument("--day", type=date.fromisoformat)
    parser.add_argument("--use-model", action="store_true")
    parser.add_argument("--send", action="store_true")
    parser.add_argument("--scheduled", action="store_true")
    args = parser.parse_args()
    if args.task == "gmail-check":
        gmail_delivery.GmailSender.from_env().prepare()
        print("Verified personal Gmail identity and Gmail send authorization.")
        return
    if (args.send or args.task == "gmail-test") and (args.fixture or args.day):
        parser.error("Live sending and commissioning tests use the current date")
    config = json.loads(args.config.read_text())
    local = ZoneInfo(os.environ.get("BRIEFING_TZ") or config["timezone"])
    day = args.day or datetime.now(local).date()
    if args.task == "issue" and args.scheduled:
        first_day = date.fromisoformat(os.environ["BRIEFING_FIRST_DAY"])
        if not edition_due(day, first_day):
            print(f"Off day: {day}. No edition sent.")
            return
    archive = Archive(args.archive, args.bucket)
    if args.task == "gmail-test":
        send_commissioning_test(archive, day, gmail_delivery.GmailSender.from_env())
        print("Commissioning email submitted to personal Gmail.")
    elif args.task == "issue":
        build_issue(args, config, archive, day, local)
    else:
        watch(args, config, archive)


if __name__ == "__main__":
    main()

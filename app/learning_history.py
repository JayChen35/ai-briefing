"""Build short editorial memory from what was published in earlier issues."""

from datetime import timedelta
import json
from pathlib import Path
import re


WINDOW = 21
PROMPT_LIMIT = 8
HERE = Path(__file__).resolve().parent
PATTERNS = {
    key: re.compile(pattern, re.IGNORECASE)
    for key, pattern in json.loads((HERE / "config/concepts.json").read_text(encoding="utf-8")).items()
}
CONCEPT_ID = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+){0,5}$")


def compact(text, limit):
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rsplit(" ", 1)[0] + "…"


def snapshot(issue):
    editorial = issue["editorial"]
    lessons = []
    for lesson in editorial["deep_dive"]:
        if "concept" in lesson:
            lessons.append({
                "concept": lesson["concept"],
                "term": compact(lesson["title"], 72),
                "takeaway": compact(lesson.get("advance") or lesson["method"], 140),
            })
    return {"day": issue["day"], "stories": [card["id"] for card in editorial["cards"]],
            "lessons": lessons}


def earlier(archive, day):
    seen, covered = set(), {}
    sample_bytes = archive.read("coverage/sample.json")
    sample = json.loads(sample_bytes) if sample_bytes else None
    for offset in range(1, WINDOW + 1):
        date = day - timedelta(days=offset)
        saved = archive.read(f"issues/{date}/coverage.json")
        if saved is None and offset <= 7:
            legacy = archive.read(f"issues/{date}/issue.json")
            if legacy:
                edition = json.loads(legacy)
                if not edition.get("mail_delivery") or archive.read(f"deliveries/issue/{date}/sent.json"):
                    saved = json.dumps(snapshot(edition))
        entry = json.loads(saved) if saved else {"stories": [], "lessons": [], "day": date.isoformat()}
        if offset <= 7:
            seen.update(entry["stories"])
        lessons = {lesson["concept"]: lesson for lesson in entry["lessons"]}
        if sample and date.isoformat() == sample["day"]:
            for lesson in sample["lessons"]:
                lessons.setdefault(lesson["concept"], lesson)
        for lesson in lessons.values():
            row = covered.setdefault(lesson["concept"], {**lesson, "last": entry["day"], "count": 0})
            row["count"] += 1
    return seen, list(covered.values())


def concepts_of(item):
    data = item.title + " " + item.excerpt
    return [key for key, pattern in PATTERNS.items() if pattern.search(data)]


def relevant(items, earlier_lessons):
    matches = set()
    for item in items:
        matches.update(concepts_of(item))
    corpus = " ".join(item.title + " " + item.excerpt for item in items).lower()
    for lesson in earlier_lessons:
        term = lesson["term"].lower()
        if term and term in corpus:
            matches.add(lesson["concept"])
    return [row for row in earlier_lessons if row["concept"] in matches][:PROMPT_LIMIT]

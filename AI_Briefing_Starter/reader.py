"""Render standalone issues using accessible, source-labeled graphics."""

from html import escape
from pathlib import Path
import re
from urllib.parse import urlsplit


TEMPLATE = Path(__file__).with_name("issue_template.html")
VIEW_LABELS = {"catch": "Catch-up", "front": "Front page"}


def text(value):
    return escape(str(value), quote=True)


PUBLISHER_MARKS = {
    "anthropic.com": ("A", "anthropic"),
    "arxiv.org": ("arX", "arxiv"),
    "metr.org": ("M", "metr"),
    "pi.website": ("π", "pi"),
    "artificialanalysis.ai": ("AA", "analysis"),
    "x.com": ("X", "social"),
}


def chip(label, url, publisher=""):
    address = urlsplit(url)
    if address.scheme not in ("http", "https") or not address.hostname:
        return text(label)
    host = address.hostname.removeprefix("www.")
    default = publisher or host
    glyph, theme = PUBLISHER_MARKS.get(host, (default[:2].upper(), "default"))
    return (f'<a class="source-chip chip-{theme}" href="{text(url)}" title="{text(default)}">'
            f'<span class="chip-mark" aria-hidden="true">{text(glyph)}</span>'
            f'<span class="chip-label">{text(label)}</span><span class="chip-arrow" aria-hidden="true">↗</span></a>')


def evidence_label(item):
    if item["tier"] == "maintainer":
        return "Project release" if "/releases/" in item["url"] else "Maintainer notes"
    return item["tier"].replace("_", " ").title()


def figure(card, item):
    visual = card.get("visual") or {}
    kind = visual.get("kind")
    if kind == "flow":
        steps = "".join(
            f'<li><strong>{text(step["label"])}</strong><span>{text(step.get("detail", ""))}</span></li>'
            for step in visual["steps"]
        )
        drawing = '<ol class="picture-flow">' + steps + '</ol>'
    elif kind == "bars":
        rows = []
        scale = visual["scale"]
        for row in visual["rows"]:
            fill = max(0, min(100, float(row["value"]) / scale * 100))
            style = f'--fill:{fill:.2f}%'
            end = " limit" if row.get("limit") else ""
            rows.append(f'<li><span>{text(row["label"])}</span><strong>{text(row["display"])}</strong>'
                        f'<span class="bar-track" aria-hidden="true"><i class="{end.strip()}" style="{style}"></i></span></li>')
        axis = f'<small class="picture-axis">{text(visual["axis"])}</small>' if visual.get("axis") else ""
        drawing = '<ul class="picture-bars">' + "".join(rows) + '</ul>' + axis
    elif kind == "timeline":
        lanes = []
        for lane in visual["lanes"]:
            tone = "hold" if lane["tone"] == "hold" else "open"
            lanes.append(f'<li><strong>{text(lane["label"])}</strong>'
                         f'<span class="lane-status {tone}">{text(lane["status"])}</span></li>')
        start, end = text(visual["start"]), text(visual["end"])
        drawing = (f'<div class="timeline-axis"><span>{start}</span><span>{end}</span></div>'
                   '<ul class="picture-timeline">' + "".join(lanes) + '</ul>')
    elif kind == "range":
        start, end = visual["min"], visual["max"]
        midpoint = 100 * (visual["value"] - start) / (end - start)
        left = 100 * (visual["low"] - start) / (end - start)
        width = 100 * (visual["high"] - visual["low"]) / (end - start)
        style = f'--left:{left:.2f}%;--range:{width:.2f}%;--mid:{midpoint:.2f}%'
        reading = f'{visual["value"]:g}× estimate · {visual["low"]:g}–{visual["high"]:g}× interval'
        drawing = (f'<strong class="range-reading">{text(reading)}</strong>'
                   f'<div class="range-track" style="{style}" aria-hidden="true"><i></i><b></b></div>'
                   f'<div class="timeline-axis"><span>{start:g}×</span><span>{end:g}×</span></div>')
    elif kind == "number":
        drawing = f'<div class="picture-number">{text(visual["display"])}</div>'
    else:
        drawing = (f'<div class="source-tile"><span>{text(evidence_label(item))}</span>'
                   f'<strong>{text(item["source"])}</strong></div>')
    title = text(visual.get("label", "")) if kind in ("flow", "bars", "timeline", "range", "number") else ""
    caption = visual.get("caption")
    label = f'<div class="picture-label">{title}</div>' if title else ""
    credit = f'<figcaption>{text(caption)}</figcaption>' if caption else ""
    return '<figure class="picture">' + label + drawing + credit + '</figure>'


def render(issue):
    lookup = {item["id"]: item for item in issue["evidence"]}
    editorial = issue["editorial"]
    cards = editorial["cards"]
    history = {entry["concept"]: entry for entry in issue.get("previous_coverage", [])}
    def source_link(key):
        item = lookup[key]
        return chip(item.get("chip_label", item["source"]), item["url"], item.get("publisher", ""))

    def story_links(card):
        keys = list(dict.fromkeys([card["id"], *card.get("related_ids", [])]))
        return '<div class="source-links">' + "".join(source_link(key) for key in keys) + '</div>'

    def card_markup(card, graphic):
        item = lookup[card["id"]]
        label = f'{text(item["topic"])} · {text(evidence_label(item))}'
        visual = figure(card, item) if graphic else ""
        return (f'<header class="card-head"><small>{label}</small><h2>{text(card["headline"])}</h2></header>{visual}'
                f'<div class="card-copy"><p>{text(card["why"])}</p><p class="note">{text(card["caveat"])}</p></div>'
                f'{story_links(card)}')

    def lesson(part):
        refs = "".join(source_link(key) for key in part["ids"])
        if "concept" not in part:
            return (f'<details><summary>{text(part["title"])}</summary>'
                    f'<p>{text(part["body"])}</p><p class="source-links">{refs}</p></details>')
        previous = history.get(part["concept"])
        continuation = (f'<p class="recap"><strong>Previously covered</strong> {text(previous["takeaway"])}</p>'
                        if previous else "")
        fields = [("How it works", part["method"]), ("Example", part["example"]), ("What to watch for", part["check"])]
        if previous and part.get("advance"):
            fields.append(("What’s new here", part["advance"]))
        steps = "".join(f'<div><dt>{label}</dt><dd>{text(value)}</dd></div>' for label, value in fields)
        return (f'<details><summary>{text(part["title"])}</summary>{continuation}'
                f'<dl>{steps}</dl><p class="source-links">{refs}</p></details>')

    def longform(view):
        lessons = "".join(lesson(part) for part in editorial["deep_dive"])
        return (f'<section class="lessons" id="{view}-deep"><h2>Deep dive</h2>'
                '<p class="quiet">Short lessons on methods, terms, and what to look for in the next result.</p>'
                + lessons + '</section>') if lessons else ""

    def catchup():
        if not cards:
            return "<p>No new items met the inclusion rules.</p>"
        all_cards, jumps = [], []
        for number, card in enumerate(cards, 1):
            key = f"catch-story-{number}"
            all_cards.append(f'<article class="catch-card" id="{key}">{card_markup(card, True)}</article>')
            jumps.append(f'<a href="#{key}" aria-label="Go to story {number}">{number}</a>')
        jump_deep = '<a class="jump-deep" href="#catch-deep">Deep dive</a>' if editorial["deep_dive"] else ""
        return ('<section aria-label="Story cards"><div class="deck-label"><h2>Story cards</h2>'
                '<span>Swipe to read</span></div><div class="deck" tabindex="0" aria-label="Swipeable story cards">'
                + "".join(all_cards) + '</div><nav class="card-nav" aria-label="Jump to a story">'
                + "".join(jumps) + jump_deep + '</nav></section>')

    def frontpage():
        if not cards:
            return "<p>No new items met the inclusion rules.</p>"
        lead = f'<article class="lead">{card_markup(cards[0], True)}</article>'
        news = "".join(f'<article>{card_markup(card, False)}</article>' for card in cards[1:])
        if not news:
            return lead
        return '<div class="front-grid">' + lead + '<aside class="around"><h2>Around the field</h2>' + news + '</aside></div>'

    def leads():
        items = []
        for post in issue.get("social_leads", []):
            url = post["url"]
            key = post["evidence_id"]
            sources = [source_link(key), *(source_link(ref) for ref in post.get("related_ids", []))]
            items.append('<li class="source-links">' + chip("X · Benchmark discussion", url, "X")
                         + "".join(sources) + '</li>')
        return ('<aside class="social"><h2>Conversation leads</h2><ul>' + "".join(items) + '</ul></aside>') if items else ""

    checkboxes, tabs, panes = [], [], []
    for view, layout in (("catch", catchup), ("front", frontpage)):
        label = VIEW_LABELS[view]
        checked = " checked" if view == "catch" else ""
        checkboxes.append(f'<input class="layout" type="radio" name="layout" aria-label="{label}" id="{view}"{checked}>')
        tabs.append(f'<label for="{view}">{label}</label>')
        deck = editorial.get("deck") or "Today’s developments in frontier models, safety, and what builders are putting to work."
        panes.append(f'<main class="pane {view}" aria-label="{label}"><div class="page"><h1>{text(editorial["headline"])}</h1>'
                     f'<p class="deck-subtitle">{text(deck)}</p>{layout()}{leads()}{longform(view)}</div></main>')

    failures = ", ".join(f["source"] for f in issue["coverage_failures"])
    extra = f" · Coverage gaps: {text(failures)}" if failures else ""
    fragments = {"DAY":text(issue["day"]), "TITLE":text(editorial["headline"]), "CHOICES":"".join(checkboxes),
                 "TABS":"".join(tabs), "PANES":"".join(panes), "EXTRA":extra}
    return re.sub(r"\{\{([A-Z]+)\}\}", lambda marker:fragments[marker[1]], TEMPLATE.read_text())


def instinct_packet(issue):
    """Provide the researched issue as a text-only brief for a private File."""

    editorial = issue["editorial"]
    lookup = {item["id"]: item for item in issue["evidence"]}

    def source_line(key):
        item = lookup[key]
        return f'Source chip · {item.get("chip_label", item["source"])} → {item["url"]}'

    instructions = (
        'Create a private, phone-first Instinct File titled “' + editorial["headline"] + '.” '
        'Use a Catch-up deck. Finish with a separate Conversation leads area followed by expandable Deep dive notes. '
        'Use the packet as the source for all story copy and data.'
    )
    frame = (
        'Use the same card frame for every slide. Set one responsive deck viewport and one card height '
        'per screen size before rendering the first slide. Keep the graphic slot, source-chip row, swipe '
        'controls or Next/Back buttons, and current-card count in the same positions. Reserve space for '
        'a two-line headline and the graphic even on short cards. Size for the longest card once. '
        'Condense the on-card readout first and put extra detail in the deep dive. If needed at large text '
        'sizes, scroll inside the card body only. Check the shortest and longest cards on a phone-sized view.'
    )
    visuals = (
        'Build the diagrams and charts in the packet as actual panels. Keep time and percentage scales, '
        'labels, and uncertainty on the graphic. A number belongs inside a timeline or chart. '
        'Put small source chips in one fixed row: publisher icon, compact publisher-and-destination label, '
        'and a small outbound indicator. Make the entire pill a link to the specified URL. '
        'Use the publisher’s recognizable favicon or wordmark when available, with initials as the fallback. '
        'Use the same chip style for public posts and their underlying evidence in Conversation leads.'
    )
    reply = (
        'In your iMessage reply, put a plain-text logline on its own line above the private File link. '
        'Use at most 28 words and name two or three concrete highlights. Use the supplied logline if present. '
        'When a packet explicitly has a verified breaking item, put a 🚨 alert first and style its headline '
        'in native bold if supported. If bold is unavailable, use 🚨 plus an uppercase BREAKING label. '
        'For a replay, keep TEST REPLAY and the original date visible in that alert.'
    )
    blocks = ["INSTINCT FILE BRIEF", instructions, "FIXED CARD FRAME", frame, "GRAPHICS AND SOURCE CHIPS", visuals,
              "IMESSAGE REPLY", reply, f'ISSUE · {issue["day"]}']
    if issue.get("logline"):
        blocks.append(f'Suggested plain-text logline:\n{issue["logline"]}')
    if issue.get("breaking"):
        alert = issue["breaking"]
        prefix = "TEST REPLAY · " if alert.get("replay") else ""
        headline = f'🚨 {prefix}BREAKING AI: {alert["headline"]} ({alert["date"]})'
        blocks.append("\n".join(["VERIFIED BREAKING · Use this exact first line and bold the alert headline.",
                                 headline, source_line(alert["evidence_id"])]))
    lead = editorial.get("deck")
    if lead:
        blocks.append(lead)
    for index, card in enumerate(editorial["cards"], start=1):
        item = lookup[card["id"]]
        visual = card.get("visual") or {}
        kind = visual.get("kind")
        if kind == "bars":
            values = " | ".join(f'{row["label"]}: {row["display"]}' for row in visual["rows"])
            art = f'Bar chart · {visual["label"]}. Scale: {visual.get("axis") or visual["scale"]}. {values}.'
        elif kind == "timeline":
            lanes = " | ".join(f'{lane["label"]}: {lane["status"]}' for lane in visual["lanes"])
            art = f'Two-lane timeline · {visual["label"]}. {visual["start"]} to {visual["end"]}, {lanes}.'
        elif kind == "range":
            art = (f'Dot-and-whisker chart · {visual["label"]}. Axis {visual["min"]:g}–{visual["max"]:g}×. '
                   f'Place the dot at {visual["value"]:g}× and the 95% confidence interval from '
                   f'{visual["low"]:g}× to {visual["high"]:g}×.')
        elif kind == "number":
            art = f'Use {visual["display"]} as a label in a relevant diagram · {visual["label"]}.'
        elif kind == "flow":
            values = " → ".join(f'{step["label"]} ({step["detail"]})' for step in visual["steps"])
            art = f'Process diagram · {visual["label"]}. {values}.'
        else:
            art = f'Simple source tile · {item["source"]}.'
        caption = (" " + visual["caption"]) if visual.get("caption") else ""
        refs = [source_line(key) for key in dict.fromkeys([card["id"], *card.get("related_ids", [])])]
        blocks.append("\n".join([f'CARD {index} · {item["topic"]} · {evidence_label(item)}',
                                card["headline"], card["why"], card["caveat"],
                                "Visual: " + art + caption, *refs]))
    if editorial["deep_dive"]:
        blocks.append("DEEP DIVE")
    for lesson in editorial["deep_dive"]:
        lines = [lesson["title"]]
        if "concept" in lesson:
            lines.extend([f'How it works: {lesson["method"]}', f'Example: {lesson["example"]}',
                          f'What to check: {lesson["check"]}'])
            if lesson.get("advance"):
                lines.append(f'What is new: {lesson["advance"]}')
        else:
            lines.append(lesson["body"])
        blocks.append("\n".join([*lines, *(source_line(key) for key in lesson["ids"])]))
    if issue.get("social_leads"):
        blocks.append("CONVERSATION LEADS · Public posts for discovery, with the underlying evidence linked separately.")
        for post in issue["social_leads"]:
            blocks.append("\n".join([f'Source chip · X · Benchmark discussion → {post["url"]}', source_line(post["evidence_id"]),
                                     *(source_line(key) for key in post.get("related_ids", []))]))
    return "\n\n".join(blocks) + "\n"

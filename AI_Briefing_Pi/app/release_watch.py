"""Restrict urgent candidates to verified first-party flagship launches."""

from html.parser import HTMLParser
import re
from urllib.parse import urljoin, urlsplit


VENDORS = {"anthropic.com":"anthropic", "openai.com":"openai"}
LAUNCHES = {
    "anthropic": re.compile(r"^(?:introducing|releasing|launching|announcing) (?:the )?Claude (?:Opus|Sonnet) \d+(?:\.\d+)?\b", re.I),
    "openai": re.compile(r"^(?:introducing|releasing|launching|announcing) (?:OpenAI )?(?:GPT[- ]?\d+(?:\.\d+)?|o\d+)\b", re.I),
}
MINOR = re.compile(r"\b(?:mini|nano|haiku|preview|beta|retiring|deprecation|pricing|pro|instant|thinking|chat|codex|realtime|audio|voice|search|embedding|image|transcribe|enterprise|health|update|updates|with|for)\b", re.I)
MODEL = re.compile(r"\b(?:Claude (?:Opus|Sonnet) \d+(?:\.\d+)?|GPT[- ]?\d+(?:\.\d+)?|o\d+)\b", re.I)


def flagship_key(url, title):
    addr = urlsplit(url)
    host = (addr.hostname or "").removeprefix("www.")
    vendor = VENDORS.get(host)
    clean = " ".join(title.split())
    if addr.scheme != "https" or not vendor or not LAUNCHES[vendor].search(clean) or MINOR.search(clean):
        return None
    models = MODEL.findall(clean)
    if vendor == "anthropic":
        keys = {model.split()[-1] for model in models}
    else:
        keys = {model.casefold().replace(" ", "-") for model in models}
    return vendor + "-" + "-".join(sorted(keys))


class LinkIndex(HTMLParser):
    def __init__(self, origin):
        super().__init__(convert_charrefs=True)
        self.origin = origin
        self.urls = {}
        self.current = None
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.current = urljoin(self.origin, dict(attrs).get("href", ""))
            self.parts = []

    def handle_data(self, data):
        if self.current:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag != "a" or not self.current:
            return
        href = self.current
        if urlsplit(href).path != urlsplit(self.origin).path:
            # Find the complete headline on the linked page before classifying it.
            candidate = " ".join(" ".join(self.parts).split())
            host = (urlsplit(href).hostname or "").removeprefix("www.")
            if host == "anthropic.com" and LAUNCHES["anthropic"].search(candidate):
                self.urls.setdefault(href, None)
        self.current = None


class Article(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_title = False
        self.title = []
        self.published = None
        self.description = ""
        self.parts = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "h1":
            self.in_title = True
        if tag == "meta":
            name = attrs.get("property") or attrs.get("name")
            if name in ("article:published_time", "datePublished"):
                self.published = attrs.get("content")
            if name == "description":
                self.description = attrs.get("content", "")

    def handle_endtag(self, tag):
        if tag == "h1":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title.append(data)
        if len(self.parts) < 450:
            self.parts.append(data)

    def visible_date(self):
        page = " ".join(" ".join(self.parts).split())
        match = re.search(r"\bPublished\s+([A-Z][a-z]{2,8} \d{1,2}, \d{4})\b", page)
        if match:
            from datetime import datetime
            for form in ("%b %d, %Y", "%B %d, %Y"):
                try:
                    return datetime.strptime(match[1], form).date().isoformat()
                except ValueError:
                    pass
        return None


def anthropic_items(fetch, make_evidence):
    origin = "https://www.anthropic.com/news"
    index = LinkIndex(origin)
    index.feed(fetch(origin).decode(errors="replace"))
    for url in list(index.urls)[:4]:
        article = Article()
        article.feed(fetch(url).decode(errors="replace"))
        title = " ".join(" ".join(article.title).split())
        if not flagship_key(url, title):
            continue
        published = article.published or article.visible_date()
        if published:
            item = make_evidence(title, url, published, "Anthropic News", "primary", "Frontier",
                                 article.description, True)
            if item:
                yield item

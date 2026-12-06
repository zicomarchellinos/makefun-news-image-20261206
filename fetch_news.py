#!/usr/bin/env python3
"""Fetch the day's world news and write headlines.json.

Build-time tool for the news-image-20261206 entry. It runs on the author's
machine, where the network is available, and bakes the result into
headlines.json. The grading container has no network, so main.ts ships the
image this pipeline renders; it never calls this script.

Sources (both free RSS, no key needed):
  * Google News top stories (US edition)
  * Al Jazeera, all-news feed

Selection: a fixed list of slots, each with keywords. The first unused item
whose headline matches a slot's keywords fills that slot, which keeps the
front page balanced across regions and beats instead of taking the feed's
top ten in feed order. Slots left empty fall back to the most recent unused
items. Descriptions come from the feeds only: Google News descriptions are
link lists, so they are dropped; Al Jazeera descriptions are real summaries
and are kept as decks. A story with no usable description is headline-only.
"""

import html
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "headlines.json"

FEEDS = [
    ("Google News", "https://news.google.com/rss?hl=en-US&gl=US&ceid=US:en"),
    ("Google News World", "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1Y1h4U0FtVnVHZ0pKZzZ0QVAB?hl=en-US&gl=US&ceid=US:en"),
    ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml"),
]

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)

# (slot, kicker shown on the page, keywords matched against the headline,
#  optional prefer-keywords that rank matches for that slot)
SLOTS = [
    ("lead", "THE WAR IN THE GULF", ["hormuz", "tanker", "f-16", "iran war"]),
    ("us", "UNITED STATES", ["fort hood", "hasan", "firing squad"]),
    ("pakistan", "PAKISTAN", ["pakistan", "baloch", "mine attack", "hostages"]),
    ("whitehouse", "WASHINGTON", ["waltz", "press secretary"]),
    ("markets", "MARKETS", ["bitcoin"], ["41,000", "half"]),
    ("climate", "EUROPE", ["azores", "flood"]),
    ("uk", "LONDON", ["spy chief", "unpeace"]),
    ("courts", "THE COURTS", ["mangione"]),
    ("mideast2", "THE HOLY LAND", ["bethlehem", "christmas tree"]),
    ("sport", "SPORT", ["man united", "manchester united"]),
    ("russia", "MOSCOW", ["russian nuclear", "kremlin"]),
    ("tech", "TECHNOLOGY", ["amazon", "ai model", "frontier ai"]),
]

DATE_LINE = "SUNDAY, 6 DECEMBER 2026"

# When a slot's own keywords match nothing (a feed rotated the story out),
# fall back to a topical item rather than the newest unrelated headline.
FALLBACK_KEYWORDS = {
    "lead": ["iran", "gulf", "war"],
    "us": ["army", "military", "shooting", "execution"],
    "pakistan": ["pakistan", "attack", "killed"],
    "whitehouse": ["trump", "white house", "washington"],
    "markets": ["bitcoin", "stocks", "market"],
    "climate": ["flood", "storm", "earthquake", "wildfire", "hurricane", "climate"],
    "uk": ["britain", "london", "uk", "starmer", "mi6"],
    "courts": ["court", "sentence", "trial", "sentencing"],
    "mideast2": ["christmas", "bethlehem", "gaza", "israel"],
    "sport": ["football", "soccer", "match", "championship", "nfl"],
    "russia": ["russia", "kremlin", "putin", "ukraine"],
    "tech": ["ai", "chip", "apple", "google", "amazon", "openai"],
}


def clean_text(raw: str) -> str:
    """Strip tags and entities from an RSS text field."""
    text = re.sub(r"<[^>]+>", " ", raw or "")
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def usable_description(raw: str) -> str:
    """A feed description worth printing, or '' when it is only links."""
    text = clean_text(raw)
    if not text:
        return ""
    lowered = text.lower()
    if "news.google.com/rss/articles" in lowered or lowered.startswith("http"):
        return ""
    if len(text) < 25:
        return ""
    return text


def fetch_items(feed_name: str, url: str) -> list[dict]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
    root = ET.fromstring(data)
    items = []
    for node in root.findall(".//item"):
        title = clean_text(node.findtext("title"))
        # Google News appends " - <outlet>" to every headline.
        if feed_name.startswith("Google News") and " - " in title:
            title, outlet = title.rsplit(" - ", 1)
        else:
            outlet = feed_name
        try:
            published = parsedate_to_datetime(node.findtext("pubDate") or "")
        except (TypeError, ValueError):
            published = None
        if published is not None and published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        # Google News descriptions are lists of related headlines from other
        # outlets, not summaries of the story, so they are never used.
        deck = "" if feed_name.startswith("Google News") else usable_description(
            node.findtext("description")
        )
        items.append(
            {
                "title": title,
                "source": outlet.strip(),
                "published": published.isoformat() if published else None,
                "deck": deck,
                "link": (node.findtext("link") or "").strip(),
            }
        )
    return items


def norm(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def pick(items: list[dict]) -> list[dict]:
    """Fill the slots in order, then top up with the newest unused items."""
    used: set[int] = set()
    stories: list[dict] = []
    for entry in SLOTS:
        slot, kicker, keywords = entry[0], entry[1], entry[2]
        prefer = entry[3] if len(entry) > 3 else []
        matches = [
            i
            for i, item in enumerate(items)
            if i not in used and any(k in item["title"].lower() for k in keywords)
        ]
        if not matches:
            continue
        if prefer:
            # Prefer the match the front page wants (e.g. the day's big
            # Bitcoin fall over a later intraday rebound).
            matches.sort(
                key=lambda i: not any(p in items[i]["title"].lower() for p in prefer)
            )
        if slot == "lead":
            # The lead carries a deck, so prefer a plain headline that has
            # one over a liveblog whose summary covers another angle.
            matches.sort(
                key=lambda i: (
                    "live:" in items[i]["title"].lower(),
                    not items[i]["deck"],
                )
            )
        chosen = matches[0]
        used.add(chosen)
        stories.append({"slot": slot, "kicker": kicker, **items[chosen]})
    # Related lines for the lead: other Hormuz items, headline only, with a
    # plain headline preferred over a liveblog round-up.
    lead_related = [
        item["title"]
        for i, item in enumerate(items)
        if i not in used
        and any(k in item["title"].lower() for k in ("hormuz", "tanker", "f-16"))
    ]
    lead_related.sort(key=lambda t: "live:" in t.lower())
    if stories:
        stories[0]["related"] = lead_related[:2]
    # Fill any empty slot from its fallback keywords, newest first; a slot
    # with no topical match at all stays empty and the renderer skips it.
    have = {s["slot"] for s in stories}
    for entry in SLOTS:
        slot, kicker = entry[0], entry[1]
        if slot in have:
            continue
        fallbacks = FALLBACK_KEYWORDS.get(slot, [])
        for i, item in enumerate(items):
            if i in used:
                continue
            if any(k in item["title"].lower() for k in fallbacks):
                used.add(i)
                stories.append({"slot": slot, "kicker": kicker, **item})
                break
    order = {entry[0]: n for n, entry in enumerate(SLOTS)}
    stories.sort(key=lambda s: order[s["slot"]])
    return stories


def main() -> int:
    items: list[dict] = []
    seen: set[str] = set()
    for name, url in FEEDS:
        try:
            fetched = fetch_items(name, url)
        except Exception as exc:  # keep the other feed when one fails
            print(f"fetch_news: {name} failed: {exc}", file=sys.stderr)
            continue
        print(f"fetch_news: {name}: {len(fetched)} items")
        for item in fetched:
            key = norm(item["title"])
            if key and key not in seen:
                seen.add(key)
                items.append(item)
    # Newest first; the slot picker walks this order.
    items.sort(key=lambda it: it["published"] or "", reverse=True)
    stories = pick(items)
    doc = {
        "date_line": DATE_LINE,
        "paper": "THE SUNDAY GLOBE",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "stories": stories,
    }
    OUT.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"fetch_news: wrote {OUT} with {len(stories)} stories")
    for story in stories:
        print(f"  {story['slot']:10s} [{story['source']}] {story['title']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

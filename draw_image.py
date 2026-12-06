#!/usr/bin/env python3
"""Render headlines.json as a 1024x1024 newspaper front page, entry.png.

Build-time tool for the news-image-20261206 entry: it reads the baked
headlines.json (written by fetch_news.py at build time) and draws the front
page with Pillow. It needs no network and is deterministic: the same
headlines.json always renders the same PNG bytes, so main.ts can ship the
baked image and reproduce it exactly.

Layout, top to bottom: masthead with the paper's name and the date line,
the lead story full width, six stories in two columns, three short items
across, two more half-width items, then a markets line and a sources
footer. Everything is measured with the real fonts before it is drawn, and
any headline longer than its box is cut with an ellipsis rather than
overflowing. Each story's outlet is folded into its kicker line, which
keeps the page compact enough for twelve stories in 1024 pixels.
"""

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
DATA = HERE / "headlines.json"
OUT = HERE / "entry.png"

W = H = 1024
PAPER = (251, 247, 238)
INK = (22, 20, 18)
RED = (158, 27, 27)
GREY = (96, 91, 82)
RULE = (74, 68, 58)

FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
SERIF = "DejaVuSerif.ttf"
SERIF_BOLD = "DejaVuSerif-Bold.ttf"
SERIF_ITALIC = "DejaVuSerif-Italic.ttf"
SANS = "DejaVuSans.ttf"
SANS_BOLD = "DejaVuSans-Bold.ttf"

MARGIN = 36
CONTENT_W = W - 2 * MARGIN

# Long outlet names are shortened the way a newspaper would in a kicker.
SHORT_SOURCE = {
    "The New York Times": "NYT",
    "The Motley Fool": "Motley Fool",
    "Euronews.com": "Euronews",
}


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    path = FONT_DIR / name
    if path.exists():
        return ImageFont.truetype(str(path), size)
    return ImageFont.truetype(str(FONT_DIR / SANS), size)


def wrap(draw: ImageDraw.ImageDraw, text: str, fnt, width: int) -> list[str]:
    """Greedy word wrap of text to the given pixel width."""
    lines: list[str] = []
    for paragraph in text.split("\n"):
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        line = words[0]
        for word in words[1:]:
            trial = line + " " + word
            if draw.textlength(trial, font=fnt) <= width:
                line = trial
            else:
                lines.append(line)
                line = word
        lines.append(line)
    return lines


def fit(draw: ImageDraw.ImageDraw, text: str, fnt, width: int, max_lines: int) -> list[str]:
    """Wrap text and cut it to max_lines, ending the last line with ..."""
    lines = wrap(draw, text, fnt, width)
    if len(lines) <= max_lines:
        return lines
    lines = lines[:max_lines]
    last = lines[-1]
    while last and draw.textlength(last + "...", font=fnt) > width:
        last = last.rsplit(" ", 1)[0] if " " in last else last[:-1]
    lines[-1] = last + "..."
    return lines


def line_step(draw: ImageDraw.ImageDraw, fnt, leading: int) -> int:
    box = draw.textbbox((0, 0), "Ag", font=fnt)
    return box[3] - box[1] + leading


def draw_lines(draw, x, y, lines, fnt, fill, leading):
    step = line_step(draw, fnt, leading)
    for line in lines:
        draw.text((x, y), line, font=fnt, fill=fill)
        y += step
    return y


def tracked_w(draw, text, fnt, tracking):
    return sum(draw.textlength(ch, font=fnt) + tracking for ch in text) - tracking


def draw_tracked(draw, x, y, text, fnt, fill, tracking):
    for ch in text:
        draw.text((x, y), ch, font=fnt, fill=fill)
        x += draw.textlength(ch, font=fnt) + tracking
    return x


def draw_kicker(draw, x, y, kicker, source, width, size=13):
    """Kicker plus outlet on one line, shrinking until it fits the box."""
    text = kicker + "  —  " + SHORT_SOURCE.get(source, source)
    for fsize, tracking in ((size, 2), (size - 1, 1), (size - 2, 0)):
        fnt = font(SANS_BOLD, fsize)
        if tracked_w(draw, text, fnt, tracking) <= width:
            draw_tracked(draw, x, y, text, fnt, RED, tracking)
            return y + line_step(draw, fnt, 4)
    # Last resort: shorten the outlet itself.
    fnt = font(SANS_BOLD, size - 2)
    text = kicker + "  —  " + SHORT_SOURCE.get(source, source)[:12]
    draw.text((x, y), text, font=fnt, fill=RED)
    return y + line_step(draw, fnt, 4)


def hrule(draw, x, y, width, weight=1):
    draw.rectangle([x, y, x + width - 1, y + weight - 1], fill=RULE)


def vrule(draw, x, y, height, weight=1):
    draw.rectangle([x, y, x + weight - 1, y + height - 1], fill=RULE)


def story_by_slot(stories, slot):
    for story in stories:
        if story["slot"] == slot:
            return story
    return None


def draw_masthead(draw, paper, date_line):
    """Name, dateline, and the thick rule under it. Returns y."""
    # The nameplate is letterspaced like a printed newspaper's name: the
    # extra air between capitals is what makes it read as a title, not a
    # headline. Tracking 2 keeps it inside the content width at 74pt.
    name_fnt = font(SERIF_BOLD, 74)
    name_w = tracked_w(draw, paper, name_fnt, 2)
    y = 22
    draw_tracked(draw, (W - name_w) // 2, y, paper, name_fnt, INK, 2)
    y += 92
    hrule(draw, MARGIN, y, CONTENT_W, 1)
    y += 7
    date_fnt = font(SANS_BOLD, 20)
    draw_tracked(draw, MARGIN, y, date_line, date_fnt, INK, 1)
    right = "WORLD EDITION"
    right_w = tracked_w(draw, right, date_fnt, 1)
    draw_tracked(draw, W - MARGIN - right_w, y, right, date_fnt, INK, 1)
    y += 28
    hrule(draw, MARGIN, y, CONTENT_W, 3)
    return y + 10


def draw_lead(draw, story, y):
    """Full-width lead story. Returns the y below it."""
    x = MARGIN
    y = draw_kicker(draw, x, y, story["kicker"], story["source"], CONTENT_W, size=16)
    y += 2
    head_fnt = font(SERIF_BOLD, 38)
    lines = fit(draw, story["title"], head_fnt, CONTENT_W, 2)
    y = draw_lines(draw, x, y, lines, head_fnt, INK, 6)
    y += 6
    if story.get("deck"):
        deck_fnt = font(SERIF, 19)
        deck = fit(draw, story["deck"], deck_fnt, CONTENT_W, 2)
        y = draw_lines(draw, x, y, deck, deck_fnt, INK, 4)
        y += 4
    rel_fnt = font(SANS, 15)
    for related in story.get("related", [])[:1]:
        line = fit(draw, "\u25b8  " + related, rel_fnt, CONTENT_W, 1)[0]
        draw.text((x, y), line, font=rel_fnt, fill=GREY)
        y += 21
    hrule(draw, MARGIN, y, CONTENT_W, 1)
    return y + 12


def draw_column_story(draw, story, x, y, width, head_size=21, max_head=3, max_deck=3):
    """One story inside a column or a half-width box. Returns y below it."""
    y = draw_kicker(draw, x, y, story["kicker"], story["source"], width, size=13)
    y += 2
    head_fnt = font(SERIF_BOLD, head_size)
    lines = fit(draw, story["title"], head_fnt, width, max_head)
    y = draw_lines(draw, x, y, lines, head_fnt, INK, 4)
    y += 4
    if story.get("deck") and max_deck:
        deck_fnt = font(SERIF, 16)
        deck = fit(draw, story["deck"], deck_fnt, width, max_deck)
        y = draw_lines(draw, x, y, deck, deck_fnt, INK, 3)
        y += 3
    return y


def draw_footer(draw, stories, y):
    """Sources line, then the paper's closing line. Returns y below it."""
    hrule(draw, MARGIN, y, CONTENT_W, 3)
    y += 8
    seen: list[str] = []
    for story in stories:
        short = SHORT_SOURCE.get(story["source"], story["source"])
        if short not in seen:
            seen.append(short)
    src_fnt = font(SANS, 12)
    sources = "Sources: " + "  ·  ".join(seen)
    line = fit(draw, sources, src_fnt, CONTENT_W, 1)[0]
    draw.text((MARGIN, y), line, font=src_fnt, fill=GREY)
    y += 16
    close_fnt = font(SANS_BOLD, 12)
    close = "THE SUNDAY GLOBE  —  NEWS OF SUNDAY, 6 DECEMBER 2026"
    close_w = tracked_w(draw, close, close_fnt, 1)
    draw_tracked(draw, (W - close_w) // 2, y, close, close_fnt, INK, 1)
    return y + 14


def main() -> None:
    doc = json.loads(DATA.read_text(encoding="utf-8"))
    stories = doc["stories"]
    img = Image.new("RGB", (W, H), PAPER)
    draw = ImageDraw.Draw(img)

    y = draw_masthead(draw, doc["paper"], doc["date_line"])
    y = draw_lead(draw, story_by_slot(stories, "lead"), y)

    # Two columns of three stories, with a hairline between them.
    col_w = (CONTENT_W - 28) // 2
    left_x, right_x = MARGIN, MARGIN + col_w + 28
    left_slots = ["us", "pakistan", "whitehouse"]
    right_slots = ["markets", "climate", "uk"]
    col_top = y
    ly = col_top
    for slot in left_slots:
        story = story_by_slot(stories, slot)
        if story is None:
            continue
        ly = draw_column_story(draw, story, left_x, ly, col_w)
        if slot != left_slots[-1]:
            hrule(draw, left_x, ly + 2, col_w, 1)
            ly += 10
    ry = col_top
    for slot in right_slots:
        story = story_by_slot(stories, slot)
        if story is None:
            continue
        ry = draw_column_story(draw, story, right_x, ry, col_w)
        if slot != right_slots[-1]:
            hrule(draw, right_x, ry + 2, col_w, 1)
            ry += 10
    col_bottom = max(ly, ry)
    vrule(draw, MARGIN + col_w + 14, col_top, col_bottom - col_top, 1)
    y = col_bottom + 2
    hrule(draw, MARGIN, y, CONTENT_W, 1)
    y += 10

    # Three short items across.
    third_w = (CONTENT_W - 2 * 24) // 3
    row_top = y
    ends = []
    for i, slot in enumerate(["courts", "mideast2", "sport"]):
        story = story_by_slot(stories, slot)
        if story is None:
            continue
        tx = MARGIN + i * (third_w + 24)
        ends.append(
            draw_column_story(
                draw, story, tx, row_top, third_w,
                head_size=18, max_head=3, max_deck=4,
            )
        )
    y = max(ends) + 2
    hrule(draw, MARGIN, y, CONTENT_W, 1)
    y += 10

    # Two half-width items.
    half_w = (CONTENT_W - 28) // 2
    ends = []
    for i, slot in enumerate(["russia", "tech"]):
        story = story_by_slot(stories, slot)
        if story is None:
            continue
        tx = MARGIN + i * (half_w + 28)
        ends.append(
            draw_column_story(
                draw, story, tx, y, half_w,
                head_size=19, max_head=4, max_deck=0,
            )
        )
    y = max(ends) + 2

    y = draw_footer(draw, stories, y)
    if y > H - 8:
        raise SystemExit(f"draw_image: layout overflowed by {y - (H - 8)}px")
    img.save(OUT, format="PNG")
    print(f"draw_image: wrote {OUT} ({OUT.stat().st_size} bytes, {W}x{H})")


if __name__ == "__main__":
    main()

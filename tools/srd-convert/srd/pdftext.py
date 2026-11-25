"""Turns SRD pages into a stream of styled lines.

The SRD is an InDesign export. Its content stream is already in reading order (column one,
column two, then full-width tables), but span bounding boxes are unreliable: body text in
Cambria reports boxes ~30pt above where it is drawn. Baselines (`origin`) are correct, so
everything here works from those.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[3]
SRD_PDF = ROOT / "sources" / "SRD_CC_v5.2.1.pdf"

FOOTER_Y = 735  # running footer: "System Reference Document 5.2.1" and the page number


@dataclass
class Span:
    text: str
    font: str
    size: float
    x: float
    y: float  # baseline
    x1: float

    @property
    def bold(self) -> bool:
        return "Bold" in self.font or "SemiBold" in self.font

    @property
    def italic(self) -> bool:
        return "Italic" in self.font

    @property
    def sans(self) -> bool:
        return self.font.startswith("GillSans")


@dataclass
class Line:
    page: int
    spans: list[Span] = field(default_factory=list)

    @property
    def x(self) -> float:
        return self.spans[0].x

    @property
    def x1(self) -> float:
        return self.spans[-1].x1

    @property
    def y(self) -> float:
        return self.spans[0].y

    @cached_property
    def text(self) -> str:
        return clean("".join(s.text for s in self.spans))

    @property
    def size(self) -> float:
        # Small caps headings mix 12pt capitals with 8.4pt lower case: report the largest.
        return max(s.size for s in self.spans)

    @property
    def font(self) -> str:
        return self.spans[0].font

    @property
    def sans(self) -> bool:
        return all(s.sans for s in self.spans if s.text.strip())

    @property
    def heading_level(self) -> int | None:
        """1–5 for GillSans SemiBold headings, by size; None for anything else."""
        if not self.sans or not all(s.bold for s in self.spans if s.text.strip()):
            return None
        size = self.size
        if size >= 25:
            return 1
        if size >= 17:
            return 2
        if size >= 13.5:
            return 3
        if size >= 11.5:
            return 4
        if 10.3 <= size <= 10.7:
            return 5  # table titles, "Core Barbarian Traits"
        return None

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<p{self.page} {self.x:.0f},{self.y:.0f} {self.size:.1f} {self.font} {self.text!r}>"


_SPACES = re.compile(r"[ \t ]+")


def clean(text: str) -> str:
    text = text.replace("­", "").replace("\t", " ")
    return _SPACES.sub(" ", text)


class Document:
    def __init__(self, path: Path = SRD_PDF):
        self.doc = pymupdf.open(path)

    def toc(self) -> list[tuple[int, str, int]]:
        return [(lvl, title, page) for lvl, title, page in self.doc.get_toc()]

    def lines(self, first: int, last: int) -> list[Line]:
        """Lines of pages first..last (1-based, inclusive), in reading order."""
        out: list[Line] = []
        for pno in range(first, last + 1):
            out.extend(self._page_lines(pno))
        return out

    def _page_lines(self, pno: int) -> list[Line]:
        page = self.doc[pno - 1]
        spans: list[Span] = []
        for block in page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]:
            for line in block.get("lines", []):
                for s in line["spans"]:
                    if not s["text"]:
                        continue
                    x, y = s["origin"]
                    if y > FOOTER_Y:
                        continue
                    spans.append(Span(s["text"], s["font"], round(s["size"], 1), x, y, s["bbox"][2]))
        lines: list[Line] = []
        for s in spans:
            last = lines[-1].spans[-1] if lines else None
            # Same baseline (small caps sit ~3pt apart in bbox but share it) and continuing
            # to the right: part of the same line.
            if last is not None and abs(s.y - last.y) < 1.5 and s.x >= last.x - 0.5:
                lines[-1].spans.append(s)
            else:
                lines.append(Line(pno, [s]))
        return reading_order([ln for ln in lines if ln.text.strip()])


GUTTER = 297.0  # the page is 594pt wide, two columns


def reading_order(lines: list[Line]) -> list[Line]:
    """Column one then column two, in bands separated by full-width elements.

    The content stream is *usually* in reading order, but anchored frames (stat blocks inside
    spells, some sidebars) are emitted after both columns, so order is rebuilt from geometry.
    A full-width element is anything crossing the gutter (tables, chapter titles); a table's
    title, the line right above it, travels with it.
    """
    wide = [ln.x < GUTTER - 10 and ln.x1 > GUTTER + 20 for ln in lines]
    # Header rows and the title of a full-width table are narrow lines just above it: pull
    # them into the band, nearest first, until the gap gets too big.
    changed = True
    while changed:
        changed = False
        tops = [ln.y for k, ln in enumerate(lines) if wide[k]]
        for k, ln in enumerate(lines):
            if wide[k] or not (ln.heading_level == 5 or (ln.sans and ln.size <= 9.5 and ln.heading_level is None)):
                continue
            if any(0 < t - ln.y <= 22 for t in tops) and ln.heading_level == 5 or any(
                0 < t - ln.y <= 16 for t in tops
            ) and all(s.size == 9.2 for s in ln.spans if s.text.strip()):
                wide[k] = changed = True
    # Bands: maximal y-ranges of wide lines; everything else falls between them.
    wide_ys = sorted(ln.y for k, ln in enumerate(lines) if wide[k])
    bands: list[tuple[float, float]] = []
    for y in wide_ys:
        if bands and y - bands[-1][1] < 40:
            bands[-1] = (bands[-1][0], y)
        else:
            bands.append((y, y))

    def key(item: tuple[int, Line]) -> tuple:
        k, ln = item
        for b, (top, bottom) in enumerate(bands):
            if top - 0.5 <= ln.y <= bottom + 0.5:
                return (2 * b + 1, 0, ln.y, ln.x)
        above = sum(1 for _, bottom in bands if bottom < ln.y)
        column = 0 if ln.x < GUTTER else 1
        return (2 * above, column, ln.y, ln.x)

    ordered = [ln for _, ln in sorted(enumerate(lines), key=key)]
    # Lines on the same baseline within a column stay left to right.
    return ordered

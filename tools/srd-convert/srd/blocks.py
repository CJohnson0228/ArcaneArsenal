"""Groups styled lines into headings, paragraphs, bullet items and tables.

Text is rendered as a small Markdown subset that every client renders the same way:
paragraphs separated by a blank line, `- ` bullets, `***Run-in heading.***`, `*italic*`,
`**bold**`. Tables stay structured (see `Table`).
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from .pdftext import Line, Span, clean

# --------------------------------------------------------------------------- hyphenation


class Hyphens:
    """Decides whether a hyphen at the end of a line is a real hyphen or a line-break one.

    InDesign breaks words with an ordinary "-", so "dam-" + "age" and "5-foot-" + "radius"
    look alike. The rest of the document settles it: if the hyphenated form appears in the
    middle of a line somewhere, the hyphen is real.
    """

    # Real hyphens at a line break that the rest of the document gives no evidence for.
    # Found by listing every joined word whose solid form never appears elsewhere.
    KEEP = {"long-dead", "nine-course"}

    WORD = re.compile(r"[A-Za-z0-9’'][A-Za-z0-9’'\-]*")

    def __init__(self, lines: list[Line]):
        self.words: Counter[str] = Counter()
        for ln in lines:
            words = self.WORD.findall(ln.text)
            # The last word of a line may be broken, so it doesn't count as evidence.
            for w in words[:-1] if ln.text.rstrip().endswith("-") else words:
                self.words[w.lower().strip("-")] += 1

    def join(self, left: str, right: str) -> str:
        """`left` ends with "-"; `right` is the next line."""
        head = self.WORD.findall(left)
        tail = self.WORD.findall(right)
        if not head or not tail:
            return left + right
        a = head[-1].rstrip("-").lower()
        b = tail[0].lower()
        hyphenated, solid = f"{a}-{b}", f"{a}{b}"
        keep = (
            a[-1:].isdigit()
            or hyphenated in self.KEEP
            or right[:1].isupper()
            or self.words[hyphenated] > self.words[solid]
            or (self.words[hyphenated] == self.words[solid] == 0 and "-" in a)
        )
        return left + right if keep else left[:-1] + right


# --------------------------------------------------------------------------- blocks


@dataclass
class Run:
    text: str
    bold: bool = False
    italic: bool = False

    def markdown(self) -> str:
        t = self.text
        if not t.strip() or not (self.bold or self.italic):
            return t
        lead = t[: len(t) - len(t.lstrip())]
        trail = t[len(t.rstrip()) :]
        mark = "***" if self.bold and self.italic else "**" if self.bold else "*"
        return f"{lead}{mark}{t.strip()}{mark}{trail}"


@dataclass
class Paragraph:
    runs: list[Run] = field(default_factory=list)
    bullet: bool = False
    page: int = 0

    @property
    def text(self) -> str:
        return clean("".join(r.text for r in self.runs)).strip()

    def markdown(self) -> str:
        merged: list[Run] = []
        for r in self.runs:
            if merged and (merged[-1].bold, merged[-1].italic) == (r.bold, r.italic):
                merged[-1] = Run(merged[-1].text + r.text, r.bold, r.italic)
            else:
                merged.append(Run(r.text, r.bold, r.italic))
        body = clean("".join(r.markdown() for r in merged)).strip()
        return f"- {body}" if self.bullet else body

    @property
    def lead(self) -> str | None:
        """The run-in heading ("Damage Resistance.") if the paragraph starts with one."""
        runs = [r for r in self.runs if r.text.strip()]
        if len(runs) < 2:
            return None
        first = runs[0]
        text = first.text.strip()
        # Bold (PDF) or italic (Markdown) run-ins; an italic tagline isn't one because it
        # doesn't end with a period and has nothing after it.
        if first.bold or (first.italic and text.endswith((".", ":"))):
            return text.rstrip(".:")
        return None

    def after_lead(self) -> str:
        """Markdown of the paragraph without its run-in heading."""
        runs = list(self.runs)
        while runs and not runs[0].text.strip():
            runs.pop(0)
        if runs and self.lead is not None:
            runs.pop(0)
        return Paragraph(runs, self.bullet, self.page).markdown()


@dataclass
class Heading:
    level: int
    text: str
    page: int


@dataclass
class Table:
    title: str | None
    header: list[str]
    rows: list[list[str]]
    page: int

    def column(self, name: str) -> list[str]:
        i = self.header.index(name)
        return [r[i] for r in self.rows]

    def as_dicts(self) -> list[dict[str, str]]:
        return [dict(zip(self.header, r)) for r in self.rows]


@dataclass
class Sidebar:
    title: str
    paragraphs: list[Paragraph]
    page: int

    def markdown(self) -> str:
        return "\n\n".join(p.markdown() for p in self.paragraphs)


Block = Heading | Paragraph | Table | Sidebar

SIDEBAR_SIZES = (9.0, 7.7, 11.0)


def is_sidebar_line(ln: Line) -> bool:
    spans = [s for s in ln.spans if s.text.strip()]
    return bool(spans) and all(s.sans and s.size in SIDEBAR_SIZES for s in spans)


def _is_sidebar_title(ln: Line) -> bool:
    return all("SC700" in s.font for s in ln.spans if s.text.strip())

TABLE_SIZES = (9.2, 9.5)
BODY_STEP = 12.0  # baseline-to-baseline distance inside a paragraph


def is_table_line(ln: Line) -> bool:
    return ln.sans and ln.heading_level is None and all(
        s.size in TABLE_SIZES for s in ln.spans if s.text.strip()
    )


def build(lines: list[Line], hyphens: Hyphens, sidebars: bool = True) -> list[Block]:
    blocks: list[Block] = []
    i = 0
    prev: Line | None = None
    # A full-width table can sit in the middle of a sentence: remember the paragraph it
    # interrupted so the text after the table can rejoin it.
    interrupted: Paragraph | None = None
    while i < len(lines):
        ln = lines[i]
        level = ln.heading_level
        if level is not None:
            text = ln.text.strip()
            # Headings that wrap ("Barbarian Subclass:" / "Path of the Berserker").
            while (
                i + 1 < len(lines)
                and lines[i + 1].heading_level == level
                and 0 < lines[i + 1].y - ln.y < ln.size * 1.4
                and abs(lines[i + 1].x - ln.x) < 2
            ):
                i += 1
                ln = lines[i]
                text = f"{text} {ln.text.strip()}"
            blocks.append(Heading(level, clean(text).strip(), ln.page))
            prev = None
            i += 1
            continue
        if sidebars and is_sidebar_line(ln):
            j = i
            while j < len(lines) and is_sidebar_line(lines[j]):
                j += 1
            chunk = lines[i:j]
            title = clean(" ".join(x.text for x in chunk if _is_sidebar_title(x))).strip()
            body = [x for x in chunk if not _is_sidebar_title(x)]
            paras = [b for b in build(body, hyphens, sidebars=False) if isinstance(b, Paragraph)]
            side = Sidebar(title, paras, ln.page)
            last = blocks[-1] if blocks else None
            if isinstance(last, Paragraph) and last.text[-1:] not in ".:!?”)":
                interrupted = last
                blocks.insert(len(blocks) - 1, side)
            else:
                blocks.append(side)
            prev = None
            i = j
            continue
        if is_table_line(ln):
            j = i
            while j < len(lines) and is_table_line(lines[j]):
                j += 1
            title = None
            if blocks and isinstance(blocks[-1], Heading) and blocks[-1].level == 5:
                title = blocks.pop().text
            last = blocks[-1] if blocks else None
            table = parse_table(lines[i:j], title)
            if isinstance(last, Paragraph) and last.text[-1:] not in ".:!?”)":
                interrupted = last
                blocks.insert(len(blocks) - 1, table)
            else:
                blocks.append(table)
            prev = None
            i = j
            continue
        starts_new = (
            prev is None
            or not blocks
            or not isinstance(blocks[-1], Paragraph)
            or ln.spans[0].text.startswith("\t")
            or ln.spans[0].text.startswith("•")
            or (0 < ln.y - prev.y and abs((ln.y - prev.y) - BODY_STEP) > 2.5)
            or (
                _is_run_in(ln.spans[0])
                and prev.text.rstrip()[-1:] in ".:!?”)"
            )
        )
        if (
            starts_new
            and interrupted is not None
            and blocks[-1] is interrupted
            and not ln.spans[0].text.startswith(("\t", "•"))
        ):
            starts_new = False
        interrupted = None
        if starts_new:
            para = Paragraph(page=ln.page, bullet=ln.spans[0].text.startswith("•"))
            blocks.append(para)
        else:
            para = blocks[-1]  # type: ignore[assignment]
            _join_line(para, hyphens)
        for s in ln.spans:
            text = s.text
            if not para.runs and text.startswith("•"):
                text = text.lstrip("•")
            para.runs.append(Run(clean(text), s.bold, s.italic))
        prev = ln
        i += 1
    return [b for b in blocks if not isinstance(b, Paragraph) or b.text]


def _is_run_in(span: Span) -> bool:
    return span.bold and (span.italic or not span.sans)


def _join_line(para: Paragraph, hyphens: Hyphens) -> None:
    """Called before appending a new line to `para`: fix the break between them."""
    last = next((r for r in reversed(para.runs) if r.text), None)
    if last is None:
        return
    if last.text.endswith("-"):
        # Decide later, once we can see the next word; mark it.
        last.text = last.text[:-1] + "‐"  # placeholder hyphen
    elif not last.text.endswith((" ", "—", "/")):
        last.text += " "


def finish_hyphens(blocks: list[Block], hyphens: Hyphens) -> None:
    """Resolve the placeholder hyphens `_join_line` left, now that the next word is known."""
    for blk in blocks:
        paras = blk.paragraphs if isinstance(blk, Sidebar) else [blk]
        for b in paras:
            if isinstance(b, Paragraph):
                _finish_paragraph(b, hyphens)


def _finish_paragraph(b: Paragraph, hyphens: Hyphens) -> None:
    if True:
        for k, r in enumerate(b.runs):
            while "‐" in r.text:
                pos = r.text.index("‐")
                left = r.text[:pos] + "-"
                right = r.text[pos + 1 :]
                if not right:
                    nxt = next((x.text for x in b.runs[k + 1 :] if x.text), "")
                    joined = hyphens.join(left, nxt)
                    r.text = joined[: len(joined) - len(nxt)]
                else:
                    r.text = hyphens.join(left, right)


# --------------------------------------------------------------------------- tables


@dataclass
class Cell:
    x0: float
    x1: float
    y: float
    text: str
    bold: bool


def _cells(ln: Line) -> list[Cell]:
    cells: list[Cell] = []
    for s in ln.spans:
        if not s.text.strip():
            continue
        if cells and s.x - cells[-1].x1 < 4.0:
            c = cells[-1]
            c.text += s.text
            c.x1 = s.x1
        else:
            cells.append(Cell(s.x, s.x1, s.y, s.text, s.bold))
    for c in cells:
        c.text = clean(c.text).strip()
    return cells


def parse_table(lines: list[Line], title: str | None) -> Table:
    """A table, which may continue into the next column or onto the next page (with or
    without its header repeated)."""
    segments: list[list[Line]] = [[]]
    for ln in lines:
        prev = segments[-1][-1] if segments[-1] else None
        if prev is not None and (ln.page != prev.page or ln.y < prev.y - 5):
            segments.append([])
        segments[-1].append(ln)
    table = _parse_segment(segments[0], title)
    columns = _last_columns
    for seg in segments[1:]:
        part = _parse_segment(seg, title)
        if not any(part.header) and columns and any(table.header):
            # No header repeated: read it with the previous columns, moved to this column.
            shift = min(ln.x for ln in seg) - _last_origin
            shifted = [Cell(c.x0 + shift, c.x1 + shift, c.y, c.text, True) for c in columns]
            body = [c for ln in seg for c in _cells(ln)]
            part = Table(title, table.header, _rows(shifted, body), seg[0].page)
        if part.header and part.header != table.header and any(part.header):
            table.rows.extend([part.header] + part.rows)  # differing header: keep it visible
        else:
            table.rows.extend(part.rows)
    return table


_last_columns: list = []
_last_origin = 0.0


def _parse_segment(lines: list[Line], title: str | None) -> Table:
    global _last_columns, _last_origin
    page = lines[0].page
    if _is_key_value(lines):
        return _key_value_table(lines, title)
    head_lines = [ln for ln in lines if all(s.size == 9.2 for s in ln.spans if s.text.strip())]
    body_lines = [ln for ln in lines if ln not in head_lines]

    # Header: one column per group of overlapping header cells, across header lines. A cell
    # spanning several others ("—Spell Slots per Spell Level—") is a group label, not a column.
    head_cells = [c for ln in head_lines for c in _cells(ln)]
    def covers_separate_columns(c: Cell) -> bool:
        inside = sorted(
            (o for o in head_cells if o is not c and o.y != c.y and c.x0 - 1 <= o.x0 and o.x1 <= c.x1 + 1),
            key=lambda o: o.x0,
        )
        return any(b.x0 > a.x1 for a, b in zip(inside, inside[1:]))

    spanning = [c for c in head_cells if covers_separate_columns(c)]
    columns: list[Cell] = []
    for ln in head_lines:
        for c in _cells(ln):
            if c in spanning:
                continue
            for col in columns:
                if c.x0 < col.x1 and col.x0 < c.x1:
                    col.text = f"{col.text} {c.text}" if c.y > col.y else f"{c.text} {col.text}"
                    col.x0, col.x1, col.y = min(col.x0, c.x0), max(col.x1, c.x1), max(col.y, c.y)
                    break
            else:
                columns.append(Cell(c.x0, c.x1, c.y, c.text, True))
    columns.sort(key=lambda c: c.x0)
    if not columns:
        columns = [Cell(0, 1e9, 0, "", True)]

    header = [clean(c.text).strip() for c in columns]
    body = [c for ln in body_lines for c in _cells(ln)]
    if any(header):
        _last_columns, _last_origin = columns, min(ln.x for ln in lines)

    # Tables printed as two (or three) side-by-side copies share one header repeated:
    # split the columns and cells into those copies and read each one separately.
    width = len(header)
    for n in (3, 2):
        if width % n == 0 and width // n >= 1 and all(
            header[k] == header[k % (width // n)] for k in range(width)
        ) and any(header):
            step = width // n
            parts = []
            for part in range(n):
                cols = columns[part * step : (part + 1) * step]
                lo = cols[0].x0 - (cols[0].x0 - columns[part * step - 1].x1) / 2 if part else -1e9
                hi = (
                    columns[(part + 1) * step].x0 - (columns[(part + 1) * step].x0 - cols[-1].x1) / 2
                    if part < n - 1
                    else 1e9
                )
                cells = [c for c in body if lo <= (c.x0 + c.x1) / 2 < hi]
                parts.extend(_rows(cols, cells))
            return Table(title, header[:step], parts, page)
    return Table(title, header, _rows(columns, body), page)


ROW_PITCH = 13.8  # wrapped lines inside a cell are ~12.5pt apart; table rows ~15pt


def _rows(columns: list[Cell], cells: list[Cell]) -> list[list[str]]:
    """Rows from cells: one row per baseline, except that a baseline closer than a row pitch
    to the previous one, or with nothing in the first column, continues the row above."""
    lines: list[list[Cell]] = []
    for c in sorted(cells, key=lambda c: (c.y, c.x0)):
        if lines and abs(c.y - lines[-1][0].y) < 1.5:
            lines[-1].append(c)
        else:
            lines.append([c])
    rows: list[list[Cell]] = []
    last_y = None
    for line in lines:
        y = line[0].y
        first_col = any(_col(columns, c) == 0 for c in line)
        if rows and (not first_col or (last_y is not None and y - last_y < ROW_PITCH)):
            rows[-1].extend(line)
        else:
            rows.append(list(line))
        last_y = y
    out = []
    for row in rows:
        values: list[list[Cell]] = [[] for _ in columns]
        for c in row:
            values[_col(columns, c)].append(c)
        out.append([_join_cells(v) for v in values])
    return out


def _is_key_value(lines: list[Line]) -> bool:
    """Tables like "Core Barbarian Traits": bold labels in one left column, values beside."""
    label_x = {round(c.x0) for ln in lines for c in _cells(ln) if c.bold}
    has_values = any(not c.bold and c.x0 > min(label_x, default=0) + 40 for ln in lines for c in _cells(ln))
    return len(label_x) == 1 and has_values


def _key_value_table(lines: list[Line], title: str | None) -> Table:
    rows: list[tuple[list[Cell], list[Cell]]] = []
    for ln in lines:
        cells = _cells(ln)
        labels = [c for c in cells if c.bold]
        values = [c for c in cells if not c.bold]
        # A label line that sits right below another label with no value yet is a wrapped
        # label ("Saving Throw" / "Proficiencies").
        new_row = bool(labels) and not (rows and rows[-1][0] and labels and 0 < labels[0].y - rows[-1][0][-1].y < 12)
        if new_row or not rows:
            rows.append(([], []))
        rows[-1][0].extend(labels)
        rows[-1][1].extend(values)
    out = [[_join_cells(l), _join_cells(v)] for l, v in rows]
    return Table(title, ["", ""], out, lines[0].page)


def _col(columns: list[Cell], c: Cell) -> int:
    best, best_overlap = 0, -1.0
    for k, col in enumerate(columns):
        overlap = min(col.x1, c.x1) - max(col.x0, c.x0)
        if overlap > best_overlap:
            best, best_overlap = k, overlap
    if best_overlap > 0:
        return best
    centre = (c.x0 + c.x1) / 2
    return min(range(len(columns)), key=lambda k: abs((columns[k].x0 + columns[k].x1) / 2 - centre))


def _join_cells(cells: list[Cell]) -> str:
    text = ""
    for c in sorted(cells, key=lambda c: (c.y, c.x0)):
        if not text:
            text = c.text
        elif text.endswith("-") and c.text[:1].islower():
            text = text[:-1] + c.text
        else:
            text = f"{text} {c.text}"
    return clean(text).strip()

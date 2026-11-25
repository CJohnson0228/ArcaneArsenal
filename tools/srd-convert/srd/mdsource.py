"""Reads the community Markdown edition of SRD 5.2.1 into the same blocks as the PDF reader.

The Markdown (sources/srd-5.2.1-markdown, pinned in COMMIT) is the primary input: it was
cleaned by hand and is more accurate than layout extraction. The PDF reader stays as a
cross-check (see crosscheck.py), because the PDF is the official text.

Conventions in those files:
- `#` chapter, `##`/`###` sections, `####` entries (spells, features, stat blocks)
- run-in headings as `_Lead._` or `**Lead.**`; italics `_x_`, bold `**x**`
- sidebars are blockquotes whose first line is `**TITLE**`
- tables are HTML (`colspan` kept), titled by a `**Title**` paragraph just before them
- bullets start with `•` or `- `
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

from .blocks import Block, Heading, Paragraph, Run, Sidebar, Table
from .pdftext import ROOT

MD_DIR = ROOT / "sources" / "srd-5.2.1-markdown"

CHAPTERS = [
    "playing-the-game", "character-creation", "classes", "character-origins", "feats",
    "equipment", "spells", "rules-glossary", "gameplay-toolbox", "magic-items", "monsters",
    "monsters-A-Z", "animals",
]  # fmt: skip


def commit() -> str:
    return (MD_DIR / "COMMIT").read_text().strip()


# --------------------------------------------------------------------------- typography


def typography(text: str) -> str:
    """The Markdown uses straight quotes; the SRD prints curly ones. Convert, so text
    matches the book and IDs/slugs are unaffected either way."""
    text = re.sub(r"(?<=\w)'(?=\w)", "’", text)  # apostrophes: Paladin's
    text = re.sub(r"(?<=s)'(?=\s|$|[.,;:)])", "’", text)  # plural possessive: Heroes'
    text = re.sub(r'"(?=\S)([^"]*?)(?<=\S)"', r"“\1”", text)
    text = re.sub(r"(?<!\w)'(?=\S)([^']*?)(?<=\S)'(?!\w)", r"‘\1’", text)
    return text


# --------------------------------------------------------------------------- inline


INLINE = re.compile(r"(\*\*\*.+?\*\*\*|\*\*.+?\*\*|(?<![\w*])_(?!\s).+?(?<!\s)_(?!\w)|(?<![\w*])\*(?!\s).+?(?<!\s)\*(?![\w*]))")


def runs(text: str) -> list[Run]:
    """Inline Markdown to styled runs."""
    out: list[Run] = []
    pos = 0
    for m in INLINE.finditer(text):
        if m.start() > pos:
            out.append(Run(text[pos : m.start()]))
        tok = m.group(0)
        if tok.startswith("***"):
            out.append(Run(tok[3:-3], bold=True, italic=True))
        elif tok.startswith("**"):
            inner = tok[2:-2]
            # **_x_** and _**x**_ both mean bold italic.
            if inner.startswith("_") and inner.endswith("_"):
                out.append(Run(inner[1:-1], bold=True, italic=True))
            else:
                out.append(Run(inner, bold=True))
        else:
            out.append(Run(tok[1:-1], italic=True))
        pos = m.end()
    if pos < len(text):
        out.append(Run(text[pos:]))
    return [r for r in out if r.text]


def paragraph(text: str, line: int, bullet: bool = False) -> Paragraph:
    p = Paragraph(runs(typography(text)), bullet=bullet, page=0)
    p.line = line  # type: ignore[attr-defined]
    return p


# --------------------------------------------------------------------------- tables


@dataclass
class _Cell:
    text: str
    colspan: int
    rowspan: int
    header: bool


class _TableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.head: list[list[_Cell]] = []
        self.body: list[list[_Cell]] = []
        self.section = "body"
        self.row: list[_Cell] | None = None
        self.cell: _Cell | None = None
        self.buf: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "thead":
            self.section = "head"
        elif tag == "tbody":
            self.section = "body"
        elif tag == "tr":
            self.row = []
        elif tag in ("td", "th"):
            self.cell = _Cell("", int(a.get("colspan") or 1), int(a.get("rowspan") or 1), tag == "th")
            self.buf = []
        elif tag == "br":
            self.buf.append("\n")
        elif tag in ("strong", "b"):
            self.buf.append("**")
        elif tag in ("em", "i"):
            self.buf.append("_")

    def handle_endtag(self, tag):
        if tag in ("strong", "b"):
            self.buf.append("**")
        elif tag in ("em", "i"):
            self.buf.append("_")
        elif tag in ("td", "th") and self.cell is not None and self.row is not None:
            self.cell.text = " ".join("".join(self.buf).split())
            self.row.append(self.cell)
            self.cell = None
        elif tag == "tr" and self.row is not None:
            (self.head if self.section == "head" else self.body).append(self.row)
            self.row = None

    def handle_data(self, data):
        if self.cell is not None:
            self.buf.append(data)


def _grid(rows: list[list[_Cell]]) -> list[list[_Cell | None]]:
    """Expand colspan/rowspan into a rectangular grid; spanned slots point at the cell
    (colspan copies are None so a group label isn't repeated)."""
    grid: list[list[_Cell | None]] = []
    pending: dict[tuple[int, int], _Cell] = {}
    for r, row in enumerate(rows):
        out: list[_Cell | None] = []
        col = 0
        cells = iter(row)
        while True:
            if (r, col) in pending:
                out.append(pending.pop((r, col)))
                col += 1
                continue
            c = next(cells, None)
            if c is None:
                break
            for k in range(c.colspan):
                out.append(c if k == 0 else None)
                for dr in range(1, c.rowspan):
                    pending[(r + dr, col + k)] = c
            col += c.colspan
        grid.append(out)
    width = max((len(r) for r in grid), default=0)
    return [r + [None] * (width - len(r)) for r in grid]


def table(html: str, title: str | None, line: int) -> Table:
    p = _TableParser()
    p.feed(html)
    head = _grid(p.head)
    body = _grid(p.body)
    width = max([len(r) for r in head + body] or [0])
    header: list[str] = []
    groups: list[str] = []
    for col in range(width):
        label = ""
        for row in reversed(head):
            c = row[col] if col < len(row) else None
            if c is not None and c.text and c.colspan == 1:
                label = c.text
                break
        if not label:
            # Only a spanning group label above this column ("Spell Slots per Spell Level").
            for row in head:
                c = row[col] if col < len(row) else None
                if c is not None and c.text:
                    label = c.text if c.colspan == 1 else ""
                    if c.colspan > 1:
                        groups.append(c.text.strip("—- "))
        header.append(typography(label))
    rows = [[typography(c.text) if c is not None else "" for c in r] for r in body]
    header, rows = unfold(header, rows)
    t = Table(typography(title) if title else None, header, rows, 0)
    t.line = line  # type: ignore[attr-defined]
    t.groups = groups  # type: ignore[attr-defined]
    return t


def unfold(header: list[str], rows: list[list[str]]) -> tuple[list[str], list[list[str]]]:
    """A table printed as side-by-side copies ("1d10 | Species | 1d10 | Species") becomes
    one table: the left copy's rows, then the right copy's. Empty filler rows are dropped,
    and so is a trailing column with no header and no values."""
    while header and not header[-1] and all(not (r[-1] if r else "") for r in rows):
        header = header[:-1]
        rows = [r[:-1] for r in rows]
    width = len(header)
    for n in (3, 2):
        step = width // n
        if width % n or not any(header) or any(header[k] != header[k % step] for k in range(width)):
            continue
        out = []
        for part in range(n):
            for r in rows:
                cells = r[part * step : (part + 1) * step]
                if any(cells):
                    out.append(cells)
        return header[:step], out
    return header, rows


# --------------------------------------------------------------------------- blocks


HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
TITLE = re.compile(r"^\*\*([^*]+)\*\*$")


def read(chapter: str) -> list[Block]:
    return parse(MD_DIR.joinpath(f"{chapter}.md").read_text(encoding="utf-8"))


def parse(text: str) -> list[Block]:
    # Stat block lines end in <br>: a line break, outside tables (where the HTML parser
    # handles it).
    lines = []
    for ln in text.splitlines():
        if ln.rstrip().endswith("<br>") and not ln.lstrip().startswith("<"):
            ln = ln.rstrip()[: -len("<br>")]
        if ln.startswith("&emsp;"):  # an indented paragraph continuing an entry
            lines.append("")
            ln = ln[len("&emsp;") :]
        lines.append(html.unescape(ln) if "&" in ln and not ln.lstrip().startswith("<") else ln)
    blocks: list[Block] = []
    i = 0
    para: list[str] = []
    para_line = 0

    def flush() -> None:
        nonlocal para
        if para:
            blocks.extend(_paragraphs(para, para_line))
            para = []

    while i < len(lines):
        raw = lines[i]
        s = raw.strip()
        if not s or s == "<hr>" or s == "<hr/>" or s == "---":
            flush()
            i += 1
            continue
        m = HEADING.match(s)
        if m:
            flush()
            h = Heading(len(m[1]), typography(_strip_inline(m[2])), 0)
            h.line = i + 1  # type: ignore[attr-defined]
            blocks.append(h)
            i += 1
            continue
        if s.startswith("<table"):
            flush()
            start = i
            buf = []
            while i < len(lines):
                buf.append(lines[i])
                if "</table>" in lines[i]:
                    break
                i += 1
            title = None
            if blocks and isinstance(blocks[-1], Paragraph):
                tm = TITLE.match(blocks[-1].markdown())
                if tm and not tm[1].rstrip().endswith((".", ":")):
                    title = tm[1].strip()
                    blocks.pop()
            blocks.append(table("\n".join(buf), title, start + 1))
            i += 1
            continue
        if s.startswith(">"):
            flush()
            start = i
            quote: list[str] = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote.append(lines[i].strip()[1:].strip())
                i += 1
            blocks.append(_sidebar(quote, start + 1))
            continue
        if not para:
            para_line = i + 1
        para.append(s)
        i += 1
    flush()
    return join_lone_run_ins(blocks)


def join_lone_run_ins(blocks: list[Block]) -> list[Block]:
    """`**Ammunition.**` alone on a line, with its text in the next paragraph: join them."""
    out: list[Block] = []
    for b in blocks:
        prev = out[-1] if out else None
        if (
            isinstance(b, Paragraph)
            and isinstance(prev, Paragraph)
            and not prev.bullet
            and len([r for r in prev.runs if r.text.strip()]) == 1
            and (prev.runs[0].bold or prev.runs[0].italic)
            and prev.text.endswith(".")
            and len(prev.text) <= 60  # a run-in name, not a whole italic paragraph
        ):
            merged = Paragraph(prev.runs + [Run(" ")] + b.runs, b.bullet, 0)
            merged.line = getattr(prev, "line", 0)  # type: ignore[attr-defined]
            out[-1] = merged
            continue
        out.append(b)
    return out


def _strip_inline(text: str) -> str:
    return re.sub(r"(\*\*|__|(?<!\w)_|_(?!\w))", "", text).strip()


BULLET = re.compile(r"^(?:•|-|\*)\s+")
RUN_IN = re.compile(r"^(?:_[^_]+[.:]_|\*\*[^*]+[.:]\*\*|\*\*\*[^*]+[.:]\*\*\*|\*[^*]+[.:]\*)\s")


def _paragraphs(lines: list[str], first_line: int) -> list[Paragraph]:
    """Consecutive lines: one paragraph, except that bullets and spell-header style
    `**Key:** value` lines each stand alone."""
    out: list[Paragraph] = []
    current: list[str] = []
    bullet = False

    def emit() -> None:
        nonlocal current
        if current:
            out.append(paragraph(" ".join(current), first_line, bullet))
            current = []

    for ln in lines:
        if BULLET.match(ln):
            emit()
            bullet = True
            current = [BULLET.sub("", ln)]
        elif re.match(r"^\*\*[^*]+:\*\*", ln) or re.match(r"^\*\*(AC|HP|Speed|Immunities|Resistances|Vulnerabilities|Senses|Languages|CR|Skills|Saving Throws|Gear)\*\*", ln):
            # Header lines ("**Duration:** 1 hour") are always one line; a description line
            # sometimes follows with no blank line between.
            emit()
            bullet = False
            current = [ln]
            emit()
        else:
            # A run-in heading always opens a paragraph, even with no blank line before it.
            if bullet or RUN_IN.match(ln):
                emit()
                bullet = False
            current.append(ln)
    emit()
    return out


def _sidebar(lines: list[str], line: int) -> Sidebar:
    title = ""
    body = list(lines)
    while body and not body[0]:
        body.pop(0)
    if body:
        m = TITLE.match(body[0])
        if m:
            title = m[1].strip()
            if title.isupper():
                title = title.title().replace("’S", "’s").replace("'S", "'s")
            body.pop(0)
    paras: list[Paragraph] = []
    chunk: list[str] = []
    for ln in body + [""]:
        if ln:
            chunk.append(ln)
        elif chunk:
            paras.extend(_paragraphs(chunk, line))
            chunk = []
    sb = Sidebar(typography(title), paras, 0)
    sb.line = line  # type: ignore[attr-defined]
    return sb

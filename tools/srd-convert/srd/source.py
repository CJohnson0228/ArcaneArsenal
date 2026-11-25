"""The parsed SRD: blocks for any page range, with hyphenation resolved document-wide."""

from __future__ import annotations

from functools import cache

from .blocks import Block, Heading, Hyphens, build, finish_hyphens
from .pdftext import Document


class Source:
    def __init__(self) -> None:
        self.doc = Document()
        self.hyphens = Hyphens(self.doc.lines(1, self.doc.doc.page_count))

    @cache
    def blocks(self, first: int, last: int) -> list[Block]:
        blocks = build(self.doc.lines(first, last), self.hyphens)
        finish_hyphens(blocks, self.hyphens)
        return blocks


def sections(blocks: list[Block], level: int) -> list[tuple[Heading, list[Block]]]:
    """Split blocks at headings of `level` (or higher). Blocks before the first are dropped."""
    out: list[tuple[Heading, list[Block]]] = []
    for b in blocks:
        if isinstance(b, Heading) and b.level <= level:
            out.append((b, []))
        elif out:
            out[-1][1].append(b)
    return out

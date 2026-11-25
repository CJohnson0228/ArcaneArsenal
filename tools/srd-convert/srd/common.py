"""Helpers shared by the section parsers."""

from __future__ import annotations

import re
import unicodedata

from .blocks import Block, Heading, Paragraph, Sidebar, Table

PACK = "srd"

ABILITIES = {
    "strength": "str",
    "dexterity": "dex",
    "constitution": "con",
    "intelligence": "int",
    "wisdom": "wis",
    "charisma": "cha",
}

SKILLS = {
    "Acrobatics": "dex", "Animal Handling": "wis", "Arcana": "int", "Athletics": "str",
    "Deception": "cha", "History": "int", "Insight": "wis", "Intimidation": "cha",
    "Investigation": "int", "Medicine": "wis", "Nature": "int", "Perception": "wis",
    "Performance": "cha", "Persuasion": "cha", "Religion": "int", "Sleight of Hand": "dex",
    "Stealth": "dex", "Survival": "wis",
}  # fmt: skip

DAMAGE_TYPES = [
    "acid", "bludgeoning", "cold", "fire", "force", "lightning", "necrotic", "piercing",
    "poison", "psychic", "radiant", "slashing", "thunder",
]  # fmt: skip

CONDITIONS = [
    "blinded", "charmed", "deafened", "exhaustion", "frightened", "grappled", "incapacitated",
    "invisible", "paralyzed", "petrified", "poisoned", "prone", "restrained", "stunned",
    "unconscious",
]  # fmt: skip


def slug(name: str) -> str:
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    text = text.lower().replace("'", "").replace("’", "")
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def ref(kind: str, name: str) -> str:
    return f"{PACK}:{kind}/{slug(name)}"


def markdown(blocks: list[Block], heading_base: int | None = None) -> str:
    """Render blocks back to Markdown text for an entry's `text` field.

    Tables become Markdown tables; headings below an entry become `###`-style headings
    relative to `heading_base` (the entry's own level).
    """
    out: list[str] = []
    for b in blocks:
        if isinstance(b, Paragraph):
            out.append(b.markdown())
        elif isinstance(b, Heading):
            depth = 3 if heading_base is None else max(3, min(6, b.level - heading_base + 2))
            out.append(f"{'#' * depth} {b.text}")
        elif isinstance(b, Sidebar):
            body = "\n>\n".join(f"> {p.markdown()}" for p in b.paragraphs)
            out.append(f"> **{b.title}**\n>\n{body}" if b.title else body)
        elif isinstance(b, Table):
            out.append(table_markdown(b))
    return "\n\n".join(x for x in out if x)


def table_markdown(t: Table) -> str:
    header = t.header if any(t.header) else ["" for _ in (t.rows[0] if t.rows else [])]
    if not header:
        return ""
    lines = []
    if t.title:
        lines.append(f"**{t.title}**\n")
    lines.append("| " + " | ".join(header) + " |")
    lines.append("|" + "|".join("---" for _ in header) + "|")
    for r in t.rows:
        cells = (r + [""] * len(header))[: len(header)]
        lines.append("| " + " | ".join(c.replace("|", "\\|") for c in cells) + " |")
    return "\n".join(lines)


def table_json(t: Table) -> dict:
    return {"title": t.title, "columns": t.header, "rows": t.rows}


def number(text: str) -> int:
    return int(text.replace(",", ""))


def plain(md: str) -> str:
    """Markdown to plain text, for pattern matching."""
    return re.sub(r"\*+", "", md)

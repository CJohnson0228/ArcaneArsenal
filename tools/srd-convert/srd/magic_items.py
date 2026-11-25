"""Magic items: "Magic Items A–Z" (and the chapter's rules, which go to the reference).

Each item: a level-4 heading, an italic line "Category (Detail), Rarity (Requires Attunement
…)", then its text. Structured: category, what it applies to, rarity (per variant for
"+1, +2, or +3" items), attunement and who may attune, charges and how they recharge.
Effects on the sheet (a Ring of Protection's +1 AC) come from annotations in M2.
"""

from __future__ import annotations

import re

from .blocks import Block, Heading, Paragraph
from .common import markdown, ref, slug
from .source import sections

CATEGORIES = ["Armor", "Potion", "Ring", "Rod", "Scroll", "Staff", "Wand", "Weapon", "Wondrous Item", "Ammunition"]
RARITIES = ["Common", "Uncommon", "Rare", "Very Rare", "Legendary", "Artifact"]
RARITY = r"(Common|Uncommon|Rare|Very Rare|Legendary|Artifact)"
STAT_BLOCK_PARTS = {"Traits", "Actions", "Bonus Actions", "Reactions", "Legendary Actions"}


def subtitle(text: str) -> dict:
    """'Weapon (Any Simple or Martial), Uncommon (+1), Rare (+2), or Very Rare (+3)'"""
    out: dict = {"subtitle": text}
    t = text
    m = re.search(r"\s*\(Requires Attunement(?: by ([^)]+))?\)\s*$", t)
    if m:
        out["attunement"] = {"required": True}
        if m[1]:
            out["attunement"]["by"] = m[1].strip()
        t = t[: m.start()]
    cat = next((c for c in sorted(CATEGORIES, key=len, reverse=True) if t.startswith(c)), None)
    if cat is None:
        raise ValueError(f"category in {text!r}")
    out["category"] = slug(cat)
    t = t[len(cat):].strip()
    m = re.match(r"^\(([^)]*)\)", t)
    if m:
        out["appliesTo"] = m[1]
        t = t[m.end():]
    t = t.lstrip(", ").strip()
    if t.startswith("Rarity Varies"):
        out["rarity"] = "varies"
    else:
        variants = re.findall(RARITY + r"(?: \(([^)]+)\))?", t)
        if not variants:
            raise ValueError(f"rarity in {text!r}")
        if len(variants) == 1 and not variants[0][1]:
            out["rarity"] = slug(variants[0][0])
        else:
            out["rarity"] = [{"rarity": slug(r), "variant": v} for r, v in variants]
    return out


CHARGES = re.compile(r"has (\d+) charges")
RECHARGE = re.compile(r"regains? (all expended charges|[\dd +]+ expended charges)( daily at dawn| at dawn|[^.]*)")


def charges(text: str) -> dict | None:
    m = CHARGES.search(text)
    if not m:
        return None
    out: dict = {"max": int(m[1])}
    r = RECHARGE.search(text)
    if r:
        amount = r[1].replace(" expended charges", "").strip()
        out["recharge"] = {"amount": "all" if amount.startswith("all") else amount.replace(" ", ""),
                           "when": "dawn" if "dawn" in r[2] else r[2].strip()}  # fmt: skip
    return out


def parse(blocks: list[Block], errors: list[str]) -> list[dict]:
    start = next(k for k, b in enumerate(blocks) if isinstance(b, Heading) and b.text.startswith("Magic Items A"))
    items: list[dict] = []
    in_stat_block = False
    for h, body in sections(blocks[start + 1 :], 4):
        first = body[0] if body and isinstance(body[0], Paragraph) else None
        if items and in_stat_block and h.text in STAT_BLOCK_PARTS:
            items[-1]["statBlocks"][-1]["text"] += f"\n\n### {h.text}\n\n" + markdown(body, h.level)
            continue
        try:
            sub = subtitle(first.text) if first else None
        except ValueError:
            sub = None
        if sub is None:
            if items and first:
                # A creature stat block printed with the item before it.
                items[-1].setdefault("statBlocks", []).append({"name": h.text, "text": markdown(body, h.level)})
                in_stat_block = True
                continue
            errors.append(f"magic item {h.text}: no category/rarity line")
            continue
        in_stat_block = False
        text = markdown(body[1:], h.level)
        item = {"id": ref("magicItem", h.text), "name": h.text, **sub, "text": text}
        c = charges(text)
        if c:
            item["charges"] = c
        if "cursed" in text.lower() and re.search(r"\bCurse\.|cursed", text):
            item["cursed"] = True
        item["source"] = {"line": getattr(h, "line", 0)}
        items.append(item)
    return items


def rules_sections(blocks: list[Block]) -> set[str]:
    """Titles of the chapter's rules sections (everything before the A–Z list)."""
    out = set()
    for b in blocks:
        if isinstance(b, Heading) and b.level == 2:
            if b.text.startswith("Magic Items A"):
                break
            out.add(b.text)
    return out


if __name__ == "__main__":  # pragma: no cover
    import collections
    import json
    import sys

    from . import mdsource

    errs: list[str] = []
    items = parse(mdsource.read("magic-items"), errs)
    if "-a" in sys.argv:
        print(json.dumps(items, indent=1, ensure_ascii=False))
    print("\n".join(errs), file=sys.stderr)
    print(len(items), "items;", collections.Counter(i["category"] for i in items),
          sum("charges" in i for i in items), "with charges", file=sys.stderr)  # fmt: skip

"""The Rules Glossary, conditions, and the rules chapters as a reference.

- Glossary entries ("Blinded [Condition]", "Dash [Action]") become `srd:rule/<name>` with
  their tag; conditions also become `srd:condition/<name>` with each run-in effect listed,
  because the sheet applies them.
- Rules chapters (Playing the Game, the rules parts of Character Creation, Spells, Equipment,
  Gameplay Toolbox, Magic Items, Monsters) become a section tree for the in-app rules reference.
"""

from __future__ import annotations

import re

from .blocks import Block, Heading, Paragraph
from .common import markdown, ref, slug
from .origins import traits
from .source import sections

TAG = re.compile(r"^(.+?) \[(Condition|Action|Hazard|Area of Effect|Attitude)\]$")


def glossary(blocks: list[Block], errors: list[str]) -> tuple[list[dict], list[dict], dict]:
    start = next(k for k, b in enumerate(blocks) if isinstance(b, Heading) and b.text == "Rules Definitions")
    conventions = markdown(blocks[: start], 1)
    entries: list[dict] = []
    conditions: list[dict] = []
    # The Markdown has one entry heading at level 3 (Swim Speed); entries are levels 3–4.
    for h, body in sections(blocks[start + 1 :], 4):
        m = TAG.match(h.text)
        name, tag = (m[1], m[2]) if m else (h.text, None)
        entry = {"id": ref("rule", name), "name": name, "text": markdown(body, h.level)}
        if tag:
            entry["tag"] = slug(tag)
        entries.append(entry)
        if tag == "Condition":
            lead, effects = traits(slug(name), body)
            condition = {
                "id": ref("condition", name),
                "name": name,
                "text": markdown(lead),
                "effects": [{**e, "id": e["id"].replace("srd:trait/", "srd:conditionEffect/")} for e in effects],
                "rule": entry["id"],
            }
            if name == "Exhaustion":
                condition["levels"] = exhaustion(entry["text"], errors)
            conditions.append(condition)
    if len(conditions) != 15:
        errors.append(f"expected 15 conditions, found {len(conditions)}")
    return entries, conditions, {"text": conventions}


def exhaustion(text: str, errors: list[str]) -> dict:
    """The numbers in Exhaustion's text, so the sheet can apply it. Checked against the text
    so a change in the source can't leave them silently wrong."""
    rules = {"max": 6, "d20PenaltyPerLevel": 2, "speedPenaltyPerLevel": 5, "longRestRemoves": 1}
    for phrase in ("You die if your Exhaustion level is 6", "reduced by 2 times your Exhaustion level",
                   "5 times your Exhaustion level", "Finishing a Long Rest removes 1 of your Exhaustion levels"):  # fmt: skip
        if phrase not in text.replace("’", "'"):
            errors.append(f"Exhaustion no longer says {phrase!r}")
    return rules


# --------------------------------------------------------------------------- reference


def tree(blocks: list[Block], chapter_id: str) -> list[dict]:
    """Nested sections: {id, title, text, sections}."""
    root: list[dict] = []
    stack: list[tuple[int, list[dict]]] = [(0, root)]
    current: dict | None = None
    pending: list[Block] = []

    def flush():
        if current is not None:
            current["text"] = markdown(pending, current["_level"])
        pending.clear()

    for b in blocks:
        if isinstance(b, Heading) and b.level >= 2:
            flush()
            while stack[-1][0] >= b.level:
                stack.pop()
            node = {"id": f"srd:section/{chapter_id}-{slug(b.text)}", "title": b.text, "_level": b.level, "sections": []}
            stack[-1][1].append(node)
            stack.append((b.level, node["sections"]))
            current = node
        elif current is not None:
            pending.append(b)
    flush()

    seen: dict[str, int] = {}

    def clean(nodes):
        for n in nodes:
            n.pop("_level")
            if n["id"] in seen:  # section titles repeat across a chapter ("Cantrips")
                seen[n["id"]] += 1
                n["id"] = f"{n['id']}-{seen[n['id']]}"
            else:
                seen[n["id"]] = 1
            if not n["sections"]:
                del n["sections"]
            else:
                clean(n["sections"])
        return nodes

    return clean(root)


# Which top-level sections of each chapter are rules reference rather than content that has
# its own file (spells, classes…).
REFERENCE = {
    "playing-the-game": None,  # all of it
    "character-creation": None,
    "spells": {"Gaining Spells", "Casting Spells", "Casting Time", "Range", "Components", "Duration", "Effects",
               "Targets", "Saving Throws", "Attack Rolls", "Combining Spell Effects"},
    "equipment": {"Coins", "Weapons", "Armor", "Tools", "Mounts and Vehicles", "Lifestyle Expenses",
                  "Food, Drink, and Lodging", "Hirelings", "Spellcasting", "Magic Items", "Crafting Nonmagical Items",
                  "Brewing Potions of Healing", "Scribing Spell Scrolls"},
    "gameplay-toolbox": None,
    "magic-items": None,  # trimmed to the rules sections in magic_items.py's chapter list
    "monsters": None,
}  # fmt: skip

TITLES = {
    "playing-the-game": "Playing the Game", "character-creation": "Character Creation", "spells": "Spells",
    "equipment": "Equipment", "gameplay-toolbox": "Gameplay Toolbox", "magic-items": "Magic Items",
    "monsters": "Monsters",
}  # fmt: skip


def reference(read, keep_magic_items: set[str] | None = None) -> list[dict]:
    chapters = []
    for chapter, keep in REFERENCE.items():
        if chapter == "magic-items":
            keep = keep_magic_items
        sections_ = tree(read(chapter), chapter)
        if keep is not None:
            sections_ = [s for s in sections_ if s["title"] in keep]
        chapters.append({"id": f"srd:chapter/{chapter}", "title": TITLES[chapter], "sections": sections_})
    return chapters


if __name__ == "__main__":  # pragma: no cover
    import json
    import sys

    from . import mdsource

    errs: list[str] = []
    entries, conditions, conv = glossary(mdsource.read("rules-glossary"), errs)
    ref_ = reference(mdsource.read)
    if "-a" in sys.argv:
        print(json.dumps({"glossary": entries, "conditions": conditions, "reference": ref_}, indent=1, ensure_ascii=False))
    print("\n".join(errs), file=sys.stderr)
    print(len(entries), "glossary entries;", len(conditions), "conditions;",
          [(c["title"], len(c["sections"])) for c in ref_], file=sys.stderr)  # fmt: skip

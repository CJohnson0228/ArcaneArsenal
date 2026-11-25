"""Spells: "Spell Descriptions", pages 107–175.

Each spell is a level-4 heading, an italic "Level N School (Classes)" line, a header table
(Casting Time, Range, Components, Duration), then description paragraphs. Paragraphs that
start with "Using a Higher-Level Spell Slot." or "Cantrip Upgrade." are split out. A few
spells carry a creature stat block (level-3 heading), kept with the spell.

The structured fields come from the header; `save`, `attack`, `damage`, `area` and
`conditions` are read from the text by pattern and can be corrected in annotations.
"""

from __future__ import annotations

import re

from .blocks import Block, Heading, Paragraph, Table
from .common import ABILITIES, CONDITIONS, DAMAGE_TYPES, markdown, number, plain, ref, slug
from .source import Source, sections

FIRST_PAGE, LAST_PAGE = 107, 175

SCHOOLS = [
    "abjuration", "conjuration", "divination", "enchantment", "evocation", "illusion",
    "necromancy", "transmutation",
]  # fmt: skip

STAT_BLOCK_PARTS = {"Traits", "Actions", "Bonus Actions", "Reactions", "Legendary Actions"}

HEADER_KEYS = ("Casting Time", "Range", "Components", "Component", "Duration")

SUBTITLE = re.compile(
    r"^(?:Level (?P<level>\d) (?P<school>\w+)|(?P<cschool>\w+) Cantrip)\s*\((?P<classes>[^)]*)\)\s*$"
)


class SpellError(ValueError):
    pass


def parse(blocks: list[Block], errors: list[str] | None = None) -> list[dict]:
    """Every spell in the "Spell Descriptions" section; problems go to `errors` (or raise
    if none is given). A heading whose next line isn't "Level N School (…)" is a creature
    stat block printed with the spell before it."""
    start = next(k for k, b in enumerate(blocks) if isinstance(b, Heading) and b.text == "Spell Descriptions")
    spells: list[dict] = []
    in_stat_block = False
    for heading, body in sections(blocks[start + 1 :], 4):
        first = next((b for b in body if isinstance(b, Paragraph)), None)
        if spells and in_stat_block and heading.text in STAT_BLOCK_PARTS:
            block = spells[-1]["statBlocks"][-1]
            block["text"] += f"\n\n### {heading.text}\n\n" + markdown(body, heading.level)
            continue
        if spells and not (first and SUBTITLE.match(first.text)):
            spells[-1].setdefault("statBlocks", []).append(
                {"name": heading.text, "text": markdown(body, heading.level)}
            )
            in_stat_block = True
            continue
        in_stat_block = False
        try:
            spells.append(parse_spell(heading, body))
        except SpellError as e:
            if errors is None:
                raise
            errors.append(str(e))
    return spells


def parse_spell(heading: Heading, body: list[Block]) -> dict:
    name = heading.text
    blocks = list(body)
    sub = blocks.pop(0) if blocks and isinstance(blocks[0], Paragraph) else None
    m = SUBTITLE.match(sub.text if sub else "")
    if not m:
        raise SpellError(f"{name}: no level/school line ({sub.text if sub else None!r})")
    level = int(m["level"] or 0)
    school = (m["school"] or m["cschool"]).lower()
    if school not in SCHOOLS:
        raise SpellError(f"{name}: unknown school {school}")
    classes = [c.strip() for c in m["classes"].split(",") if c.strip()]

    if blocks and isinstance(blocks[0], Table):
        t = blocks.pop(0)
        header = _header(name, " ".join(" ".join(r) for r in t.rows))
    elif blocks and isinstance(blocks[0], Paragraph) and blocks[0].text.startswith("Casting Time:"):
        # One paragraph (Chill Touch in the PDF) or one line per field (Markdown).
        lines = []
        while blocks and isinstance(blocks[0], Paragraph) and HEADER_SPLIT.match(blocks[0].text):
            lines.append(blocks.pop(0).text)
        header = _header(name, " ".join(lines))
    else:
        raise SpellError(f"{name}: no header table")

    upcast = cantrip = None
    description: list[Block] = []
    for b in blocks:
        lead = b.lead if isinstance(b, Paragraph) else None
        if lead == "Using a Higher-Level Spell Slot":
            upcast = b.after_lead()
        elif lead == "Cantrip Upgrade":
            cantrip = b.after_lead()
        else:
            description.append(b)

    text = markdown(description, heading.level)
    spell: dict = {
        "id": ref("spell", name),
        "name": name,
        "level": level,
        "school": school,
        "classes": [ref("class", c) for c in classes],
        "castingTime": casting_time(name, header["Casting Time"]),
        "range": spell_range(name, header["Range"]),
        "components": components(name, header["Components"]),
        "duration": duration(name, header["Duration"]),
        "text": text,
    }
    if upcast:
        spell["higherLevels"] = upcast
    if cantrip:
        spell["cantripUpgrade"] = cantrip
    spell.update(mechanics(plain(text)))
    spell["source"] = {"line": getattr(heading, "line", 0)} if not heading.page else {"page": heading.page}
    return spell


HEADER_SPLIT = re.compile(r"\s*\b(Casting Time|Range|Components?|Duration):\s*")


def _header(name: str, text: str) -> dict[str, str]:
    """Casting Time / Range / Components / Duration, from the header's text."""
    parts = HEADER_SPLIT.split(text.strip())
    if parts[0].strip():
        raise SpellError(f"{name}: stray header text {parts[0]!r}")
    fields = {("Components" if k == "Component" else k): v.strip() for k, v in zip(parts[1::2], parts[2::2])}
    missing = [k for k in ("Casting Time", "Range", "Components", "Duration") if k not in fields]
    if missing:
        raise SpellError(f"{name}: missing {missing}")
    return fields


# --------------------------------------------------------------------------- header fields

UNITS = {"minute": "minute", "minutes": "minute", "hour": "hour", "hours": "hour",
         "round": "round", "rounds": "round", "day": "day", "days": "day"}  # fmt: skip


def casting_time(name: str, text: str) -> dict:
    t = text.strip()
    out: dict = {}
    if t.endswith(" or Ritual"):
        out["ritual"] = True
        t = t[: -len(" or Ritual")]
    m = re.match(r"^(Action|Bonus Action|Reaction)(?:, which you take (.+))?$", t)
    if m:
        out["unit"] = {"Action": "action", "Bonus Action": "bonusAction", "Reaction": "reaction"}[m[1]]
        if m[2]:
            out["trigger"] = m[2].strip()
        return out
    m = re.match(r"^(\d+) (minutes?|hours?)$", t)
    if m:
        out.update(unit=UNITS[m[2]], amount=int(m[1]))
        return out
    # Spells with more than one way to cast them (Plant Growth): keep the wording.
    out.update(unit="special", text=t)
    return out


def spell_range(name: str, text: str) -> dict:
    t = text.strip()
    if t in ("Self", "Touch", "Sight", "Unlimited", "Special"):
        return {"kind": t.lower()}
    m = re.match(r"^([\d,]+) (feet|foot|miles?)$", t)
    if m:
        unit = "feet" if m[2] in ("feet", "foot") else "miles"
        return {"kind": "distance", unit: number(m[1])}
    raise SpellError(f"{name}: range {t!r}")


def components(name: str, text: str) -> dict:
    t = text.strip()
    m = re.match(r"^([VSM](?:, [VSM])*)(?: \((.+)\))?$", t, re.S)
    if not m:
        raise SpellError(f"{name}: components {t!r}")
    letters = m[1].split(", ")
    out: dict = {"v": "V" in letters, "s": "S" in letters}
    if "M" in letters:
        material = (m[2] or "").strip()
        mat: dict = {"text": material}
        cost = re.search(r"worth ([\d,]+)\+ ([CSEGP]P)", material)
        if cost:
            mat["cost"] = {"amount": number(cost[1]), "unit": cost[2].lower()}
        if "consume" in material:
            mat["consumed"] = True
        out["m"] = mat
    return out


def duration(name: str, text: str) -> dict:
    t = re.sub(r"up to(\d)", r"up to \1", text.strip())
    t = t.replace("Concentration up to", "Concentration, up to")
    if t == "Instantaneous":
        return {"kind": "instantaneous"}
    if t == "Special":
        return {"kind": "special"}
    if t.startswith("Until dispelled"):
        out = {"kind": "untilDispelled"}
        if "triggered" in t:
            out["orTriggered"] = True
        return out
    m = re.match(r"^(Concentration, up to|Up to)? ?(\d+) (\w+)$", t)
    if m and m[3] in UNITS:
        out = {"kind": "time", "amount": int(m[2]), "unit": UNITS[m[3]]}
        if m[1] and m[1].startswith("Concentration"):
            out["concentration"] = True
        elif m[1]:
            out["upTo"] = True
        return out
    raise SpellError(f"{name}: duration {t!r}")


# --------------------------------------------------------------------------- mechanics

SAVE = re.compile(r"\b(Strength|Dexterity|Constitution|Intelligence|Wisdom|Charisma) saving throw")
ATTACK = re.compile(r"\b(melee|ranged) spell attack", re.I)
DAMAGE = re.compile(
    r"\b(\d+d\d+(?: ?\+ ?\d+)?)(?: plus [^.]*?)? (" + "|".join(t.title() for t in DAMAGE_TYPES) + r") damage"
)
AREA = re.compile(r"\b(\d+)-foot(?:-radius|-long|-wide|-tall|-high)?,? ?(?:\d+-foot-[a-z]+ )?(Cone|Cube|Cylinder|Emanation|Line|Sphere)")
CONDITION = re.compile(r"\b(" + "|".join(c.title() for c in CONDITIONS) + r") condition")


def mechanics(text: str) -> dict:
    out: dict = {}
    saves = list(dict.fromkeys(ABILITIES[s.lower()] for s in SAVE.findall(text)))
    if saves:
        out["saves"] = saves
    attacks = list(dict.fromkeys(a.lower() for a in ATTACK.findall(text)))
    if attacks:
        out["attack"] = attacks[0] if len(attacks) == 1 else attacks
    damage = []
    for dice, kind in DAMAGE.findall(text):
        d = {"dice": dice.replace(" ", ""), "type": kind.lower()}
        if d not in damage:
            damage.append(d)
    if damage:
        out["damage"] = damage
    m = AREA.search(text)
    if m:
        out["area"] = {"shape": m[2].lower(), "size": int(m[1])}
    conditions = list(dict.fromkeys(c.lower() for c in CONDITION.findall(text)))
    if conditions:
        out["conditions"] = conditions
    return out


def check(spells: list[dict]) -> list[str]:
    problems = []
    ids = [s["id"] for s in spells]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        problems.append(f"duplicate spell ids: {sorted(dupes)}")
    for s in spells:
        if not s["classes"]:
            problems.append(f"{s['name']}: no classes")
        if not s["text"]:
            problems.append(f"{s['name']}: no description")
    return problems


if __name__ == "__main__":  # pragma: no cover
    import json
    import sys

    from . import mdsource

    errs: list[str] = []
    if "--pdf" in sys.argv:
        result = parse(Source().blocks(104, 175), errs)
    else:
        result = parse(mdsource.read("spells"), errs)
    print("\n".join(errs), file=sys.stderr)
    print(json.dumps(result if "-a" in sys.argv else result[:3], indent=2, ensure_ascii=False))
    print(len(result), "spells;", check(result) or "no problems", file=sys.stderr)
    print({c: sum(1 for s in result if slug(c) in "".join(s["classes"])) for c in
           ["Bard", "Cleric", "Druid", "Paladin", "Ranger", "Sorcerer", "Warlock", "Wizard"]}, file=sys.stderr)

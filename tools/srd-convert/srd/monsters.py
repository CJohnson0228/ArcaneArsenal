"""Monster stat blocks: "Monsters A–Z" and "Animals".

Heading levels differ between the two files, so stat blocks are found by content: a heading
followed by "Size Type, Alignment" starts one; Traits / Actions / Bonus Actions / Reactions /
Legendary Actions headings are its parts; any other heading is a family ("Animated Objects").

Structured: size, type, tags, alignment, AC, initiative, HP, speeds, abilities (score, modifier,
save), skills, resistances/immunities/vulnerabilities, gear, senses, languages, CR/XP/PB, and
each trait and action with uses, recharge, attacks and saving-throw effects. The ability
table is checked (modifier = floor((score − 10) / 2)); a stat block whose table doesn't
check out takes its abilities from the PDF text.
"""

from __future__ import annotations

import re
from fractions import Fraction

from .blocks import Block, Heading, Paragraph, Table
from .common import ABILITIES, CONDITIONS, DAMAGE_TYPES, SKILLS, markdown, ref, slug

KEYS = {"AC", "Initiative", "HP", "Speed", "Skills", "Resistances", "Immunities", "Vulnerabilities", "Gear",
        "Senses", "Languages", "CR"}  # fmt: skip


def fields(blocks: list[Block]) -> tuple[dict[str, str], list[Block]]:
    """`**AC** 17 **Initiative** +7 (17)`, `**HP** 150 (20d10 + 40)`…: bold keys without a
    colon, one or more per paragraph. Returns the fields and the remaining blocks."""
    out: dict[str, str] = {}
    rest = list(blocks)
    while rest and isinstance(rest[0], Paragraph):
        runs = [r for r in rest[0].runs if r.text.strip()]
        if not runs or not (runs[0].bold and runs[0].text.strip().rstrip(":") in KEYS):
            break
        key = None
        for r in runs:
            t = r.text.strip().rstrip(":")
            if r.bold and t in KEYS:
                key = t
                out[key] = ""
            elif key:
                out[key] = " ".join(f"{out[key]} {r.text.strip()}".split())
        rest.pop(0)
    return out, rest

PARTS = {"Traits": "traits", "Actions": "actions", "Bonus Actions": "bonusActions",
         "Reactions": "reactions", "Legendary Actions": "legendaryActions"}  # fmt: skip
SIZES = ["Tiny", "Small", "Medium", "Large", "Huge", "Gargantuan"]
TYPES = ["Aberration", "Beast", "Celestial", "Construct", "Dragon", "Elemental", "Fey", "Fiend", "Giant",
         "Humanoid", "Monstrosity", "Ooze", "Plant", "Undead"]  # fmt: skip
HEADER = re.compile(
    r"^(?P<size>(?:" + "|".join(SIZES) + r")(?: or (?:" + "|".join(SIZES) + r"))?)"
    r" (?P<swarm>Swarm of (?:Tiny|Small|Medium) )?(?P<type>" + "|".join(TYPES) + r")s?"
    r"(?: \((?P<tags>[^)]+)\))?, (?P<alignment>.+)$"
)
ABBR = {"STR": "str", "DEX": "dex", "CON": "con", "INT": "int", "WIS": "wis", "CHA": "cha"}


class MonsterError(ValueError):
    pass


def signed(text: str) -> int:
    return int(text.replace("−", "-").replace("–", "-").replace("+", "").strip())


# --------------------------------------------------------------------------- header fields


def abilities_from_table(t: Table) -> dict:
    cells = [re.sub(r"[*_]", "", c).strip() for r in t.rows for c in r]
    out: dict = {}
    for k, c in enumerate(cells):
        if c in ABBR and k + 3 < len(cells):
            score, mod, save = cells[k + 1 : k + 4]
            try:
                out[ABBR[c]] = {"score": int(score), "mod": signed(mod), "save": signed(save)}
            except ValueError:
                continue
    return out


def valid_abilities(a: dict) -> bool:
    return set(a) == set(ABBR.values()) and all(v["mod"] == (v["score"] - 10) // 2 for v in a.values())


PDF_ABILITY = re.compile(r"\b(Str|Dex|Con|Int|Wis|Cha)\s*(\d+)\s*([+−-]\d+)\s*([+−-]\d+)")


def abilities_from_pdf(name: str, pdf_text: str) -> dict:
    """The six abilities from the PDF's plain text, after the stat block's name."""
    start = max(pdf_text.find(f"\n{name}\n"), pdf_text.find(f"\n{name.replace(chr(39), '’')}\n"))
    if start < 0:
        raise MonsterError(f"{name}: not found in the PDF text")
    out = {}
    for m in PDF_ABILITY.finditer(pdf_text, start, start + 1500):
        key = m[1].lower()
        if key not in out:
            out[key] = {"score": int(m[2]), "mod": signed(m[3]), "save": signed(m[4])}
        if len(out) == 6:
            break
    return out


def defenses(text: str) -> dict:
    """'Poison, Psychic; Charmed, Exhaustion' → damage types and conditions."""
    out: dict = {"text": text}
    damage, conditions = [], []
    for part in re.split(r"[;,]\s*", text):
        p = part.strip().lower()
        if p in DAMAGE_TYPES:
            damage.append(p)
        elif p in CONDITIONS:
            conditions.append(p)
    if damage:
        out["damage"] = damage
    if conditions:
        out["conditions"] = conditions
    return out


def speed(text: str) -> dict:
    out: dict = {}
    for part in re.split(r",\s*", text):
        m = re.match(r"^(?:(Burrow|Climb|Fly|Swim) )?(\d+) ft\.( \(hover\))?$", part.strip())
        if not m:
            out.setdefault("notes", []).append(part.strip())
            continue
        out[(m[1] or "walk").lower()] = int(m[2])
        if m[3]:
            out["hover"] = True
    return out


def senses(text: str) -> dict:
    out: dict = {"text": text}
    for kind, feet in re.findall(r"(Blindsight|Darkvision|Tremorsense|Truesight) (\d+) ft\.", text):
        out[kind.lower()] = int(feet)
    m = re.search(r"Passive Perception (\d+)", text)
    if m:
        out["passivePerception"] = int(m[1])
    return out


def challenge(text: str) -> dict:
    # "10 (XP 5,900, or 7,200 in lair; PB +4)"; four stat blocks write "3 (700 XP; PB +2)".
    text = re.sub(r"\(([\d,]+) XP;", r"(XP \1;", text)
    m = re.match(r"^(\S+) \(XP ([\d,]+)(?:, or ([\d,]+) in lair)?; PB \+(\d+)\)$", text)
    if not m:
        m2 = re.match(r"^None \(XP 0; PB (.+)\)$", text)
        if m2:
            return {"rating": None, "xp": 0, "pbText": m2[1]}
        raise MonsterError(f"CR {text!r}")
    out: dict = {"rating": m[1], "value": float(Fraction(m[1])), "xp": int(m[2].replace(",", "")), "pb": int(m[4])}
    if m[3]:
        out["xpInLair"] = int(m[3].replace(",", ""))
    return out


def header(name: str, f: dict[str, str]) -> dict:
    out: dict = {}
    m = re.match(r"^(\d+)(?: \(([^)]+)\))?(?: Initiative ([+−-]\d+) \((\d+)\))?$", f["AC"].strip())
    ac = f["AC"]
    if "Initiative" in f:  # "AC 17 Initiative +7 (17)" split into two fields
        ac = f"{f['AC']} Initiative {f['Initiative']}"
        m = re.match(r"^(\d+)(?: \(([^)]+)\))? Initiative ([+−-]\d+) \((\d+)\)$", ac.strip())
    if not m or not m[3]:
        raise MonsterError(f"{name}: AC/initiative {ac!r}")
    out["ac"] = {"value": int(m[1]), **({"note": m[2]} if m[2] else {})}
    out["initiative"] = {"mod": signed(m[3]), "score": int(m[4])}
    hp = re.match(r"^(\d+) \(([^)]+)\)$", f["HP"].strip())
    if not hp:
        raise MonsterError(f"{name}: HP {f['HP']!r}")
    out["hp"] = {"average": int(hp[1]), "formula": hp[2].replace(" ", "")}
    out["speed"] = speed(f["Speed"])
    if "Skills" in f:
        skills = {}
        for s, b in re.findall(r"([A-Z][A-Za-z ]+?) ([+−-]\d+)", f["Skills"]):
            if s.strip() not in SKILLS:
                raise MonsterError(f"{name}: skill {s!r}")
            skills[ref("skill", s.strip())] = signed(b)
        out["skills"] = skills
    for key in ("Resistances", "Immunities", "Vulnerabilities"):
        if key in f:
            out[key.lower()] = defenses(f[key])
    if "Gear" in f:
        out["gear"] = f["Gear"]
    out["senses"] = senses(f["Senses"])
    out["languages"] = {"text": f["Languages"]}
    tm = re.search(r"telepathy (\d+) ft\.", f["Languages"])
    if tm:
        out["languages"]["telepathy"] = int(tm[1])
    out["challenge"] = challenge(f["CR"])
    return out


# --------------------------------------------------------------------------- actions

USES = re.compile(r"^(?P<name>.+?)(?: \((?P<note>[^)]+)\))?$")
ATTACK = re.compile(
    r"(?P<kind>Melee|Ranged|Melee or Ranged) Attack Roll: (?P<bonus>[+−-]\d+|Bonus equals [^,]+), "
    r"(?:reach (?P<reach>\d+) ft\.)?(?: or )?(?:range (?P<range>\d+(?:/\d+)?) ft\.)?"
)
HIT = re.compile(r"Hit: (?P<avg>\d+) \((?P<dice>[^)]+)\) (?P<type>\w+) damage")
SAVE = re.compile(r"(?P<ability>Strength|Dexterity|Constitution|Intelligence|Wisdom|Charisma) Saving Throw: DC (?P<dc>\d+)")


def entry(p_name: str, text: str) -> dict:
    m = USES.match(p_name)
    out: dict = {"name": m["name"] if m else p_name, "text": text}
    note = m["note"] if m else None
    if note:
        out["usage"] = note
        r = re.search(r"Recharge (\d)(?:–(\d))?", note)
        if r:
            out["recharge"] = [int(r[1]), int(r[2] or 6)]
        d = re.match(r"^(\d+)/Day", note)
        if d:
            out["perDay"] = int(d[1])
    plain_text = re.sub(r"[*_]", "", text)
    a = ATTACK.search(plain_text)
    if a:
        att: dict = {"kind": a["kind"].lower().replace(" or ", "Or").replace("meleeorranged", "meleeOrRanged")}
        bonus = a["bonus"]
        att["bonus"] = signed(bonus) if bonus[0] in "+−-" else bonus
        if a["reach"]:
            att["reach"] = int(a["reach"])
        if a["range"]:
            att["range"] = [int(x) for x in a["range"].split("/")]
        h = HIT.search(plain_text)
        if h and h["type"].lower() in DAMAGE_TYPES:
            att["hit"] = {"average": int(h["avg"]), "dice": h["dice"].replace(" ", ""), "type": h["type"].lower()}
        out["attack"] = att
    s = SAVE.search(plain_text)
    if s:
        out["save"] = {"ability": ABILITIES[s["ability"].lower()], "dc": int(s["dc"])}
    return out


def part_entries(blocks: list[Block]) -> tuple[str, list[dict]]:
    """Run-in entries of a part; text before the first run-in (the legendary intro)."""
    intro: list[Block] = []
    entries: list[dict] = []
    for b in blocks:
        if isinstance(b, Paragraph) and b.lead:
            entries.append(entry(b.lead, b.after_lead()))
        elif entries:
            entries[-1]["text"] += "\n\n" + markdown([b])
        else:
            intro.append(b)
    return markdown(intro), entries


# --------------------------------------------------------------------------- parse


def parse(chapters: list[tuple[str, list[Block]]], errors: list[str], pdf_text: str = "") -> list[dict]:
    monsters: list[dict] = []
    for chapter, blocks in chapters:
        family = None
        current: dict | None = None
        part: str | None = None
        buffer: list[Block] = []

        def close():
            nonlocal buffer
            if current is not None and part is not None:
                intro, entries = part_entries(buffer)
                current[PARTS[part]] = entries
                if intro:
                    current[PARTS[part] + "Intro"] = intro
            buffer = []

        for k, b in enumerate(blocks):
            if isinstance(b, Heading):
                nxt = blocks[k + 1] if k + 1 < len(blocks) else None
                if b.text in PARTS and current is not None:
                    close()
                    part = b.text
                    continue
                if isinstance(nxt, Paragraph) and HEADER.match(nxt.text):
                    close()
                    part = None
                    current = {"_name": b.text, "_family": family, "_blocks": [], "_line": getattr(b, "line", 0),
                               "_chapter": chapter}  # fmt: skip
                    monsters.append(current)
                    continue
                close()
                part = None
                current = None
                family = b.text
                continue
            if current is None:
                continue
            if part is None:
                current["_blocks"].append(b)
            else:
                buffer.append(b)
        close()

    out = []
    for m in monsters:
        try:
            out.append(finish(m, pdf_text, errors))
        except MonsterError as e:
            errors.append(str(e))
    ids = [m["id"] for m in out]
    for dup in {i for i in ids if ids.count(i) > 1}:
        errors.append(f"duplicate monster id {dup}")
    return out


def finish(m: dict, pdf_text: str, errors: list[str]) -> dict:
    name = m["_name"]
    blocks = m["_blocks"]
    head = HEADER.match(blocks[0].text)
    f, rest = fields(blocks[1:])
    if not f:
        # The Markdown puts AC/HP/Speed on <br> lines of one paragraph: fields() reads them.
        raise MonsterError(f"{name}: no header fields")
    table = next((b for b in rest if isinstance(b, Table)), None)
    after = [b for b in rest if b is not table]
    more, after = fields(after)
    f.update(more)
    out: dict = {
        "id": ref("monster", name),
        "name": name,
        **({"family": m["_family"]} if m["_family"] and m["_family"] != name else {}),
        "size": [s.lower() for s in head["size"].split(" or ")],
        "type": head["type"].lower(),
        **({"swarmOf": head["swarm"].split()[2].lower()} if head["swarm"] else {}),
        **({"tags": [t.strip() for t in head["tags"].split(",")]} if head["tags"] else {}),
        "alignment": head["alignment"],
    }
    out.update(header(name, f))
    abilities = abilities_from_table(table) if table else {}
    if not valid_abilities(abilities):
        pdf = abilities_from_pdf(name, pdf_text) if pdf_text else {}
        if not valid_abilities(pdf):
            raise MonsterError(f"{name}: abilities don't check out ({abilities})")
        out["abilitiesFrom"] = "pdf"  # the Markdown's table is garbled; see the cross-check
        abilities = pdf
    out["abilities"] = abilities
    for b in after:
        errors.append(f"{name}: unexpected block in header: {b}")
    for p in PARTS.values():
        if p in m:
            out[p] = m[p]
        if p + "Intro" in m:
            out[p + "Intro"] = m[p + "Intro"]
    intro = out.get("legendaryActionsIntro", "")
    lm = re.search(r"Legendary Action Uses: (\d+)(?: \((\d+) in Lair\))?", intro)
    if "legendaryActions" in out:
        if not lm:
            errors.append(f"{name}: legendary actions without a Uses line")
        else:
            out["legendaryUses"] = {"count": int(lm[1]), **({"inLair": int(lm[2])} if lm[2] else {})}
    out["source"] = {"file": m["_chapter"], "line": m["_line"]}
    check(out, errors)
    return out


def check(m: dict, errors: list[str]) -> None:
    """Internal consistency: PB from CR, passive Perception from WIS and skills."""
    pb = m["challenge"].get("pb")
    rating = m["challenge"].get("value")
    if pb is not None and rating is not None:
        expected = 2 if rating < 5 else 3 if rating < 9 else 4 if rating < 13 else 5 if rating < 17 else 6 if rating < 21 else 7 if rating < 25 else 8 if rating < 29 else 9
        if pb != expected:
            errors.append(f"{m['name']}: PB {pb} for CR {m['challenge']['rating']}")
    perception = m.get("skills", {}).get("srd:skill/perception", m["abilities"]["wis"]["mod"])
    passive = m["senses"].get("passivePerception")
    if passive is not None and passive != 10 + perception:
        errors.append(f"{m['name']}: passive Perception {passive}, expected {10 + perception}")


if __name__ == "__main__":  # pragma: no cover
    import collections
    import json
    import sys

    import pymupdf

    from . import mdsource
    from .pdftext import SRD_PDF

    errs: list[str] = []
    pdf_text = "\n".join(p.get_text() for p in pymupdf.open(SRD_PDF))
    result = parse([(c, mdsource.read(c)) for c in ("monsters-A-Z", "animals")], errs, pdf_text)
    if "-a" in sys.argv:
        print(json.dumps(result, indent=1, ensure_ascii=False))
    print("\n".join(errs), file=sys.stderr)
    print(len(result), "monsters;", collections.Counter(m["type"] for m in result), file=sys.stderr)

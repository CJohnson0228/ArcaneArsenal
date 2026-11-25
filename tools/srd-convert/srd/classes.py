"""Classes and subclasses: the "Classes" chapter.

Per class (a level-2 heading):
- "Core <Class> Traits": key/value table (primary ability, hit die, saves, skills, weapons,
  tools, armor, starting equipment)
- "Becoming a <Class> …": the level-1 and multiclass rules (bullets)
- "<Class> Class Features": the "<Class> Features" table and `Level N: Name` features
- "<Class> Spell List": one table per spell level
- option groups such as "Metamagic Options" and "Eldritch Invocation Options"
- "<Class> Subclass: <Name>": tagline, intro and `Level N: Name` features

The features table becomes per-column arrays indexed by level - 1, which formulas read as
`col.<key>`. Spell slots become `spellSlots[level - 1][slotLevel - 1]`.
"""

from __future__ import annotations

import re

from .blocks import Block, Heading, Paragraph, Sidebar, Table
from .common import ABILITIES, SKILLS, markdown, ref, slug
from .source import sections

FEATURE = re.compile(r"^Level (\d+): (.+)$")
SUBCLASS = re.compile(r"^(.+) Subclass: (.+)$")
SPELL_LEVEL = re.compile(r"^(?:Cantrips \(Level 0 \w+ Spells\)|Level (\d) \w+ Spells)$")


class ClassError(ValueError):
    pass


def parse(blocks: list[Block], errors: list[str]) -> tuple[list[dict], list[dict]]:
    classes, subclasses = [], []
    for heading, body in sections(blocks, 2):
        if heading.level != 2:
            continue
        try:
            cls, subs = parse_class(heading, body, errors)
        except ClassError as e:
            errors.append(str(e))
            continue
        classes.append(cls)
        subclasses.extend(subs)
    return classes, subclasses


def parse_class(heading: Heading, body: list[Block], errors: list[str]) -> dict:
    name = heading.text
    cid = ref("class", name)
    key = slug(name)
    parts = sections(body, 3)
    intro = body[: next((k for k, b in enumerate(body) if isinstance(b, Heading)), len(body))]
    traits_table = next((b for b in intro if isinstance(b, Table) and b.title == f"Core {name} Traits"), None)
    if traits_table is None:
        raise ClassError(f"{name}: no Core {name} Traits table")
    cls: dict = {"id": cid, "name": name}
    cls.update(core_traits(name, {r[0]: r[1] for r in traits_table.rows}, errors))

    subclasses: list[dict] = []
    for h, part in parts:
        if h.text.startswith("Becoming a"):
            cls["becoming"] = becoming(part)
        elif h.text == f"{name} Class Features":
            table = next((b for b in _walk(part) if isinstance(b, Table) and b.title == f"{name} Features"), None)
            if table is None:
                raise ClassError(f"{name}: no {name} Features table")
            cls["table"], feature_levels = features_table(name, table)
            cls["features"] = features(key, part, feature_levels, errors, owner=name, skip=table)
            cls["intro"] = markdown(_until_heading(part))
            cls["subclassLevels"] = feature_levels.get("Subclass feature", [])
            first = next((f for f in cls["features"] if f["name"] == f"{name} Subclass"), None)
            if first:
                cls["subclassLevels"] = sorted({first["level"], *cls["subclassLevels"]})
        elif h.text == f"{name} Spell List":
            cls["spellList"] = spell_list(name, part, errors)
        elif h.text.endswith(" Options"):
            cls.setdefault("optionGroups", []).append(option_group(key, h, part))
        elif m := SUBCLASS.match(h.text):
            if m[1] != name:
                errors.append(f"{name}: subclass heading for another class: {h.text}")
            subclasses.append(subclass(cid, m[2], part, errors))
        else:
            errors.append(f"{name}: unexpected section {h.text!r}")
    for required in ("becoming", "table", "features"):
        if required not in cls:
            errors.append(f"{name}: missing {required}")
    cls["source"] = {"line": getattr(heading, "line", 0)}
    return cls, subclasses


# --------------------------------------------------------------------------- core traits


def _abilities(text: str) -> list[str]:
    return [ABILITIES[w.lower()] for w in re.findall(r"\b(Strength|Dexterity|Constitution|Intelligence|Wisdom|Charisma)\b", text)]


def core_traits(name: str, rows: dict[str, str], errors: list[str]) -> dict:
    out: dict = {}
    primary = rows.get("Primary Ability", "")
    out["primaryAbility"] = {"abilities": _abilities(primary), "rule": "any" if " or " in primary else "all"}

    m = re.match(r"^D(\d+) per", rows.get("Hit Point Die", ""))
    if not m:
        errors.append(f"{name}: hit point die {rows.get('Hit Point Die')!r}")
    out["hitDie"] = int(m[1]) if m else None
    out["savingThrows"] = _abilities(rows.get("Saving Throw Proficiencies", ""))

    skills = rows.get("Skill Proficiencies", "")
    m = re.match(r"^Choose (any )?(\d+)(?: skills)?:?\s*(.*)$", skills)
    if not m:
        errors.append(f"{name}: skills {skills!r}")
    else:
        choice: dict = {"choose": int(m[2])}
        if m[1]:
            choice["from"] = "any"
        else:
            listed = [s.strip() for s in re.split(r",\s*(?:or\s+)?|\s+or\s+", m[3].rstrip(".")) if s.strip()]
            unknown = [s for s in listed if s not in SKILLS]
            if unknown:
                errors.append(f"{name}: unknown skills {unknown}")
            choice["from"] = [ref("skill", s) for s in listed if s in SKILLS]
        out["skills"] = choice

    out["weapons"] = proficiency_list(rows.get("Weapon Proficiencies", ""))
    if "Tool Proficiencies" in rows:
        out["tools"] = {"text": rows["Tool Proficiencies"]}
    out["armor"] = armor_training(rows.get("Armor Training", ""))
    out["startingEquipment"] = starting_equipment(name, rows.get("Starting Equipment", ""), errors)
    known = {"Primary Ability", "Hit Point Die", "Saving Throw Proficiencies", "Skill Proficiencies",
             "Weapon Proficiencies", "Tool Proficiencies", "Armor Training", "Starting Equipment"}  # fmt: skip
    for k in rows.keys() - known:
        errors.append(f"{name}: unknown core trait {k!r}")
    return out


def proficiency_list(text: str) -> dict:
    """Weapon proficiencies: categories when the text is just categories, plus the text."""
    out: dict = {"text": text}
    t = text.lower()
    if re.fullmatch(r"(simple|martial)( and (simple|martial))? weapons", t):
        out["categories"] = re.findall(r"simple|martial", t)
    elif t.startswith("simple weapons and martial weapons that have the"):
        # Rogue / Monk style: Simple, plus Martial weapons with listed properties.
        props = re.findall(r"\b(finesse|light)\b", t)
        out["categories"] = ["simple"]
        out["martialWithProperty"] = props
    elif t == "simple weapons":
        out["categories"] = ["simple"]
    return out


def armor_training(text: str) -> list[str]:
    t = text.lower()
    if t in ("none", ""):
        return []
    out = [a for a in ("light", "medium", "heavy") if a in t]
    if "shield" in t:
        out.append("shield")
    return out


def starting_equipment(name: str, text: str, errors: list[str]) -> dict:
    m = re.match(r"^Choose ([A-C](?:, [A-C])*,? (?:or|and) [A-C]):\s*(.*)$", text)
    if not m:
        errors.append(f"{name}: starting equipment {text!r}")
        return {"text": text}
    options = []
    for letter, items in re.findall(r"\(([A-C])\)\s*(.*?)(?=;?\s*(?:or )?\([A-C]\)|$)", m[2]):
        items = items.strip().rstrip(";").strip()
        gp = re.fullmatch(r"([\d,]+) GP", items)
        opt: dict = {"option": letter, "text": items}
        if gp:
            opt["gp"] = int(gp[1].replace(",", ""))
        options.append(opt)
    return {"text": text, "options": options}


# --------------------------------------------------------------------------- sections


def _walk(blocks: list[Block]):
    for b in blocks:
        yield b
        if isinstance(b, Sidebar):
            yield from b.paragraphs


def _until_heading(blocks: list[Block]) -> list[Block]:
    out = []
    for b in blocks:
        if isinstance(b, Heading):
            break
        if not isinstance(b, Table):
            out.append(b)
    return out


def becoming(part: list[Block]) -> dict:
    out = {}
    for h, body in sections(part, 4):
        text = markdown(body)
        if h.text == "As a Level 1 Character":
            out["level1"] = text
        elif h.text == "As a Multiclass Character":
            out["multiclass"] = text
    return out


def cell(value: str):
    v = value.strip()
    if v in ("—", "-", "–", ""):
        return None
    if re.fullmatch(r"[+−-]?\d+", v):
        return int(v.replace("−", "-"))
    if re.fullmatch(r"D\d+", v):
        return v.lower()
    m = re.fullmatch(r"\+(\d+) ft\.", v)  # Unarmored Movement: "+10 ft."
    if m:
        return int(m[1])
    return v


def camel(header: str) -> str:
    words = re.findall(r"[A-Za-z0-9]+", header)
    return words[0].lower() + "".join(w.title() for w in words[1:]) if words else header


def features_table(name: str, t: Table) -> tuple[dict, dict[str, list[int]]]:
    """Columns as arrays by level, and the levels at which each listed feature appears."""
    # A row without a level is a wrapped cell of the row above (only the PDF reader does this).
    rows: list[list[str]] = []
    for r in t.rows:
        if rows and not r[0].strip():
            rows[-1] = [f"{a} {b}".strip() for a, b in zip(rows[-1], r)]
        else:
            rows.append(list(r))
    t = Table(t.title, t.header, rows, t.page)
    if t.header[:3] != ["Level", "Proficiency Bonus", "Class Features"]:
        raise ClassError(f"{name}: features table starts {t.header[:3]}")
    if [cell(r[0]) for r in t.rows] != list(range(1, 21)):
        raise ClassError(f"{name}: features table levels {[r[0] for r in t.rows]}")
    columns: dict = {}
    slots: list[list[int]] = []
    for k, header in enumerate(t.header[3:], start=3):
        values = [cell(r[k]) if k < len(r) else None for r in t.rows]
        if re.fullmatch(r"\d", header):
            slots.append([v or 0 for v in values])  # type: ignore[misc]
        elif header == "Spell Slots":
            columns["pactSlots"] = values  # Warlock: Pact Magic slot count
        elif header == "Slot Level":
            columns["pactSlotLevel"] = values
        elif header:
            columns[camel(header)] = values
    if slots:
        columns["spellSlots"] = [list(level) for level in zip(*slots)]
    levels: dict[str, list[int]] = {}
    for r in t.rows:
        for feat in re.split(r",\s*(?![^()]*\))", r[2]):
            feat = feat.strip()
            if feat and feat not in ("—", "-"):
                levels.setdefault(re.sub(r"\s*\(.*\)$", "", feat), []).append(int(r[0]))
    return columns, levels


def features(owner_key: str, part: list[Block], levels: dict[str, list[int]], errors: list[str],
             owner: str, skip: Table | None = None) -> list[dict]:  # fmt: skip
    out: list[dict] = []
    seen: set[str] = set()
    headings = [FEATURE.match(h.text)[2].strip() for h, _ in sections(part, 4) if FEATURE.match(h.text)]
    for h, body in sections(part, 4):
        m = FEATURE.match(h.text)
        if not m:
            if h.level == 4:
                errors.append(f"{owner}: feature heading without a level: {h.text!r}")
            continue
        level, fname = int(m[1]), m[2].strip()
        fid = f"srd:feature/{owner_key}-{slug(fname)}"
        if fid in seen:
            fid = f"{fid}-{level}"
        seen.add(fid)
        kept = [b for b in body if b is not skip]
        feature: dict = {"id": fid, "name": fname, "level": level, "text": markdown(kept, h.level)}
        listed = levels.get(fname)
        # A feature gained again at later levels (Ability Score Improvement) has one heading;
        # Improved Brutal Strike at 13 and 17 has two, each its own feature.
        if listed and len(listed) > 1 and min(listed) == level and headings.count(fname) == 1:
            feature["levels"] = listed
        tables = [b for b in kept if isinstance(b, Table)]
        if tables:
            feature["tables"] = [{"title": t.title, "columns": t.header, "rows": t.rows} for t in tables]
        out.append(feature)
    # Every feature named in the table must exist (except subclass placeholders).
    names = {f["name"] for f in out}
    for listed in levels:
        if listed not in names and listed != "Subclass feature" and not listed.endswith(" Subclass"):
            errors.append(f"{owner}: table lists {listed!r} but there is no such feature")
    return out


def spell_list(name: str, part: list[Block], errors: list[str]) -> list[dict]:
    out: list[dict] = []
    # Markdown: a heading per level, then its table. PDF: tables titled by level.
    groups = [(SPELL_LEVEL.match(h.text), [b for b in body if isinstance(b, Table)]) for h, body in sections(part, 4)]
    groups += [(SPELL_LEVEL.match(t.title or ""), [t]) for t in part if isinstance(t, Table) and t.title]
    for m, tables in groups:
        if not m:
            errors.append(f"{name}: unexpected spell list section")
            continue
        level = int(m[1] or 0)
        for t in tables:
            for row in t.rows:
                if not row or not row[0]:
                    continue
                special = [s.strip() for s in row[2].split(",")] if len(row) > 2 and row[2] not in ("—", "-") else []
                out.append({"spell": ref("spell", row[0]), "level": level, "school": row[1].lower(),
                            "special": [{"C": "concentration", "R": "ritual", "M": "material"}.get(s, s) for s in special if s]})  # fmt: skip
    return out


def option_group(owner_key: str, h: Heading, part: list[Block]) -> dict:
    name = h.text.removesuffix(" Options")
    group_key = slug(name)
    options = []
    for oh, body in sections(part, 4):
        rest = list(body)
        entry: dict = {"id": f"srd:option/{group_key}-{slug(oh.text)}", "name": oh.text}
        while rest and isinstance(rest[0], Paragraph) and (rest[0].lead in ("Prerequisite", "Cost") or re.match(r"^(Prerequisite|Cost):", rest[0].text)):
            k, _, v = rest.pop(0).text.partition(":")
            entry[k.strip().lower()] = v.strip()
        if "prerequisite" in entry:
            entry["requires"] = option_prerequisite(entry["prerequisite"])
        repeat = next((b for b in rest if isinstance(b, Paragraph) and b.lead == "Repeatable"), None)
        if repeat:
            entry["repeatable"] = True
        entry["text"] = markdown(rest, oh.level)
        options.append(entry)
    return {
        "id": f"srd:optionGroup/{group_key}",
        "name": name,
        "intro": markdown(_until_heading(part)),
        "options": options,
    }


def option_prerequisite(text: str) -> dict:
    """'Level 5+ Warlock, Pact of the Blade Invocation', 'a Warlock Cantrip That Deals Damage'…"""
    out: dict = {}
    for part in (p.strip() for p in text.split(",")):
        if m := re.fullmatch(r"Level (\d+)\+ (\w+)", part):
            out["classLevel"] = int(m[1])
        elif m := re.fullmatch(r"(.+) Invocation", part):
            out["option"] = f"srd:option/eldritch-invocation-{slug(m[1])}"
        elif part == "a Warlock Cantrip That Deals Damage":
            out["cantrip"] = "damage"
        elif part == "a Warlock Cantrip That Deals Damage via an Attack Roll":
            out["cantrip"] = "attackRoll"
        else:
            raise ClassError(f"unknown option prerequisite {part!r}")
    return out


def subclass(class_id: str, name: str, part: list[Block], errors: list[str]) -> dict:
    intro = _until_heading(part)
    tagline = None
    if intro and isinstance(intro[0], Paragraph) and all(r.italic for r in intro[0].runs if r.text.strip()):
        tagline = intro.pop(0).text
    key = slug(name)
    out = {
        "id": ref("subclass", name),
        "class": class_id,
        "name": name,
        "tagline": tagline,
        "text": markdown(intro),
        "features": features(key, part, {}, errors, owner=name),
    }
    return out


# Places where the SRD 5.2.1 itself disagrees with itself (checked against the PDF). A spell
# is on a class's list if either the spell's header or the class's list table names it.
SRD_INCONSISTENCIES = {
    ("srd:spell/phantasmal-force", "srd:class/bard"): "header lists Bard; missing from the Bard spell list table (p33–34)",
    ("srd:spell/phantasmal-force", "srd:class/sorcerer"): "header lists Sorcerer; missing from the Sorcerer spell list table (p67–68)",
    ("srd:spell/phantasmal-force", "srd:class/wizard"): "header lists Wizard; missing from the Wizard spell list table (p79–81)",
    ("srd:spell/mind-spike", "srd:class/sorcerer"): "header lists Sorcerer; missing from the Sorcerer spell list table (p67–68)",
}


def complete_spell_lists(classes: list[dict], spells: list[dict]) -> None:
    """Make each class's spell list the union of its table and the spells' headers."""
    for c in classes:
        if "spellList" not in c:
            continue
        listed = {e["spell"] for e in c["spellList"]}
        for s in spells:
            if c["id"] in s["classes"] and s["id"] not in listed:
                c["spellList"].append({"spell": s["id"], "level": s["level"], "school": s["school"], "special": [],
                                       "note": SRD_INCONSISTENCIES.get((s["id"], c["id"]), "added from the spell's header")})  # fmt: skip
        c["spellList"].sort(key=lambda e: (e["level"], e["spell"]))


def check(classes: list[dict], subclasses: list[dict], spells: list[dict]) -> list[str]:
    """Cross-references: class spell lists against the spells' own class tags."""
    problems = []
    by_id = {s["id"]: s for s in spells}
    for c in classes:
        listed = {e["spell"] for e in c.get("spellList", [])}
        for e in c.get("spellList", []):
            s = by_id.get(e["spell"])
            if s is None:
                problems.append(f"{c['name']} spell list: unknown spell {e['spell']}")
            elif s["level"] != e["level"]:
                problems.append(f"{c['name']} spell list: {s['name']} is level {s['level']}, listed as {e['level']}")
            elif c["id"] not in s["classes"]:
                problems.append(f"{c['name']} spell list has {s['name']}, whose header doesn't list {c['name']}")
        if listed:
            for s in spells:
                if c["id"] in s["classes"] and s["id"] not in listed and (s["id"], c["id"]) not in SRD_INCONSISTENCIES:
                    problems.append(f"{s['name']} names {c['name']} but isn't on the {c['name']} spell list")
    for sc in subclasses:
        if not sc["features"]:
            problems.append(f"{sc['name']}: no features")
    return problems


if __name__ == "__main__":  # pragma: no cover
    import json
    import sys

    from . import mdsource, spells

    errs: list[str] = []
    cls, subs = parse(mdsource.read("classes"), errs)
    sp = spells.parse(mdsource.read("spells"), errs)
    errs += check(cls, subs, sp)
    if "-a" in sys.argv:
        print(json.dumps({"classes": cls, "subclasses": subs}, indent=2, ensure_ascii=False))
    print("\n".join(errs), file=sys.stderr)
    print(len(cls), "classes;", len(subs), "subclasses;", sum(len(c.get("features", [])) for c in cls),
          "class features;", sum(len(s["features"]) for s in subs), "subclass features", file=sys.stderr)  # fmt: skip

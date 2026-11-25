"""Backgrounds, species and feats: "Character Origins" and "Feats".

All three describe their benefits as run-in paragraphs ("*Darkvision.* You have …"); each run-in
starts a trait, and the paragraphs and tables after it belong to it until the next run-in.
"""

from __future__ import annotations

import re

from .blocks import Block, Heading, Paragraph, Table
from .common import ABILITIES, SKILLS, markdown, ref, slug
from .source import sections

ABILITY = r"(Strength|Dexterity|Constitution|Intelligence|Wisdom|Charisma)"


def traits(owner: str, blocks: list[Block]) -> tuple[list[Block], list[dict]]:
    """Leading blocks (before the first run-in) and the run-in traits."""
    lead: list[Block] = []
    out: list[dict] = []
    current: list[Block] | None = None
    for b in blocks:
        name = b.lead if isinstance(b, Paragraph) else None
        if name:
            current = [Paragraph(b.runs, b.bullet, b.page)]
            out.append({"id": f"srd:trait/{owner}-{slug(name)}", "name": name, "_blocks": current})
        elif current is not None:
            current.append(b)
        else:
            lead.append(b)
    for t in out:
        blocks = t.pop("_blocks")
        first = blocks[0]
        assert isinstance(first, Paragraph)
        t["text"] = markdown([Paragraph(_without_lead(first), first.bullet, first.page)] + blocks[1:])
        tables = [b for b in blocks if isinstance(b, Table)]
        if tables:
            t["tables"] = [{"title": x.title, "columns": x.header, "rows": x.rows} for x in tables]
    return lead, out


def _without_lead(p: Paragraph):
    runs = [r for r in p.runs]
    while runs and not runs[0].text.strip():
        runs.pop(0)
    if runs and p.lead is not None:
        runs.pop(0)
    if runs:
        runs[0] = type(runs[0])(runs[0].text.lstrip(), runs[0].bold, runs[0].italic)
    return runs


def fields(blocks: list[Block]) -> tuple[dict[str, str], list[Block]]:
    """`**Key:** value` fields at the start of an entry, and the rest. Each bold run ending
    in a colon starts a field, whether the fields are one per line (Markdown) or run
    together in one paragraph (PDF)."""
    out: dict[str, str] = {}
    rest = list(blocks)
    while rest and isinstance(rest[0], Paragraph):
        runs = [r for r in rest[0].runs if r.text.strip()]
        if not runs or not (runs[0].bold and runs[0].text.strip().endswith(":")):
            break
        key = None
        for r in runs:
            t = r.text.strip()
            if r.bold and t.endswith(":"):
                key = t[:-1].strip()
                out[key] = ""
            elif key:
                out[key] = " ".join(f"{out[key]} {r.text.strip()}".split())
        rest.pop(0)
    return out, rest


def equipment_options(text: str) -> dict:
    out: dict = {"text": text}
    options = []
    for letter, items in re.findall(r"\(([A-C])\)\s*(.*?)(?=;?\s*(?:or )?\([A-C]\)|$)", text):
        items = items.strip().rstrip(";").strip()
        opt: dict = {"option": letter, "text": items}
        gp = re.fullmatch(r"([\d,]+) GP", items)
        if gp:
            opt["gp"] = int(gp[1].replace(",", ""))
        options.append(opt)
    if options:
        out["options"] = options
    return out


# --------------------------------------------------------------------------- backgrounds


def backgrounds(blocks: list[Block], errors: list[str]) -> list[dict]:
    out = []
    start = _section(blocks, "Background Descriptions")
    for h, body in sections(start, 4):
        if h.level != 4:
            break
        f, rest = fields(body)
        try:
            out.append(background(h, f, rest))
        except (KeyError, ValueError) as e:
            errors.append(f"{h.text}: {e}")
    return out


def background(h: Heading, f: dict[str, str], rest: list[Block]) -> dict:
    abilities = [ABILITIES[a.lower()] for a in re.findall(ABILITY, f["Ability Scores"])]
    if len(abilities) != 3:
        raise ValueError(f"ability scores {f['Ability Scores']!r}")
    m = re.match(r"^(.+?)(?: \((\w+)\))?(?: \(see .*\))?$", f["Feat"])
    if not m:
        raise ValueError(f"feat {f['Feat']!r}")
    feat: dict = {"feat": ref("feat", m[1])}
    if m[2]:
        feat["option"] = ref("class", m[2])
    skills = [s.strip() for s in re.split(r" and |, ", f["Skill Proficiencies"])]
    for s in skills:
        if s not in SKILLS:
            raise ValueError(f"unknown skill {s!r}")
    tool = f["Tool Proficiency"]
    tm = re.match(r"^Choose one kind of (.+?)(?: \(see .*\))?$", tool)
    tools = {"choose": 1, "from": ref("item", tm[1]), "text": tool} if tm else {"tools": [ref("item", tool)], "text": tool}
    return {
        "id": ref("background", h.text),
        "name": h.text,
        "abilityScores": abilities,
        "feat": feat,
        "skills": [ref("skill", s) for s in skills],
        "tools": tools,
        "equipment": equipment_options(f["Equipment"].removeprefix("Choose A or B:").strip()),
        "text": markdown(rest),
        "source": {"line": getattr(h, "line", 0)},
    }


# --------------------------------------------------------------------------- species


SIZE = re.compile(r"\b(Tiny|Small|Medium|Large)\b(?= \(|,|$| or)")

# Traits that are a choice among the traits printed after them ("Choose one of the
# following options"): the options move inside the trait. Lineages given as a table
# (Elven Lineages, Fiendish Legacies, Draconic Ancestors) keep the table instead.
CHOICE_TRAITS = {
    "srd:trait/gnome-gnomish-lineage": ["Forest Gnome", "Rock Gnome"],
    "srd:trait/goliath-giant-ancestry": [
        "Cloud’s Jaunt (Cloud Giant)", "Fire’s Burn (Fire Giant)", "Frost’s Chill (Frost Giant)",
        "Hill’s Tumble (Hill Giant)", "Stone’s Endurance (Stone Giant)", "Storm’s Thunder (Storm Giant)",
    ],
}  # fmt: skip


def nest_choices(trait_list: list[dict], errors: list[str]) -> list[dict]:
    out: list[dict] = []
    for t in trait_list:
        parent = next((p for p in out if t["name"] in CHOICE_TRAITS.get(p["id"], [])), None)
        if parent is not None:
            t["id"] = f"{parent['id']}-{slug(t['name'])}".replace("srd:trait/", "srd:option/", 1)
            parent.setdefault("options", []).append(t)
        else:
            out.append(t)
    for p in out:
        expected = CHOICE_TRAITS.get(p["id"])
        if expected and [o["name"] for o in p.get("options", [])] != expected:
            errors.append(f"{p['id']}: expected options {expected}")
    return out


def species(blocks: list[Block], errors: list[str]) -> list[dict]:
    out = []
    for h, body in sections(_section(blocks, "Species Descriptions"), 4):
        if h.level != 4:
            break
        f, rest = fields(body)
        key = slug(h.text)
        lead, trait_list = traits(key, rest)
        sizes = SIZE.findall(f.get("Size", ""))
        trait_list = nest_choices(trait_list, errors)
        speed = re.match(r"^(\d+) feet", f.get("Speed", ""))
        if not (sizes and speed and f.get("Creature Type")):
            errors.append(f"{h.text}: header {f}")
            continue
        out.append({
            "id": ref("species", h.text),
            "name": h.text,
            "creatureType": f["Creature Type"].lower(),
            "sizes": [s.lower() for s in sizes],
            "sizeText": f["Size"],
            "speed": int(speed[1]),
            "text": markdown(lead),
            "traits": trait_list,
            "source": {"line": getattr(h, "line", 0)},
        })
    return out


# --------------------------------------------------------------------------- feats


CATEGORY = re.compile(r"^(Origin|General|Fighting Style|Epic Boon) Feat(?: \(Prerequisite: (.+)\))?$")


def feats(blocks: list[Block], errors: list[str]) -> list[dict]:
    out = []
    for h, body in sections(_section(blocks, "Feat Descriptions"), 4):
        if h.level < 3:
            break
        if h.level != 4 or h.text == "Parts of a Feat":
            continue
        first = body[0] if body else None
        m = CATEGORY.match(first.text) if isinstance(first, Paragraph) else None
        if not m:
            errors.append(f"feat {h.text}: no category line")
            continue
        lead, trait_list = traits(slug(h.text), body[1:])
        feat: dict = {
            "id": ref("feat", h.text),
            "name": h.text,
            "category": slug(m[1]),
            "text": markdown(lead),
            "benefits": [t for t in trait_list if t["name"] != "Repeatable"],
            "source": {"line": getattr(h, "line", 0)},
        }
        if m[2]:
            try:
                feat["prerequisite"] = prerequisite(m[2])
            except ValueError as e:
                errors.append(f"feat {h.text}: {e}")
        repeat = next((t for t in trait_list if t["name"] == "Repeatable"), None)
        if repeat:
            feat["repeatable"] = repeat["text"]
        # Feats without run-in benefits (Archery, Defense…) are one benefit: the whole text.
        if not feat["benefits"]:
            feat["benefits"] = [{"id": f"srd:trait/{slug(h.text)}-benefit", "name": h.text, "text": feat.pop("text")}]
        for t in feat["benefits"]:
            t["id"] = t["id"].replace("srd:trait/", "srd:benefit/")
        out.append(feat)
    return out


def prerequisite(text: str) -> dict:
    """"Level 4+, Strength or Dexterity 13+", "Fighting Style Feature", "Level 19+,
    Spellcasting Feature"…"""
    out: dict = {"text": text}
    for part in (p.strip() for p in text.split(",")):
        if m := re.fullmatch(r"Level (\d+)\+", part):
            out["level"] = int(m[1])
        elif m := re.fullmatch(ABILITY + r"(?: or " + ABILITY + r")? (\d+)\+", part):
            out["ability"] = {"anyOf": [ABILITIES[a.lower()] for a in (m[1], m[2]) if a], "minimum": int(m[3])}
        elif m := re.fullmatch(r"(Fighting Style|Spellcasting) Feature", part):
            out["feature"] = slug(m[1])
        else:
            raise ValueError(f"unknown prerequisite {part!r}")
    return out


def _section(blocks: list[Block], title: str) -> list[Block]:
    k = next(k for k, b in enumerate(blocks) if isinstance(b, Heading) and b.text == title)
    return blocks[k + 1 :]


if __name__ == "__main__":  # pragma: no cover
    import json
    import sys

    from . import mdsource

    errs: list[str] = []
    co = mdsource.read("character-origins")
    result = {"backgrounds": backgrounds(co, errs), "species": species(co, errs), "feats": feats(mdsource.read("feats"), errs)}
    if "-a" in sys.argv:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    print("\n".join(errs), file=sys.stderr)
    print({k: len(v) for k, v in result.items()}, file=sys.stderr)

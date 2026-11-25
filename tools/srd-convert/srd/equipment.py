"""Equipment: weapons, armor, tools, adventuring gear, mounts and vehicles, services.

Items share one ID space (`srd:item/<name>`), with `kind` telling them apart. Weapon
properties and mastery properties are rule entries the items refer to by ID.
"""

from __future__ import annotations

import re
from fractions import Fraction

from .blocks import Block, Heading, Paragraph, Table
from .common import ABILITIES, DAMAGE_TYPES, markdown, ref, slug, table_json
from .origins import fields
from .source import sections

COST = re.compile(r"^([\d,]+) (CP|SP|EP|GP|PP)$")


def cost(text: str) -> dict | None:
    m = COST.match(text.strip())
    return {"amount": int(m[1].replace(",", "")), "unit": m[2].lower()} if m else None


def weight(text: str) -> float | None:
    """Pounds: "2 lb.", "1½ lb.", "1/4 lb."; None for "—"."""
    t = text.strip().replace("½", " 1/2").replace("¼", " 1/4")
    m = re.match(r"^([\d,]+(?: \d/\d)?|\d/\d) lb\.?$", t.strip())
    if not m:
        return None
    total = sum(Fraction(p) for p in m[1].replace(",", "").split())
    return float(total)


def _section(blocks: list[Block], title: str, level: int) -> list[Block]:
    for h, body in sections(blocks, level):
        if h.text == title:
            return body
    raise KeyError(title)


def _category_rows(t: Table) -> list[tuple[str, list[str]]]:
    """Rows under their category row ("_Simple Melee Weapons_")."""
    out, category = [], ""
    for r in t.rows:
        if r[0].startswith("_") and not any(r[1:]):
            category = r[0].strip("_ ")
        else:
            out.append((category, r))
    return out


# --------------------------------------------------------------------------- weapons


def weapon_properties(text: str) -> list[dict]:
    props = []
    if text.strip() in ("—", ""):
        return props
    for part in re.split(r",\s*(?![^()]*\))", text):
        part = part.strip()
        m = re.match(r"^(Ammunition|Thrown) \(Range (\d+)/(\d+)(?:; (\w+))?\)$", part)
        if m:
            p: dict = {"property": ref("weaponProperty", m[1]), "range": [int(m[2]), int(m[3])]}
            if m[4]:
                p["ammunition"] = ref("item", m[4])
            props.append(p)
            continue
        m = re.match(r"^Versatile \((\d+d\d+)\)$", part)
        if m:
            props.append({"property": ref("weaponProperty", "Versatile"), "dice": m[1]})
            continue
        m = re.match(r"^Two-Handed \(unless mounted\)$", part)
        if m:
            props.append({"property": ref("weaponProperty", "Two-Handed"), "unlessMounted": True})
            continue
        if part not in ("Finesse", "Heavy", "Light", "Loading", "Reach", "Two-Handed"):
            raise ValueError(f"weapon property {part!r}")
        props.append({"property": ref("weaponProperty", part)})
    return props


def weapons(t: Table) -> list[dict]:
    out = []
    for category, r in _category_rows(t):
        name, damage, props, mastery, wt, price = r
        m = re.match(r"^(\d+d\d+|\d+) (\w+)$", damage)
        if not m or m[2].lower() not in DAMAGE_TYPES:
            raise ValueError(f"{name}: damage {damage!r}")
        cat = category.split()  # "Simple Melee Weapons"
        out.append({
            "id": ref("item", name),
            "name": name,
            "kind": "weapon",
            "category": cat[0].lower(),
            "type": cat[1].lower(),
            "damage": {"dice": m[1], "type": m[2].lower()},
            "properties": weapon_properties(props),
            "mastery": ref("mastery", mastery),
            "weight": weight(wt),
            "cost": cost(price),
        })
    return out


# --------------------------------------------------------------------------- armor


def armor(t: Table) -> list[dict]:
    out = []
    for category, r in _category_rows(t):
        name, ac, strength, stealth, wt, price = r
        cat = category.split()[0].lower()  # Light / Medium / Heavy / Shield
        times = re.search(r"\((.+)\)", category)
        entry: dict = {"id": ref("item", name), "name": name, "kind": "armor", "category": cat,
                       "weight": weight(wt), "cost": cost(price)}  # fmt: skip
        if cat == "shield":
            entry["ac"] = {"bonus": int(ac.lstrip("+"))}
        else:
            m = re.match(r"^(\d+)(?: \+ Dex modifier(?: \(max (\d+)\))?)?$", ac)
            if not m:
                raise ValueError(f"{name}: AC {ac!r}")
            entry["ac"] = {"base": int(m[1]), "dex": "+ Dex" in ac}
            if m[2]:
                entry["ac"]["maxDex"] = int(m[2])
        sm = re.match(r"^Str (\d+)$", strength)
        if sm:
            entry["strength"] = int(sm[1])
        if stealth == "Disadvantage":
            entry["stealthDisadvantage"] = True
        if times:
            entry["donDoff"] = times[1]
        out.append(entry)
    return out


# --------------------------------------------------------------------------- tools


TOOL_TITLE = re.compile(r"^(.+?) \((Varies|[\d,]+ [CSEGP]P)\)$")


def tools(part: list[Block], errors: list[str]) -> list[dict]:
    out = []
    for h, body in sections(part, 4):
        category = "artisan" if h.text.startswith("Artisan") else "other"
        k = 0
        while k < len(body):
            b = body[k]
            m = TOOL_TITLE.match(b.text) if isinstance(b, Paragraph) else None
            if not m or not all(r.bold for r in b.runs if r.text.strip()):
                k += 1
                continue
            f, _ = fields(body[k + 1 : k + 4])
            k += 1
            name = m[1]
            entry: dict = {"id": ref("item", name), "name": name, "kind": "tool", "category": category,
                           "ability": ABILITIES.get(f.get("Ability", "").lower()),
                           "weight": weight(f.get("Weight", "")), "cost": cost(m[2])}  # fmt: skip
            if not entry["ability"]:
                errors.append(f"tool {name}: ability {f.get('Ability')!r}")
            entry["utilize"] = [
                {"text": u.strip(), **({"dc": int(d)} if (d := (re.search(r"\(DC (\d+)\)", u) or [None, None])[1]) else {})}
                for u in re.split(r",\s*or\s+|,\s+(?=[A-Z])", f.get("Utilize", ""))
                if u.strip()
            ]
            if "Craft" in f:
                # Resolved to item IDs once every item is known (see resolve_names).
                entry["craft"] = [c.strip("_ ") for c in re.split(r",\s*(?![^()]*\))", f["Craft"]) if c.strip()]
            if "Variants" in f:
                entry["variants"] = [
                    {"name": v[0].strip(), "id": ref("item", v[0].strip()), "cost": cost(v[1]),
                     **({"weight": weight(v[2])} if v[2] else {})}  # fmt: skip
                    for v in re.findall(r"([\w' -]+?) \(([\d,]+ [CSEGP]P)(?:, ([\d½/ ]+ lb\.))?\)", f["Variants"])
                ]
            out.append(entry)
    return out


# --------------------------------------------------------------------------- gear


GEAR_HEADING = re.compile(r"^(.+?) \((.+)\)$")


def gear(part: list[Block], errors: list[str]) -> list[dict]:
    table = next(b for b in part if isinstance(b, Table) and b.title == "Adventuring Gear")
    items: dict[str, dict] = {}
    for row in table.rows:
        if len(row) != 3:
            errors.append(f"Adventuring Gear row {row}")
            continue
        name, wt, price = row
        items[name] = {"id": ref("item", name), "name": name, "kind": "gear", "weight": weight(wt), "cost": cost(price)}
        if not items[name]["cost"]:
            items[name]["costText"] = price
    for h, body in sections(part, 4):
        m = GEAR_HEADING.match(h.text)
        name = m[1] if m else h.text
        entry = items.get(name)
        if entry is None and len(items) < 50:
            # The table didn't parse (the PDF reader): describe the item from its heading.
            entry = items.setdefault(name, {"id": ref("item", name), "name": name, "kind": "gear"})
        if entry is None:
            # One heading for several rows: "Spell Scroll (Cantrip, 30 GP; Level 1, 50 GP)".
            group = [e for n, e in items.items() if n.startswith(f"{name} (")]
            if not group:
                errors.append(f"gear heading {h.text!r} has no row in the Adventuring Gear table")
                continue
            for e in group:
                e["text"] = markdown(body, h.level)
            continue
        entry["text"] = markdown([b for b in body if not (isinstance(b, Table) and b.title == "Adventuring Gear")], h.level)
        for sub in (b for b in body if isinstance(b, Table) and b.title != "Adventuring Gear"):
            entry.setdefault("variants", [])
            for row in sub.rows:
                row_d = dict(zip(sub.header, row))
                vname = row[0]
                variant: dict = {"name": vname, "id": ref("item", vname), "cost": cost(row_d.get("Cost", ""))}
                if "Weight" in row_d:
                    variant["weight"] = weight(row_d["Weight"])
                if "Amount" in row_d:
                    variant["amount"] = int(row_d["Amount"])
                    variant["storage"] = ref("item", row_d["Storage"])
                entry["variants"].append(variant)
    missing = [n for n, e in items.items() if "text" not in e]
    if missing:
        errors.append(f"gear without a description: {missing}")
    return list(items.values())


# --------------------------------------------------------------------------- rules


def run_in_definitions(kind: str, part: list[Block]) -> list[dict]:
    out = []
    for b in part:
        if isinstance(b, Paragraph) and b.lead and b.runs[0].bold:
            out.append({"id": ref(kind, b.lead), "name": b.lead, "text": b.after_lead()})
    return out


def aliases(items: list[dict]) -> dict[str, str]:
    """Name → item ID, including natural word order for inverted names ("Bottle, Glass"
    is also "Glass Bottle") and plural/singular forms."""
    out: dict[str, str] = {}
    for e in items:
        for v in [e, *e.get("variants", [])]:
            name = v["name"]
            names = {name, name.rstrip("s")}
            if ", " in name:
                head, tail = name.split(", ", 1)
                names |= {f"{tail} {head}", f"{tail} {head}".rstrip("s")}
            for n in names:
                out.setdefault(n.lower(), v["id"])
    out["case"] = ref("item", "Case, Crossbow Bolt")  # the Ammunition table's storage for Bolts
    return out


def resolve_names(out: dict) -> None:
    """Craft lists and ammunition storage name items in prose; turn them into IDs. A
    phrase that isn't one item ("Any Melee weapon (except Club…)") stays as text."""
    items = out.get("weapons", []) + out.get("armor", []) + out.get("tools", []) + out.get("gear", [])
    names = aliases(items)
    for t in out.get("tools", []):
        if "craft" in t:
            t["craft"] = [{"item": names[c.lower()]} if c.lower() in names else {"text": c} for c in t["craft"]]
    for g in out.get("gear", []):
        for v in g.get("variants", []):
            if "storage" in v:
                key = v["storage"].removeprefix("srd:item/").replace("-", " ")
                v["storage"] = names.get(key, v["storage"])


# Weapons whose ammunition isn't the plural of the name in their Properties column.
AMMUNITION = {
    ("Sling", "srd:item/bullet"): "srd:item/bullets-sling",
    ("Musket", "srd:item/bullet"): "srd:item/bullets-firearm",
    ("Pistol", "srd:item/bullet"): "srd:item/bullets-firearm",
}


def parse(blocks: list[Block], errors: list[str]) -> dict:
    weapons_part = _section(blocks, "Weapons", 2)
    armor_part = _section(blocks, "Armor", 2)
    out: dict = {}
    tables = {b.title: b for b in blocks if isinstance(b, Table) and b.title}
    try:
        out["weapons"] = weapons(tables["Weapons"])
        out["armor"] = armor(tables["Armor"])
    except (KeyError, ValueError) as e:
        errors.append(f"equipment: {e}")
    out["weaponProperties"] = run_in_definitions("weaponProperty", _section(weapons_part, "Properties", 3))
    out["masteries"] = run_in_definitions("mastery", _section(weapons_part, "Mastery Properties", 3))
    out["tools"] = tools(_section(blocks, "Tools", 2), errors)
    out["gear"] = gear(_section(blocks, "Adventuring Gear", 2), errors)
    mounts = _section(blocks, "Mounts and Vehicles", 2)
    out["mountsAndVehicles"] = {
        "text": markdown([b for b in mounts if not isinstance(b, Table)], 2),
        "tables": [table_json(b) for b in mounts if isinstance(b, Table)],
    }
    out["services"] = [
        {"title": t, **table_json(tables[t])}
        for t in ("Food, Drink, and Lodging", "Hirelings", "Spellcasting Services", "Coin Values")
        if t in tables
    ]
    resolve_names(out)
    # References must resolve: masteries, properties, ammunition and storage.
    ids = {e["id"] for k in ("weapons", "armor", "tools", "gear") for e in out.get(k, [])}
    ids |= {v["id"] for e in out.get("gear", []) for v in e.get("variants", [])}
    ids |= {v["id"] for e in out.get("tools", []) for v in e.get("variants", [])}
    rule_ids = {e["id"] for e in out["weaponProperties"] + out["masteries"]}
    for w in out.get("weapons", []):
        for p in w["properties"]:
            if p["property"] not in rule_ids:
                errors.append(f"{w['name']}: unknown property {p['property']}")
            if "ammunition" in p:
                p["ammunition"] = AMMUNITION.get((w["name"], p["ammunition"]), p["ammunition"] + "s")
                if p["ammunition"] not in ids:
                    errors.append(f"{w['name']}: unknown ammunition {p['ammunition']}")
        if w["mastery"] not in rule_ids:
            errors.append(f"{w['name']}: unknown mastery {w['mastery']}")
    return out


if __name__ == "__main__":  # pragma: no cover
    import json
    import sys

    from . import mdsource

    errs: list[str] = []
    result = parse(mdsource.read("equipment"), errs)
    if "-a" in sys.argv:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    print("\n".join(errs), file=sys.stderr)
    print({k: len(v) for k, v in result.items()}, file=sys.stderr)

"""Builds the SRD pack the apps ship: Shared/packs/srd-5.2/.

    uv run python -m srd.build          # write the pack
    uv run python -m srd.build --check  # fail if the committed pack is out of date

Steps: parse the Markdown (primary) and the PDF (cross-check); stop on unreviewed
differences; take the PDF's fields where a review chose them; apply text-fixes.json;
check that every `srd:` reference resolves; write one JSON file per kind plus pack.json.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from . import classes, crosscheck, effects, equipment, glossary, magic_items, mdsource, monsters, origins, spells
from .blocks import Table
from .common import ABILITIES, ref, slug
from .pdftext import ROOT
from .source import Source

OUT = ROOT / "Shared" / "packs" / "srd-5.2"
FIXES = Path(__file__).resolve().parents[1] / "annotations" / "text-fixes.json"
BUILTIN = ROOT / "Shared" / "data" / "builtin-packs.json"

FORMAT = 1  # bump when the shape of the pack files changes incompatibly


class BuildError(RuntimeError):
    pass


# --------------------------------------------------------------------------- helpers


def walk(node, fn):
    """Call fn on every dict in a JSON tree (depth first), replacing it with the result."""
    if isinstance(node, dict):
        node = fn(node)
        return {k: walk(v, fn) for k, v in node.items()}
    if isinstance(node, list):
        return [walk(v, fn) for v in node]
    return node


def index(tree) -> dict[str, dict]:
    out: dict[str, dict] = {}

    def visit(d: dict) -> dict:
        if isinstance(d.get("id"), str):
            out.setdefault(d["id"], d)
        return d

    walk(tree, visit)
    return out


def table_rows(chapter: str, title: str) -> list[list[str]]:
    for b in mdsource.read(chapter):
        if isinstance(b, Table) and b.title == title:
            return b.rows
    raise BuildError(f"{chapter}: no table {title!r}")


def number(text: str) -> int | None:
    t = text.replace(",", "").replace("−", "-").replace("+", "").strip()
    return int(t) if re.fullmatch(r"-?\d+", t) else None


# --------------------------------------------------------------------------- rules


def rules() -> dict:
    skills = [
        {"id": ref("skill", name), "name": name, "ability": ABILITIES[ability.lower()], "text": uses}
        for name, ability, uses in table_rows("playing-the-game", "Skills")
    ]
    advancement = [
        {"level": number(lv), "xp": number(xp), "proficiencyBonus": number(pb)}
        for lv, xp, pb in table_rows("character-creation", "Character Advancement")
    ]
    point_costs = {str(number(s)): number(c) for s, c in table_rows("character-creation", "Ability Score Point Costs")}
    by_class = {
        ref("class", row[0]): dict(zip(("str", "dex", "con", "int", "wis", "cha"), (number(v) for v in row[1:])))
        for row in table_rows("character-creation", "Standard Array by Class")
    }
    slots = [[number(v) or 0 for v in row[1:]] for row in table_rows("character-creation", "Multiclass Spellcaster: Spell Slots per Spell Level")]
    languages = [
        {"id": ref("language", name), "name": name, "rarity": "standard", **({"roll": roll} if roll not in ("—", "") else {})}
        for roll, name in table_rows("character-creation", "Standard Languages")
    ] + [{"id": ref("language", row[0].rstrip("*")), "name": row[0].rstrip("*"), "rarity": "rare"}
         for row in table_rows("character-creation", "Rare Languages")]  # fmt: skip
    # Secret languages granted by class features (Druidic; Rogue's Thieves' Cant).
    languages += [{"id": ref("language", n), "name": n, "rarity": "secret", "grantedBy": f}
                  for n, f in (("Druidic", "srd:feature/druid-druidic"), ("Thieves’ Cant", "srd:feature/rogue-thieves-cant"))]
    return {
        "abilities": [{"id": ref("ability", n), "key": k, "name": n.title()} for n, k in ABILITIES.items()],
        "skills": skills,
        "advancement": advancement,
        "abilityScores": {
            "standardArray": [15, 14, 13, 12, 10, 8],
            "standardArrayByClass": by_class,
            "pointBuy": {"budget": 27, "costs": point_costs},
        },
        "multiclassSpellSlots": slots,
        "languages": languages,
        "trinkets": [{"roll": r, "text": t} for r, t in table_rows("character-creation", "Trinkets")],
    }


def check_rules(r: dict) -> None:
    if [a["level"] for a in r["advancement"]] != list(range(1, 21)):
        raise BuildError("Character Advancement levels")
    if len(r["skills"]) != 18 or len(r["multiclassSpellSlots"]) != 20:
        raise BuildError("skills or multiclass slots incomplete")
    # The 27-point budget and the standard array are stated in the text; make sure the
    # text still says so, so a changed source can't leave these silently wrong.
    text = " ".join(" ".join(b.markdown().split()) for b in mdsource.read("character-creation") if hasattr(b, "markdown"))
    for phrase in ("You have 27 points to spend", "15, 14, 13, 12, 10, 8"):
        if phrase not in text:
            raise BuildError(f"character creation text no longer says {phrase!r}")


# --------------------------------------------------------------------------- build


def collect(errors: list[str], src: Source | None = None) -> dict:
    import pymupdf

    from .pdftext import SRD_PDF

    pdf_text = "\n".join(p.get_text() for p in pymupdf.open(SRD_PDF))
    co = mdsource.read("character-origins")
    entries, conditions, conventions = glossary.glossary(mdsource.read("rules-glossary"), errors)
    mi_blocks = mdsource.read("magic-items")
    sp = spells.parse(mdsource.read("spells"), errors)
    cls, subs = classes.parse(mdsource.read("classes"), errors)
    classes.complete_spell_lists(cls, sp)
    errors.extend(classes.check(cls, subs, sp))
    eq = equipment.parse(mdsource.read("equipment"), errors)
    content = {
        "spells": sp,
        "classes": cls,
        "subclasses": subs,
        "species": origins.species(co, errors),
        "backgrounds": origins.backgrounds(co, errors),
        "feats": origins.feats(mdsource.read("feats"), errors),
        "items": eq["weapons"] + eq["armor"] + eq["tools"] + eq["gear"],
        "magicItems": magic_items.parse(mi_blocks, errors),
        "monsters": monsters.parse([(c, mdsource.read(c)) for c in ("monsters-A-Z", "animals")], errors, pdf_text),
        "conditions": conditions,
        "glossary": {"conventions": conventions["text"], "entries": entries},
        "reference": glossary.reference(mdsource.read, magic_items.rules_sections(mi_blocks)),
        "rules": {
            **rules(),
            "weaponProperties": eq["weaponProperties"],
            "masteries": eq["masteries"],
            "mountsAndVehicles": eq["mountsAndVehicles"],
            "services": eq["services"],
        },
    }
    if src is not None:
        content = prefer_pdf(content, src)
    return content


def prefer_pdf(content: dict, src: Source) -> dict:
    """Where a review chose the PDF, take the PDF's fields for that entry."""
    reviewed = {k: v for k, v in crosscheck.load_reviewed().items() if isinstance(v, dict) and v.get("use") == "pdf"}
    if not reviewed:
        return content
    ignored: list[str] = []
    pdf_tree = [
        spells.parse(src.blocks(104, 175), ignored),
        list(classes.parse(src.blocks(28, 82), ignored)),
        origins.species(src.blocks(82, 88), ignored),
        origins.backgrounds(src.blocks(82, 88), ignored),
        origins.feats(src.blocks(86, 88), ignored),
    ]
    pdf = index(pdf_tree)
    used: set[str] = set()

    def replace(d: dict) -> dict:
        r = reviewed.get(d.get("id"))
        if not r:
            return d
        p = pdf.get(d["id"])
        if p is None:
            raise BuildError(f"{d['id']}: review says use the PDF, but the PDF reader has no such entry")
        used.add(d["id"])
        fields = set(r.get("fields", crosscheck.TEXT_FIELDS))
        return {**d, **{k: v for k, v in p.items() if k in fields}}

    content = walk(content, replace)
    unused = set(reviewed) - used
    if unused:
        raise BuildError(f"reviews choose the PDF for entries not in the pack: {sorted(unused)}")
    return content


def apply_fixes(content: dict) -> tuple[dict, list[dict]]:
    fixes = json.loads(FIXES.read_text())["fixes"]
    done: set[int] = set()

    def fix(d: dict) -> dict:
        for k, f in enumerate(fixes):
            if d.get("id") == f["id"]:
                value = d.get(f["field"], "")
                if f["from"] not in value:
                    raise BuildError(f"text fix for {f['id']}: {f['from']!r} not found in {f['field']}")
                d = {**d, f["field"]: value.replace(f["from"], f["to"], 1)}
                if f.get("clarification", {}).get("status") == "awaiting":
                    c = f["clarification"]
                    # Shown on the entry in the app; the candidate text itself never ships.
                    d["clarification"] = {
                        "status": "awaiting",
                        "with": c["with"],
                        "since": c["asked"],
                        "field": f["field"],
                        "note": f"{f['why']} Awaiting clarification from {c['with']} on whether the full text is part of the SRD.",
                    }
                done.add(k)
        return d

    content = walk(content, fix)
    missing = [fixes[k]["id"] for k in range(len(fixes)) if k not in done]
    if missing:
        raise BuildError(f"text fixes for entries not in the pack: {missing}")
    return content, fixes


REF = re.compile(r"^srd:[a-zA-Z]+/[a-z0-9-]+$")


def check_references(content: dict) -> list[str]:
    ids = set(index(content))
    problems = []

    def visit(node, path):
        if isinstance(node, dict):
            for k, v in node.items():
                if k != "id":
                    visit(v, f"{path}.{k}")
        elif isinstance(node, list):
            for i, v in enumerate(node):
                visit(v, f"{path}[{i}]")
        elif isinstance(node, str) and REF.match(node) and node not in ids:
            problems.append(f"{path}: {node} doesn't exist")

    visit(content, "pack")
    return problems


def manifest(fixes: list[dict]) -> dict:
    builtin = next(p for p in json.loads(BUILTIN.read_text())["packs"] if p["id"] == "srd-5.2")
    return {
        "format": FORMAT,
        "id": builtin["id"],
        "system": builtin["system"],
        "kind": "pack",
        "name": builtin["name"],
        "version": builtin["version"],
        "revision": builtin["revision"],
        "license": builtin["license"],
        "attribution": builtin["attribution"],
        "readOnly": True,
        "dependsOn": [],
        "files": [f"{k}.json" for k in FILES],
        "source": {
            "markdown": f"downfallx/dnd-5e-srd-markdown@{mdsource.commit()}",
            "pdf": "SRD_CC_v5.2.1.pdf",
            "generator": "tools/srd-convert",
        },
        # CC-BY-4.0 asks us to indicate changes made to the material.
        "changes": [
            {"entry": f["id"], "field": f["field"], "why": f["why"],
             **({"clarification": "awaiting"} if f.get("clarification", {}).get("status") == "awaiting" else {})}
            for f in fixes
        ],  # fmt: skip
    }


FILES = ["spells", "classes", "subclasses", "species", "backgrounds", "feats", "items", "magicItems", "monsters",
         "conditions", "glossary", "rules", "reference"]  # fmt: skip


def render(content: dict, fixes: list[dict]) -> dict[str, str]:
    out = {"pack.json": json.dumps(manifest(fixes), indent=2, ensure_ascii=False) + "\n"}
    for k in FILES:
        out[f"{k}.json"] = json.dumps(content[k], indent=1, ensure_ascii=False) + "\n"
    return out


def main(argv: list[str]) -> int:
    errors: list[str] = []
    # --skip-crosscheck: for quick local iteration on annotations only; tests run the full check.
    if "--skip-crosscheck" not in argv and crosscheck.run() != 0:
        print("cross-check has unreviewed differences or parse errors; see crosscheck-report.md", file=sys.stderr)
        return 1
    src = Source()
    try:
        content = collect(errors, src)
        content, fixes = apply_fixes(content)
        content = effects.apply(content, errors)
    except BuildError as e:
        print(f"build: {e}", file=sys.stderr)
        return 1
    check_rules(content["rules"])
    errors += check_references(content)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    files = render(content, fixes)
    if "--check" in argv:
        stale = [n for n, text in files.items() if not (OUT / n).exists() or (OUT / n).read_text() != text]
        if stale:
            print(f"pack is out of date: {stale}; run `uv run python -m srd.build`", file=sys.stderr)
            return 1
        print("pack is up to date", file=sys.stderr)
        return 0
    OUT.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (OUT / name).write_text(text, encoding="utf-8")
    counts = {k: len(content[k]) for k in FILES if isinstance(content[k], list)}
    done, total = effects.coverage(content)
    print(f"wrote {OUT.relative_to(ROOT)}: {counts}; effects annotated: {done}/{total}", file=sys.stderr)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main(sys.argv[1:]))

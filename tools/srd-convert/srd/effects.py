"""Hand-written effects (annotations/effects/*.json), checked and attached to the pack.

Each file maps an entry ID (feature, subclass feature, species trait or option, feat
benefit, class option) to its list of effects (Shared/schema/dnd-5.2/effects.schema.json).
An entry that only describes something has `[{"type": "text"}]`: annotated on purpose, so
the coverage report can tell "nothing to compute" from "not done yet".

Checks: the schema; formulas use only known variables for where they are (`col.*` only
inside a class or its subclasses, and only that class's columns); local IDs (resources,
toggles, choices) are unique and referenced IDs exist; every annotated ID is a real entry.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from jsonschema import Draft202012Validator

from .pdftext import ROOT

ANNOTATIONS = Path(__file__).resolve().parents[1] / "annotations" / "effects"
SCHEMA = ROOT / "Shared" / "schema" / "dnd-5.2" / "effects.schema.json"
COVERAGE = Path(__file__).resolve().parents[1] / "annotations-coverage.md"

FUNCTIONS = {"min", "max", "floor", "ceil", "round", "abs"}
ABILITY_VARS = {"str", "dex", "con", "int", "wis", "cha"}
BASE_VARS = ABILITY_VARS | {f"score.{a}" for a in ABILITY_VARS} | {"pb", "level", "spellMod"}
IDENT = re.compile(r"(?<![\w.])([A-Za-z_][\w]*(?:\.[\w]+)?)")
DICE = re.compile(r"\b\d*d\d+\b")

FORMULA_KEYS = {"max", "amount", "formula", "bonus", "count", "range", "dice", "uses", "prepared", "cantrips",
                "die", "dc", "until", "spend"}  # fmt: skip


def load() -> dict[str, list]:
    out: dict[str, list] = {}
    for path in sorted(ANNOTATIONS.glob("*.json")):
        data = json.loads(path.read_text())
        for key, effects in data.items():
            if key.startswith("_"):
                continue
            if key in out:
                raise ValueError(f"{path.name}: {key} is annotated twice")
            out[key] = effects
    return out


def owners(content: dict) -> dict[str, dict]:
    """Every annotatable entry: id → {kind, entry, class (slug, for col.*), columns}."""
    out: dict[str, dict] = {}
    classes = {c["id"]: c for c in content["classes"]}
    for c in content["classes"]:
        cols = set(c.get("table", {}))
        key = c["id"].split("/")[1]
        for f in c.get("features", []):
            out[f["id"]] = {"kind": "class feature", "entry": f, "class": key, "columns": cols}
        for g in c.get("optionGroups", []):
            for o in g["options"]:
                out[o["id"]] = {"kind": "class option", "entry": o, "class": key, "columns": cols}
    for s in content["subclasses"]:
        parent = classes[s["class"]]
        cols = set(parent.get("table", {}))
        for f in s["features"]:
            out[f["id"]] = {"kind": "subclass feature", "entry": f, "class": s["class"].split("/")[1], "columns": cols}
    for sp in content["species"]:
        for t in sp["traits"]:
            out[t["id"]] = {"kind": "species trait", "entry": t, "class": None, "columns": set()}
            for o in t.get("options", []):
                out[o["id"]] = {"kind": "species option", "entry": o, "class": None, "columns": set()}
    for f in content["feats"]:
        for b in f["benefits"]:
            out[b["id"]] = {"kind": "feat benefit", "entry": b, "class": None, "columns": set()}
    return out


def formulas(node, path=""):
    """(path, formula string) for every formula-valued field in an effect tree."""
    if isinstance(node, dict):
        ids = {"spend"} if node.get("type") == "toggle" else set()
        if node.get("type") in ("action", "attack"):
            ids.add("uses")
        for k, v in node.items():
            if k in ids:
                continue
            if k in FORMULA_KEYS and isinstance(v, dict) and "byLevel" in v:
                for lv, x in v["byLevel"].items():
                    if isinstance(x, str):
                        yield f"{path}.{k}.byLevel.{lv}", x
                continue
            if k in FORMULA_KEYS and isinstance(v, str) and v != "all" and k != "range" or (k == "range" and isinstance(v, str) and node.get("type") == "sense"):
                yield f"{path}.{k}", v
            yield from formulas(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from formulas(v, f"{path}[{i}]")


def check_formula(text: str, owner: dict, class_slugs: set[str]) -> list[str]:
    problems = []
    if text.count("(") != text.count(")"):
        problems.append(f"unbalanced parentheses in {text!r}")
    stripped = DICE.sub(" ", text)
    for name in IDENT.findall(stripped):
        if name in FUNCTIONS or name in BASE_VARS:
            continue
        if name.startswith("col."):
            if owner["class"] is None:
                problems.append(f"{name} outside a class")
            elif name[4:] not in owner["columns"]:
                problems.append(f"{name}: the class table has no such column")
            continue
        if name.startswith("level.") and name[6:] in class_slugs:
            continue
        problems.append(f"unknown variable {name!r} in {text!r}")
    return problems


def local_ids(effects, out=None):
    out = [] if out is None else out
    for e in effects:
        if isinstance(e, dict):
            if e.get("type") in ("resource", "toggle", "choice") and "id" in e:
                out.append(e["id"])
            for k in ("effects",):
                if k in e:
                    local_ids(e[k], out)
            for o in e.get("options", []) if isinstance(e.get("options"), list) else []:
                local_ids(o.get("effects", []), out)
    return out


def referenced_locals(node, out=None):
    out = set() if out is None else out
    if isinstance(node, dict):
        for k in ("spend", "uses", "resource", "toggle"):
            v = node.get(k)
            if isinstance(v, str) and re.fullmatch(r"[a-z][a-zA-Z0-9-]*", v) and not (k == "spend" and v.isdigit()):
                if not (k == "uses" and node.get("type") == "grantSpell"):
                    out.add(v)
        for v in node.values():
            referenced_locals(v, out)
    elif isinstance(node, list):
        for v in node:
            referenced_locals(v, out)
    return out


def choices(node, out=None) -> dict[str, set[str]]:
    """Inline choices: choice id → option ids."""
    out = {} if out is None else out
    if isinstance(node, dict):
        if node.get("type") == "choice" and isinstance(node.get("options"), list):
            out[node["id"]] = {o["id"] for o in node["options"]}
        for v in node.values():
            choices(v, out)
    elif isinstance(node, list):
        for v in node:
            choices(v, out)
    return out


def choice_refs(node, path="", out=None):
    out = [] if out is None else out
    if isinstance(node, dict):
        if isinstance(node.get("choice"), str) and "=" in node["choice"]:
            out.append((path, node["choice"]))
        for k, v in node.items():
            choice_refs(v, f"{path}.{k}", out)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            choice_refs(v, f"{path}[{i}]", out)
    return out


def apply(content: dict, errors: list[str]) -> dict:
    """Validate the annotations, attach them as `effects`, and write the coverage report."""
    annotations = load()
    validator = Draft202012Validator(json.loads(SCHEMA.read_text()))
    entries = owners(content)
    class_slugs = {c["id"].split("/")[1] for c in content["classes"]}
    all_locals: dict[str, str] = {}
    for key, effects in annotations.items():
        owner = entries.get(key)
        if owner is None:
            errors.append(f"annotation for {key}, which isn't an annotatable entry")
            continue
        for err in validator.iter_errors(effects):
            errors.append(f"{key}: {'/'.join(map(str, err.absolute_path))}: {err.message[:200]}")
        for path, f in formulas(effects):
            for p in check_formula(f, owner, class_slugs):
                errors.append(f"{key}{path}: {p}")
        for lid in local_ids(effects):
            if lid in all_locals and all_locals[lid] != key:
                errors.append(f"{key}: local id {lid!r} is also defined by {all_locals[lid]}")
            all_locals[lid] = key
        owner["entry"]["effects"] = effects
    for key in {k for k, e in annotations.items() if k in entries}:
        for ref_ in referenced_locals(annotations[key]):
            if ref_ not in all_locals and ref_ not in {"all"}:
                errors.append(f"{key}: refers to {ref_!r}, which no annotation defines")
    known = choices(annotations)
    for key, effects_ in annotations.items():
        for path, ref_ in choice_refs(effects_):
            cid, _, opt = ref_.partition("=")
            if cid not in known:
                errors.append(f"{key}{path}: no choice {cid!r}")
            elif opt not in known[cid]:
                errors.append(f"{key}{path}: choice {cid!r} has no option {opt!r}")
    write_coverage(entries, annotations)
    return content


def write_coverage(entries: dict[str, dict], annotations: dict[str, list]) -> None:
    by_kind: dict[str, list[str]] = {}
    done: dict[str, int] = {}
    for key, owner in entries.items():
        done.setdefault(owner["kind"], 0)
        if key in annotations:
            done[owner["kind"]] += 1
        else:
            by_kind.setdefault(owner["kind"], []).append(key)
    total = len(entries)
    annotated = sum(done.values())
    lines = [
        "# Effects annotation coverage",
        "",
        f"{annotated} of {total} entries annotated. Generated by `uv run python -m srd.build`.",
        "",
        "| Kind | Annotated | Total |",
        "|---|---|---|",
    ]
    for kind in sorted(done):
        lines.append(f"| {kind} | {done[kind]} | {done[kind] + len(by_kind.get(kind, []))} |")
    for kind in sorted(by_kind):
        lines += ["", f"## Not yet annotated: {kind}", ""] + [f"- `{k}`" for k in sorted(by_kind[kind])]
    COVERAGE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def coverage(content: dict) -> tuple[int, int]:
    entries = owners(content)
    annotations = load()
    return sum(1 for k in entries if k in annotations), len(entries)

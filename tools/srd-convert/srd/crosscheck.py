"""Compares what the converter reads from the Markdown with what it reads from the PDF.

The Markdown is the primary input, but it's a community transcription; the PDF is the
official text. Each section parser runs on both, and every disagreement is written to
`crosscheck-report.md`:

- structured fields (level, range, damage…) must match exactly;
- text is compared word by word after normalising quotes, dashes and markup, and every
  differing passage is listed with a few words of context.

Differences are expected where the PDF reader itself is weak (tables, stat blocks), so the
report is reviewed by a person, not treated as a failure. Run:

    uv run python -m srd.crosscheck
"""

from __future__ import annotations

import difflib
import re
import sys
from pathlib import Path

from . import classes, mdsource, origins, spells
from .source import Source

HERE = Path(__file__).resolve().parents[1]
REPORT = HERE / "crosscheck-report.md"
# Differences a person has checked against the PDF, keyed by entry ID, with the verdict.
# An entry's note is dropped automatically once it no longer differs.
REVIEWED_FILE = HERE / "crosscheck-reviewed.json"

TEXT_FIELDS = {"text", "higherLevels", "cantripUpgrade", "intro", "level1", "multiclass", "tagline"}
IGNORED = {"source", "statBlocks"}


def words(text: str) -> list[str]:
    t = re.sub(r"<[^>]+>", " ", text or "")
    t = re.sub(r"[*_]", "", t)
    t = re.sub(r"[#|>•]", " ", t)
    t = t.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    t = re.sub(r"[—–-]", " ", t)
    t = re.sub(r"\s+([.,;:])", r"\1", t)
    return t.split()


def text_diffs(pdf: str, md: str, context: int = 4) -> list[str]:
    a, b = words(pdf), words(md)
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        before = " ".join(a[max(0, i1 - context) : i1])
        out.append(
            f"…{before} [PDF: {' '.join(a[i1:i2]) or '∅'}] [MD: {' '.join(b[j1:j2]) or '∅'}] "
            f"{' '.join(a[i2 : i2 + context])}…"
        )
    return out


def compare(kind: str, pdf: list[dict], md: list[dict], reviewed: dict[str, dict]) -> tuple[list[str], int, set[str]]:
    """Report lines for one kind of entry, how many unreviewed entries differ, and which
    entries differ at all."""
    lines: list[str] = []
    seen: set[str] = set()
    a = {e["id"]: e for e in pdf}
    b = {e["id"]: e for e in md}
    for missing in sorted(set(a) - set(b)):
        lines.append(f"- `{missing}`: only in the PDF")
    for extra in sorted(set(b) - set(a)):
        lines.append(f"- `{extra}`: only in the Markdown")
    differing = 0
    for key in sorted(a.keys() & b.keys()):
        entry: list[str] = []
        for field in sorted((set(a[key]) | set(b[key])) - IGNORED):
            x, y = a[key].get(field), b[key].get(field)
            if field in TEXT_FIELDS:
                for d in text_diffs(x or "", y or ""):
                    entry.append(f"  - {field}: {d}")
            elif x != y:
                entry.append(f"  - **{field}** differs: PDF `{x}` · MD `{y}`")
        if entry:
            seen.add(key)
            if key in reviewed:
                r = reviewed[key]
                lines.append(f"- `{key}` ({a[key].get('name')}): reviewed, use **{r['use'].upper()}**. {r['note']}")
                continue
            differing += 1
            lines.append(f"- `{key}` ({a[key].get('name')}): **not reviewed**")
            lines.extend(entry)
    return lines, differing, seen


def class_entries(parsed: tuple[list[dict], list[dict]]) -> list[dict]:
    """Classes, subclasses, features and options as flat entries to compare."""
    cls, subs = parsed
    out: list[dict] = []
    for c in cls:
        entry = {k: v for k, v in c.items() if k not in ("features", "optionGroups", "becoming", "spellList", "startingEquipment", "weapons")}
        entry["spellList"] = sorted(e["spell"] for e in c.get("spellList", []))
        entry["weapons"] = c.get("weapons", {}).get("categories")
        entry["startingEquipment"] = [o["text"] for o in c.get("startingEquipment", {}).get("options", [])]
        entry.update(c.get("becoming", {}))
        out.append(entry)
        out.extend(c.get("features", []))
        for g in c.get("optionGroups", []):
            out.append({"id": g["id"], "name": g["name"], "intro": g["intro"]})
            out.extend(g["options"])
    for sc in subs:
        out.append({k: v for k, v in sc.items() if k != "features"})
        out.extend(sc["features"])
    for e in out:
        e.pop("tables", None)  # tables are compared through the text
    return out


def origin_entries(backgrounds: list[dict], species: list[dict], feats: list[dict]) -> list[dict]:
    out: list[dict] = list(backgrounds)
    for s in species:
        out.append({k: v for k, v in s.items() if k != "traits"})
        for t in s["traits"]:
            out.append({k: v for k, v in t.items() if k != "options"})
            out.extend(t.get("options", []))
    for f in feats:
        out.append({k: v for k, v in f.items() if k != "benefits"})
        out.extend(f["benefits"])
    for e in out:
        e.pop("tables", None)
    return out


def load_reviewed() -> dict[str, dict]:
    import json

    return json.loads(REVIEWED_FILE.read_text()) if REVIEWED_FILE.exists() else {}


def merge(md: list[dict], pdf: list[dict], reviewed: dict[str, dict]) -> list[dict]:
    """The entries to ship: the Markdown's, except where a review chose the PDF's text."""
    by_id = {e["id"]: e for e in pdf}
    out = []
    for e in md:
        r = reviewed.get(e["id"])
        if r and r["use"] == "pdf" and e["id"] in by_id:
            fields = set(r.get("fields", TEXT_FIELDS))
            e = {**e, **{k: v for k, v in by_id[e["id"]].items() if k in fields}}
        out.append(e)
    return out


def run() -> int:
    src = Source()
    report = [
        "# SRD cross-check: Markdown vs PDF",
        "",
        f"Markdown commit `{mdsource.commit()}`. Generated by `uv run python -m srd.crosscheck`;",
        "review every difference against the PDF (the official text).",
        "",
    ]
    import json

    reviewed: dict[str, dict] = json.loads(REVIEWED_FILE.read_text()) if REVIEWED_FILE.exists() else {}
    total = 0
    all_seen: set[str] = set()
    errors: list[str] = []
    for kind, parse_md, parse_pdf in [
        ("Spells", lambda: spells.parse(mdsource.read("spells"), errors), lambda: spells.parse(src.blocks(104, 175), errors)),
        ("Backgrounds, species and feats",
         lambda: origin_entries(origins.backgrounds(mdsource.read("character-origins"), errors),
                                origins.species(mdsource.read("character-origins"), errors),
                                origins.feats(mdsource.read("feats"), errors)),
         lambda: origin_entries(origins.backgrounds(src.blocks(82, 88), errors),
                                origins.species(src.blocks(82, 88), errors),
                                origins.feats(src.blocks(86, 88), errors))),
        ("Classes", lambda: class_entries(classes.parse(mdsource.read("classes"), errors)),
         lambda: class_entries(classes.parse(src.blocks(28, 82), errors))),
    ]:
        md, pdf = parse_md(), parse_pdf()
        lines, differing, seen = compare(kind, pdf, md, reviewed)
        all_seen |= seen
        report.append(f"## {kind}: {len(md)} entries, {len(seen)} differ, {differing} not reviewed")
        report.append("")
        report.extend(lines or ["No differences."])
        report.append("")
        total += differing
    if errors:
        report += ["## Parse errors", ""] + [f"- {e}" for e in errors]
    stale = sorted(set(reviewed) - all_seen)
    if stale:
        report += ["## Reviewed notes that no longer apply", ""] + [f"- `{k}`" for k in stale]
    REPORT.write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"{total} unreviewed differences; report: {REPORT}", file=sys.stderr)
    return 1 if total or errors else 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(run())

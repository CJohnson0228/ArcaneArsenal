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

from . import classes, equipment, glossary, magic_items, mdsource, monsters, origins, spells
from .blocks import Table
from .common import slug as slug_
from .source import Source

HERE = Path(__file__).resolve().parents[1]
REPORT = HERE / "crosscheck-report.md"
# Differences a person has checked against the PDF, keyed by entry ID, with the verdict.
# An entry's note is dropped automatically once it no longer differs.
REVIEWED_FILE = HERE / "crosscheck-reviewed.json"

TEXT_FIELDS = {"text", "higherLevels", "cantripUpgrade", "intro", "level1", "multiclass", "tagline", "toolsText"}
IGNORED = {"source", "statBlocks"}


def words(text: str) -> list[str]:
    t = re.sub(r"<[^>]+>", " ", (text or "").replace("\u00ad", "").replace("\u200b", ""))
    t = re.sub(r"[*_]", "", t)
    t = re.sub(r"[#|>•]", " ", t)
    # Quote marks are compared away: the Markdown drops them in table cells, which is
    # punctuation, not content.
    t = re.sub(r"[’‘“”\"]|(?<!\w)'|'(?!\w)", "", t).replace("'", "")
    t = t.replace("½", "1/2").replace("¼", "1/4")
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


def sentences_missing(text: str, pdf_text: str) -> list[str]:
    """Sentences of `text` that don't appear in the PDF's plain text."""
    out = []
    joined = _joined(pdf_text)
    # Table rows are checked by table_rows_in_pdf; a page footer or sidebar can sit inside a
    # sentence, hence the gap allowed between words (every word must still be there, in order).
    prose = "\n".join(ln for ln in text.replace("\\*", "*").splitlines() if not ln.lstrip().startswith("|"))
    prose = re.sub(r"[*_]", "", prose)  # so "**Cleave.** If…" splits after "Cleave."
    for sentence in re.split(r"(?<=[.!?:])\s+|\n+", prose):
        cells = [w for w in normal(sentence).split() if w]
        if len(cells) >= 3 and not _in_order(pdf_text, cells, 120) and not _in_pieces(joined, "".join(cells)):
            out.append(sentence.strip())
    return out


_JOINED: dict[int, str] = {}


def _joined(text: str) -> str:
    """The PDF text without spaces, so words broken across lines still match."""
    if id(text) not in _JOINED:
        _JOINED[id(text)] = text.replace(" ", "")
    return _JOINED[id(text)]


def compare(kind: str, pdf: list[dict], md: list[dict], reviewed: dict[str, dict],
            pdf_text: str) -> tuple[list[str], int, set[str]]:  # fmt: skip
    """Report lines for one kind of entry, how many unreviewed entries differ, and which
    entries differ at all. Entries the PDF reader couldn't produce are checked sentence by
    sentence against the PDF's plain text instead."""
    lines: list[str] = []
    seen: set[str] = set()
    a = {e["id"]: e for e in pdf}
    b = {e["id"]: e for e in md}
    differing = 0
    for key in sorted(set(b) - set(a)):
        missing = [s for f in TEXT_FIELDS if b[key].get(f) for s in sentences_missing(b[key][f], pdf_text)]
        if not missing:
            continue
        seen.add(key)
        if key in reviewed:
            lines.append(f"- `{key}` ({b[key].get('name')}): reviewed, use **{reviewed[key]['use'].upper()}**. {reviewed[key]['note']}")
            continue
        differing += 1
        lines.append(f"- `{key}` ({b[key].get('name')}): **not reviewed**; text not found in the PDF:")
        lines.extend(f"  - {m}" for m in missing)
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
        if "tools" in entry:
            entry["toolsText"] = entry.pop("tools")["text"]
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


def equipment_entries(d: dict) -> list[dict]:
    """Text entries only: the tables are checked row by row against the PDF text instead."""
    out = [dict(e) for e in d.get("weaponProperties", []) + d.get("masteries", [])]
    out += [{"id": g["id"], "name": g["name"], "text": g.get("text", "")} for g in d.get("gear", [])]
    return out


def normal(text: str) -> str:
    t = " ".join(words(text)).lower().replace("−", "-")
    return re.sub(r"(?<=\w)\s+(?=\w)", " ", t)


def _in_order(haystack: str, cells: list[str], window: int = 400) -> bool:
    """Do the cells occur in order, each within `window` characters of the previous one?"""
    start = 0
    while True:
        first = haystack.find(cells[0], start)
        if first < 0:
            return False
        pos, ok = first + len(cells[0]), True
        for c in cells[1:]:
            nxt = haystack.find(c, pos, pos + window + len(c))
            if nxt < 0:
                ok = False
                break
            pos = nxt + len(c)
        if ok:
            return True
        start = first + 1


def _in_pieces(joined: str, sentence: str, pieces: int = 3, minimum: int = 20) -> bool:
    """Is the sentence (spaces removed) made of at most `pieces` long runs, each found in
    the PDF text? Covers a sentence broken by a page or column break, where the rest of it
    continues somewhere else in the text; an inserted clause still fails."""
    pos = 0
    for _ in range(pieces):
        if pos == len(sentence):
            return True
        lo, hi = 0, len(sentence) - pos  # longest prefix of the rest found in the PDF
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if sentence[pos : pos + mid] in joined:
                lo = mid
            else:
                hi = mid - 1
        rest = len(sentence) - pos - lo
        if lo < minimum and rest > 0:
            return False
        pos += lo
    return pos == len(sentence)


def table_rows_in_pdf(src: Source) -> list[str]:
    """Every Markdown table row must appear in the PDF's text, its cells in order. This
    needs no layout analysis, and it's the licence guard for tables."""
    import pymupdf

    doc = pymupdf.open(src.doc.doc.name)
    pdf = normal(" ".join(page.get_text() for page in doc))
    pdf_joined = pdf.replace(" ", "")  # words broken across lines ("callig rapher")
    problems = []
    for chapter in mdsource.CHAPTERS:
        for b in mdsource.read(chapter):
            if not isinstance(b, Table):
                continue
            for row in b.rows:
                cells = [normal(c) for c in row if normal(c)]
                if not cells or _in_order(pdf, cells) or _in_order(pdf_joined, [c.replace(" ", "") for c in cells], 300):
                    continue
                problems.append(f"{chapter}: {b.title or b.header[:3]}: row {row}")
    return problems


def text_only_entries(build_fn) -> list[dict]:
    """Sections the PDF reader doesn't parse: every entry is checked sentence by sentence."""
    return build_fn()


def monster_entries(ms: list[dict]) -> list[dict]:
    out = []
    for m in ms:
        head = [f"AC {m['ac']['value']}", f"HP {m['hp']['average']}", m["senses"]["text"], m["languages"]["text"]]
        out.append({"id": m["id"], "name": m["name"], "text": "\n".join(head)})
        for part in ("traits", "actions", "bonusActions", "reactions", "legendaryActions"):
            for e in m.get(part, []):
                out.append({"id": f"{m['id']}#{part}-{slug_(e['name'])}", "name": f"{m['name']}: {e['name']}", "text": e["text"]})
        if m.get("legendaryActionsIntro"):
            out.append({"id": f"{m['id']}#legendary-intro", "name": m["name"], "text": m["legendaryActionsIntro"]})
    return out


def glossary_entries(e: tuple) -> list[dict]:
    entries, conditions, _ = e
    return entries + [{"id": c["id"], "name": c["name"], "text": c["text"]} for c in conditions]


def reference_entries(chapters: list[dict]) -> list[dict]:
    out = []

    def visit(nodes):
        for n in nodes:
            out.append({"id": n["id"], "name": n["title"], "text": n.get("text", "")})
            visit(n.get("sections", []))

    for c in chapters:
        visit(c["sections"])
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
    import pymupdf

    pdf_text = normal(" ".join(page.get_text() for page in pymupdf.open(src.doc.doc.name)))
    errors: list[str] = []  # from the Markdown: these are real problems
    ignored: list[str] = []  # from the PDF reader: its own limits, not the data's
    co = mdsource.read("character-origins")
    kinds = [
        ("Spells", lambda e: spells.parse(mdsource.read("spells"), e), lambda e: spells.parse(src.blocks(104, 175), e)),
        ("Backgrounds, species and feats",
         lambda e: origin_entries(origins.backgrounds(co, e), origins.species(co, e), origins.feats(mdsource.read("feats"), e)),
         lambda e: origin_entries(origins.backgrounds(src.blocks(82, 88), e), origins.species(src.blocks(82, 88), e),
                                  origins.feats(src.blocks(86, 88), e))),
        ("Classes", lambda e: class_entries(classes.parse(mdsource.read("classes"), e)),
         lambda e: class_entries(classes.parse(src.blocks(28, 82), e))),
        ("Equipment text", lambda e: equipment_entries(equipment.parse(mdsource.read("equipment"), e)),
         lambda e: equipment_entries(equipment.parse(src.blocks(89, 103), e))),
    ]  # fmt: skip
    import pymupdf as _p

    raw = "\n".join(pg.get_text() for pg in _p.open(src.doc.doc.name))
    mi = mdsource.read("magic-items")
    kinds += [
        ("Rules glossary and conditions", lambda e: glossary_entries(glossary.glossary(mdsource.read("rules-glossary"), e)),
         lambda e: []),
        ("Magic items", lambda e: magic_items.parse(mi, e), lambda e: []),
        ("Monsters", lambda e: monster_entries(monsters.parse([(c, mdsource.read(c)) for c in ("monsters-A-Z", "animals")], e, raw)),
         lambda e: []),
        ("Rules reference", lambda e: reference_entries(glossary.reference(mdsource.read, magic_items.rules_sections(mi))),
         lambda e: []),
    ]  # fmt: skip
    for kind, parse_md, parse_pdf in kinds:
        md, pdf = parse_md(errors), parse_pdf(ignored)
        lines, differing, seen = compare(kind, pdf, md, reviewed, pdf_text)
        all_seen |= seen
        report.append(f"## {kind}: {len(md)} entries, {len(seen)} differ, {differing} not reviewed")
        report.append("")
        report.extend(lines or ["No differences."])
        report.append("")
        total += differing
    missing_rows = table_rows_in_pdf(src)
    unreviewed_rows = [r for r in missing_rows if r not in reviewed.get("_table_rows", {})]
    report.append(f"## Table rows not found in the PDF text: {len(missing_rows)}, {len(unreviewed_rows)} not reviewed")
    report.append("")
    report.extend([f"- {r}" for r in unreviewed_rows] or ["None unreviewed."])
    report.extend(f"- reviewed: {r}: {reviewed['_table_rows'][r]}" for r in missing_rows if r not in unreviewed_rows)
    report.append("")
    total += len(unreviewed_rows)
    if errors:
        report += ["## Parse errors", ""] + [f"- {e}" for e in errors]
    stale = sorted(set(reviewed) - all_seen - {"_table_rows"})
    if stale:
        report += ["## Reviewed notes that no longer apply", ""] + [f"- `{k}`" for k in stale]
    REPORT.write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"{total} unreviewed differences; report: {REPORT}", file=sys.stderr)
    return 1 if total or errors else 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(run())

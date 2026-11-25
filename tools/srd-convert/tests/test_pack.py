"""The committed pack is current, cross-checked, and right on values read off the SRD.

    uv run pytest
"""

from __future__ import annotations

import json

import pytest

from srd import build, crosscheck

PACK = build.OUT


def load(name: str):
    return json.loads((PACK / f"{name}.json").read_text())


def by_id(name: str) -> dict[str, dict]:
    return {e["id"]: e for e in load(name)}


def test_cross_check_has_no_unreviewed_differences():
    assert crosscheck.run() == 0, "see tools/srd-convert/crosscheck-report.md"


def test_committed_pack_matches_a_fresh_build():
    assert build.main(["--check"]) == 0, "run `uv run python -m srd.build`"


def test_counts():
    assert len(load("spells")) == 339
    assert len(load("classes")) == 12
    assert len(load("subclasses")) == 12
    assert len(load("species")) == 9
    assert len(load("backgrounds")) == 4
    assert len(load("feats")) == 17


def test_fireball():
    s = by_id("spells")["srd:spell/fireball"]
    assert (s["level"], s["school"]) == (3, "evocation")
    assert s["range"] == {"kind": "distance", "feet": 150}
    assert s["components"]["m"]["text"] == "a ball of bat guano and sulfur"
    assert s["saves"] == ["dex"] and s["damage"] == [{"dice": "8d6", "type": "fire"}]
    assert s["area"] == {"shape": "sphere", "size": 20}
    assert "1d6 for each spell slot level above 3" in s["higherLevels"]
    assert set(s["classes"]) == {"srd:class/sorcerer", "srd:class/wizard"}


def test_reaction_and_ritual_casting_times():
    spells = by_id("spells")
    assert spells["srd:spell/shield"]["castingTime"]["unit"] == "reaction"
    assert "Magic Missile" in spells["srd:spell/shield"]["castingTime"]["trigger"]
    assert spells["srd:spell/alarm"]["castingTime"] == {"ritual": True, "unit": "minute", "amount": 1}


def test_barbarian_table_and_features():
    c = by_id("classes")["srd:class/barbarian"]
    assert c["hitDie"] == 12 and c["savingThrows"] == ["str", "con"]
    assert c["table"]["rages"] == [2, 2, 3, 3, 3, 4, 4, 4, 4, 4, 4, 5, 5, 5, 5, 5, 6, 6, 6, 6]
    assert c["table"]["rageDamage"] == [2] * 8 + [3] * 7 + [4] * 5
    asi = next(f for f in c["features"] if f["name"] == "Ability Score Improvement")
    assert asi["levels"] == [4, 8, 12, 16]
    assert c["subclassLevels"] == [3, 6, 10, 14]


def test_spell_slots():
    wizard = by_id("classes")["srd:class/wizard"]
    assert wizard["table"]["spellSlots"][0] == [2, 0, 0, 0, 0, 0, 0, 0, 0]
    assert wizard["table"]["spellSlots"][19] == [4, 3, 3, 3, 3, 2, 2, 1, 1]
    warlock = by_id("classes")["srd:class/warlock"]
    assert warlock["table"]["pactSlots"][10] == 3 and warlock["table"]["pactSlotLevel"][10] == 5
    rules = load("rules")
    assert rules["multiclassSpellSlots"][4] == [4, 3, 2, 0, 0, 0, 0, 0, 0]


def test_srd_spell_list_gaps_are_filled_from_spell_headers():
    bard = {e["spell"] for e in by_id("classes")["srd:class/bard"]["spellList"]}
    assert "srd:spell/phantasmal-force" in bard


@pytest.mark.parametrize(
    "item, expected",
    [
        ("srd:item/longbow", {"damage": {"dice": "1d8", "type": "piercing"}, "mastery": "srd:mastery/slow"}),
        ("srd:item/half-plate-armor", {"ac": {"base": 15, "dex": True, "maxDex": 2}, "stealthDisadvantage": True}),
        ("srd:item/plate-armor", {"ac": {"base": 18, "dex": False}, "strength": 15}),
        ("srd:item/shield", {"ac": {"bonus": 2}}),
    ],
)
def test_items(item, expected):
    entry = by_id("items")[item]
    for k, v in expected.items():
        assert entry[k] == v


def test_longbow_ammunition():
    longbow = by_id("items")["srd:item/longbow"]
    ammo = next(p for p in longbow["properties"] if p["property"] == "srd:weaponProperty/ammunition")
    assert ammo == {"property": "srd:weaponProperty/ammunition", "range": [150, 600], "ammunition": "srd:item/arrows"}


def test_origins():
    human = by_id("species")["srd:species/human"]
    assert human["sizes"] == ["medium", "small"]
    goliath = by_id("species")["srd:species/goliath"]
    assert goliath["speed"] == 35
    giant = next(t for t in goliath["traits"] if t["name"] == "Giant Ancestry")
    assert len(giant["options"]) == 6
    acolyte = by_id("backgrounds")["srd:background/acolyte"]
    assert acolyte["feat"] == {"feat": "srd:feat/magic-initiate", "option": "srd:class/cleric"}
    grappler = by_id("feats")["srd:feat/grappler"]
    assert grappler["prerequisite"]["ability"] == {"anyOf": ["str", "dex"], "minimum": 13}


def test_no_text_beyond_the_srd():
    """The Markdown carries PHB wording for Telekinesis; it must not ship until cleared."""
    t = by_id("spells")["srd:spell/telekinesis"]
    assert "stowing or retrieving" not in t["text"]
    assert t["text"].rstrip().endswith("such as manipulating a simple tool.")
    assert t["clarification"]["status"] == "awaiting"


def test_changes_are_listed_in_the_manifest():
    pack = load("pack")
    assert pack["license"] == "CC-BY-4.0" and "SRD 5.2.1" in pack["attribution"]
    assert {c["entry"] for c in pack["changes"]} >= {"srd:spell/telekinesis"}


def test_rules_text_sections():
    conditions = by_id("conditions")
    assert len(conditions) == 15
    assert conditions["srd:condition/exhaustion"]["levels"]["d20PenaltyPerLevel"] == 2
    assert [e["name"] for e in conditions["srd:condition/grappled"]["effects"]] == ["Speed 0", "Attacks Affected", "Movable"]
    glossary = load("glossary")
    assert len(glossary["entries"]) == 155
    reference = load("reference")
    assert [c["title"] for c in reference][:2] == ["Playing the Game", "Character Creation"]


def test_magic_items():
    items = by_id("magicItems")
    assert len(items) == 258
    staff = items["srd:magicItem/staff-of-fire"]
    assert staff["rarity"] == "very-rare" and staff["attunement"]["by"] == "a Druid, Sorcerer, Warlock, or Wizard"
    assert staff["charges"] == {"max": 10, "recharge": {"amount": "1d6+4", "when": "dawn"}}
    weapon = items["srd:magicItem/weapon-1-2-or-3"]
    assert [v["variant"] for v in weapon["rarity"]] == ["+1", "+2", "+3"]


def test_monsters():
    monsters = by_id("monsters")
    assert len(monsters) == 330
    aboleth = monsters["srd:monster/aboleth"]
    assert aboleth["ac"] == {"value": 17} and aboleth["hp"] == {"average": 150, "formula": "20d10+40"}
    assert aboleth["challenge"]["xpInLair"] == 7200 and aboleth["legendaryUses"] == {"count": 3, "inLair": 4}
    tentacle = next(a for a in aboleth["actions"] if a["name"] == "Tentacle")
    assert tentacle["attack"] == {"kind": "melee", "bonus": 9, "reach": 15, "hit": {"average": 12, "dice": "2d6+5", "type": "bludgeoning"}}
    # The Markdown's table for this one is garbled; abilities come from the PDF.
    red = monsters["srd:monster/ancient-red-dragon"]
    assert red["abilitiesFrom"] == "pdf" and red["abilities"]["cha"] == {"score": 27, "mod": 8, "save": 8}

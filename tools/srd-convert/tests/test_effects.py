"""The annotation checks catch the mistakes they're meant to."""

from __future__ import annotations

import json

from jsonschema import Draft202012Validator

from srd import effects

VALIDATOR = Draft202012Validator(json.loads(effects.SCHEMA.read_text()))
BARBARIAN = {"kind": "class feature", "class": "barbarian", "columns": {"rages", "rageDamage"}}
SPECIES = {"kind": "species trait", "class": None, "columns": set()}


def errors(e):
    return list(VALIDATOR.iter_errors(e))


def test_valid_effects_pass():
    assert not errors([
        {"type": "resource", "id": "rage", "name": "Rage", "max": "col.rages",
         "recharge": [{"on": "short", "amount": 1}, {"on": "long", "amount": "all"}]},
        {"type": "acFormula", "formula": "10 + dex + con", "shield": True, "when": {"armor": "none"}},
        {"type": "advantage", "on": ["save:dex", "initiative"]},
    ])  # fmt: skip


def test_schema_rejects_unknown_types_fields_and_values():
    assert errors([{"type": "resistence", "damage": ["fire"]}])  # misspelt type
    assert errors([{"type": "resistance", "damage": ["fyre"]}])  # unknown damage type
    assert errors([{"type": "advantage", "on": ["save:luck"]}])  # unknown roll
    assert errors([{"type": "acFormula", "formula": "10 + dex", "shields": True}])  # unknown field
    assert errors([{"type": "toggle", "id": "Raging", "name": "Raging", "effects": []}])  # bad local id


def test_formula_variables():
    assert effects.check_formula("10 + dex + con", BARBARIAN, {"barbarian"}) == []
    assert effects.check_formula("col.rageDamage + 1d6", BARBARIAN, {"barbarian"}) == []
    assert effects.check_formula("level.barbarian * 2", BARBARIAN, {"barbarian"}) == []
    assert effects.check_formula("col.sneakAttack", BARBARIAN, {"barbarian"})  # not this class's column
    assert effects.check_formula("col.rages", SPECIES, {"barbarian"})  # col.* outside a class
    assert effects.check_formula("dexterity + 1", BARBARIAN, {"barbarian"})  # unknown variable
    assert effects.check_formula("max(1, wis", BARBARIAN, {"barbarian"})  # unbalanced


def test_resource_references_are_ids_not_formulas():
    toggle = {"type": "toggle", "id": "raging", "name": "Raging", "spend": "rage", "effects": []}
    assert list(effects.formulas([toggle])) == []
    assert effects.referenced_locals([toggle]) == {"rage"}

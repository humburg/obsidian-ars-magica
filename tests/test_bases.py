# SPDX-License-Identifier: MIT
"""Unit tests for Obsidian Bases configuration generators."""

from obsidian_ars_magica.bases import (
    format_guideline_bases_block,
    generate_abilities_base,
    generate_alchemy_medicine_base,
    generate_armor_base,
    generate_bestiary_base,
    generate_flaws_base,
    generate_melee_weapons_base,
    generate_missile_weapons_base,
    generate_natural_weapons_base,
    generate_spells_base,
    generate_things_of_virtue_base,
    generate_tools_gear_base,
    generate_vehicles_base,
    generate_virtues_base,
)


def test_format_guideline_bases_block():
    block = format_guideline_bases_block("Creo", "Ignem")
    assert block.startswith("```base\n")
    assert block.endswith("```")

    # Filters
    assert 'file.inFolder("spells")' in block
    assert "'technique == \"Creo\"'" in block
    assert "'form == \"Ignem\"'" in block

    # Formulas & Properties with clickable note link
    assert "formulas:\n  name: 'file.asLink(note.name)'" in block
    assert "formula.name:\n    displayName: Spell" in block
    assert "file.name" not in block
    assert "level:\n    displayName: Level" in block
    assert "range:\n    displayName: R" in block
    assert "duration:\n    displayName: D" in block
    assert "target:\n    displayName: T" in block
    assert "ritual:\n    displayName: Ritual" in block

    # Views
    assert 'name: "Known Spells"' in block
    assert "type: table" in block
    assert "- formula.name" in block
    assert "property: level" in block
    assert "column:" not in block
    assert "direction: ASC" in block


def test_generate_spells_base():
    content = generate_spells_base()
    assert 'file.inFolder("spells")' in content

    # Formulas & Properties with clickable note link
    assert "formulas:\n  name: 'file.asLink(note.name)'" in content
    assert "formula.name:\n    displayName: Spell" in content
    assert "file.name" not in content
    assert "technique:\n    displayName: Technique" in content
    assert "form:\n    displayName: Form" in content
    assert "level:\n    displayName: Level" in content

    # Views
    assert 'name: "All Spells"' in content
    assert 'name: "By Arts"' in content
    assert 'name: "Ritual Spells"' in content
    assert "groupBy:\n      property: arts" in content
    assert "'ritual == true'" in content
    assert "- formula.name" in content
    assert "property: formula.name" in content
    assert "property: level" in content
    assert "column:" not in content


def test_generate_virtues_base():
    content = generate_virtues_base()
    assert 'file.inFolder("virtues")' in content
    assert "formulas:\n  name: 'file.asLink(note.name)'" in content
    assert "formula.name:\n    displayName: Virtue" in content
    assert "file.name" not in content
    assert "cost:\n    displayName: Cost" in content
    assert "type:\n    displayName: Type" in content
    assert "selection:\n    displayName: Selection" in content
    assert "selection_note:\n    displayName: Selection Note" in content
    assert "exclusivity_group:\n    displayName: Exclusivity Group" in content
    assert "incompatible_with:\n    displayName: Incompatible With" in content
    assert "incompatibility_note:\n    displayName: Incompatibility Note" in content
    assert "unlocks_ability_types:\n    displayName: Unlocks Ability Types" in content
    assert "unlocks_abilities:\n    displayName: Unlocks Abilities" in content
    assert "unlocks_ability_types_note:\n    displayName: Ability Access Note" in content
    assert "- type" in content
    assert "- selection" in content
    assert "- exclusivity_group" in content
    assert "- incompatible_with" in content
    assert "- unlocks_ability_types" in content
    assert "- unlocks_abilities" in content
    assert "- unlocks_ability_types_note" in content
    assert "\n  types:" not in content
    assert "- types" not in content
    assert 'name: "All Virtues"' in content
    assert 'name: "By Cost"' in content
    assert 'name: "Repeatable"' in content
    assert 'name: "Ability Access"' in content
    assert "'selection != \"Once\"'" in content
    assert "'!unlocks_ability_types.isEmpty()'" in content
    assert "groupBy:\n      property: cost" in content
    assert "- formula.name" in content
    assert "property: formula.name" in content
    assert "column:" not in content


def test_generate_flaws_base():
    content = generate_flaws_base()
    assert 'file.inFolder("flaws")' in content
    assert "formulas:\n  name: 'file.asLink(note.name)'" in content
    assert "formula.name:\n    displayName: Flaw" in content
    assert "file.name" not in content
    assert "cost:\n    displayName: Cost" in content
    assert "type:\n    displayName: Type" in content
    assert "selection:\n    displayName: Selection" in content
    assert "selection_note:\n    displayName: Selection Note" in content
    assert "exclusivity_group:\n    displayName: Exclusivity Group" in content
    assert "incompatible_with:\n    displayName: Incompatible With" in content
    assert "incompatibility_note:\n    displayName: Incompatibility Note" in content
    assert "unlocks_ability_types:\n    displayName: Unlocks Ability Types" in content
    assert "unlocks_abilities:\n    displayName: Unlocks Abilities" in content
    assert "unlocks_ability_types_note:\n    displayName: Ability Access Note" in content
    assert "- type" in content
    assert "- selection" in content
    assert "- exclusivity_group" in content
    assert "- incompatible_with" in content
    assert "- unlocks_ability_types" in content
    assert "- unlocks_abilities" in content
    assert "- unlocks_ability_types_note" in content
    assert "\n  types:" not in content
    assert "- types" not in content
    assert 'name: "All Flaws"' in content
    assert 'name: "By Cost"' in content
    assert 'name: "Repeatable"' in content
    assert 'name: "Ability Access"' in content
    assert "'selection != \"Once\"'" in content
    assert "'!unlocks_ability_types.isEmpty()'" in content
    assert "groupBy:\n      property: cost" in content
    assert "- formula.name" in content
    assert "property: formula.name" in content
    assert "column:" not in content


def test_generate_abilities_base():
    content = generate_abilities_base()
    assert 'file.inFolder("abilities")' in content
    assert "formulas:\n  name: 'file.asLink(note.name)'" in content
    assert "formula.name:\n    displayName: Ability" in content
    assert "file.name" not in content
    assert "type:\n    displayName: Type" in content
    assert "untrained:\n    displayName: Untrained" in content
    assert "specialties:\n    displayName: Specialties" in content
    assert "source:\n    displayName: Source" in content
    assert 'name: "All Abilities"' in content
    assert 'name: "By Type"' in content
    assert 'name: "By Source"' in content
    assert "groupBy:\n      property: type" in content
    assert "groupBy:\n      property: source" in content
    assert "- formula.name" in content
    assert "property: formula.name" in content
    assert "column:" not in content


def test_generate_armor_base():
    content = generate_armor_base()
    assert 'file.inFolder("equipment/armor")' in content
    assert "formulas:\n  name: 'file.asLink(note.name)'" in content
    assert "formula.name:\n    displayName: Armor" in content
    assert "file.name" not in content
    assert "partial_prot:\n    displayName: Partial Prot" in content
    assert "partial_load:\n    displayName: Partial Load" in content
    assert "full_prot:\n    displayName: Full Prot" in content
    assert "full_load:\n    displayName: Full Load" in content
    assert "cost:\n    displayName: Cost" in content
    assert "armor_type:\n    displayName: Type" in content
    assert "perception_penalty:\n    displayName: Per Penalty" in content
    assert "animal_only:\n    displayName: Animal Only" in content
    assert "source:\n    displayName: Source" in content
    assert 'name: "All Armor"' in content
    assert 'name: "Human Armor"' in content
    assert 'name: "Animal Equipment"' in content
    assert 'name: "By Type"' in content
    assert 'name: "By Cost"' in content
    assert 'name: "By Source"' in content
    assert "'animal_only != true'" in content
    assert "'animal_only == true'" in content
    assert "groupBy:\n      property: cost" in content
    assert "property: partial_prot" in content
    assert "column:" not in content


def test_generate_melee_weapons_base():
    content = generate_melee_weapons_base()
    assert 'file.inFolder("equipment/melee-weapons")' in content
    assert "formulas:\n  name: 'file.asLink(note.name)'" in content
    assert "formula.name:\n    displayName: Weapon" in content
    assert "file.name" not in content
    assert "ability:\n    displayName: Ability" in content
    assert "init:\n    displayName: Init" in content
    assert "atk:\n    displayName: Atk" in content
    assert "dfn:\n    displayName: Dfn" in content
    assert "dam:\n    displayName: Dam" in content
    assert "strength:\n    displayName: Str" in content
    assert "load:\n    displayName: Load" in content
    assert "cost:\n    displayName: Cost" in content
    assert "source:\n    displayName: Source" in content
    assert 'name: "All Melee Weapons"' in content
    assert 'name: "By Ability"' in content
    assert 'name: "By Cost"' in content
    assert 'name: "By Source"' in content
    assert "groupBy:\n      property: ability" in content
    assert "property: formula.name" in content
    assert "column:" not in content


def test_generate_missile_weapons_base():
    content = generate_missile_weapons_base()
    assert 'file.inFolder("equipment/missile-weapons")' in content
    assert "formulas:\n  name: 'file.asLink(note.name)'" in content
    assert "formula.name:\n    displayName: Weapon" in content
    assert "file.name" not in content
    assert "ability:\n    displayName: Ability" in content
    assert "range:\n    displayName: Range" in content
    assert "strength:\n    displayName: Str" in content
    assert "two_handed:\n    displayName: Two-Handed" in content
    assert "is_ammunition:\n    displayName: Ammunition" in content
    assert "source:\n    displayName: Source" in content
    assert 'name: "All Missile Weapons"' in content
    assert 'name: "By Ability"' in content
    assert 'name: "Ammunition"' in content
    assert 'name: "By Source"' in content
    assert "'is_ammunition == true'" in content
    assert "groupBy:\n      property: ability" in content
    assert "property: formula.name" in content
    assert "column:" not in content


def test_generate_natural_weapons_base():
    content = generate_natural_weapons_base()
    assert 'file.inFolder("equipment/natural-weapons")' in content
    assert "formulas:\n  name: 'file.asLink(note.name)'" in content
    assert "formula.name:\n    displayName: Weapon" in content
    assert "file.name" not in content
    assert "ability:\n    displayName: Ability" in content
    assert "init:\n    displayName: Init" in content
    assert "atk:\n    displayName: Atk" in content
    assert "dfn:\n    displayName: Dfn" in content
    assert "dam:\n    displayName: Dam" in content
    assert "source:\n    displayName: Source" in content
    assert 'name: "All Natural Weapons"' in content
    assert 'name: "By Source"' in content
    assert "property: formula.name" in content
    assert "column:" not in content


def test_generate_bestiary_base():
    content = generate_bestiary_base()
    assert 'file.inFolder("bestiary")' in content
    assert "formulas:\n  name: 'file.asLink(note.name)'" in content
    assert "formula.name:\n    displayName: Creature" in content
    assert "file.name" not in content
    assert "realm:\n    displayName: Realm" in content
    assert "might:\n    displayName: Might" in content
    assert "might_form:\n    displayName: Form" in content
    assert "size:\n    displayName: Size" in content
    assert "soak:\n    displayName: Soak" in content
    assert "creature_group:\n    displayName: Group" in content
    assert "equipment:\n    displayName: Equipment" in content
    assert 'name: "All Creatures"' in content
    assert 'name: "By Realm"' in content
    assert 'name: "By Might"' in content
    assert 'name: "By Form"' in content
    assert "groupBy:\n      property: realm" in content
    assert "groupBy:\n      property: might_form" in content
    assert "'might != null'" in content
    assert "property: formula.name" in content
    assert "property: might" in content
    assert "column:" not in content


def test_generate_tools_gear_base():
    content = generate_tools_gear_base()
    assert 'file.inFolder("equipment/tools-and-gear")' in content
    assert 'name: "All Tools & Gear"' in content
    assert 'name: "By Ability Bonus"' in content
    assert 'name: "By Type"' in content
    assert 'name: "By Source"' in content
    assert "column:" not in content


def test_generate_vehicles_base():
    content = generate_vehicles_base()
    assert 'file.inFolder("equipment/ships-and-vehicles")' in content
    assert 'name: "All Ships & Vehicles"' in content
    assert 'name: "Ships by Size"' in content
    assert "'vehicle_type == \"Ship\"'" in content
    assert "column:" not in content


def test_generate_alchemy_medicine_base():
    content = generate_alchemy_medicine_base()
    assert 'file.inFolder("equipment/alchemy-and-medicine")' in content
    assert 'name: "All Formulae"' in content
    assert 'name: "Alchemical Reagents"' in content
    assert 'name: "Pharmaceutical Theriacs"' in content
    assert 'name: "Poisons"' in content
    assert 'name: "By Level"' in content
    assert "column:" not in content


def test_generate_things_of_virtue_base():
    content = generate_things_of_virtue_base()
    assert 'file.inFolder("equipment/things-of-virtue")' in content
    assert 'name: "All Things of Virtue"' in content
    assert 'name: "By Type"' in content
    assert 'name: "By Vis Art"' in content
    assert 'name: "By Source"' in content
    assert "column:" not in content


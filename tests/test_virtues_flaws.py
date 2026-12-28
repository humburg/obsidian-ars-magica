# SPDX-License-Identifier: MIT
"""Unit and integration tests for Virtues and Flaws extraction."""

from pathlib import Path

import pytest

from obsidian_ars_magica.models import VirtueFlawEntry
from obsidian_ars_magica.virtues_flaws import (
    export_virtues_and_flaws,
    extract_virtues_and_flaws,
    format_entry_markdown,
    parse_qualifiers,
    parse_selection_rules,
    parse_virtues_and_flaws,
)

CORE_RULES_PATH = Path(
    "Ars-Magica-Open-License/reviewed/Ars Magica - Definitive Edition (Core Rules).md"
)


def test_parse_qualifiers_standard():
    res1 = parse_qualifiers("*Minor, General*<br>")
    assert res1["cost"] == "Minor"
    assert res1["types"] == ["General"]
    assert res1["properties"] == []

    res2 = parse_qualifiers("*Major, Hermetic*<br>")
    assert res2["cost"] == "Major"
    assert res2["types"] == ["Hermetic"]
    assert res2["properties"] == []

    res3 = parse_qualifiers("*Free, Social Status*<br>")
    assert res3["cost"] == "Free"
    assert res3["types"] == ["Social Status"]
    assert res3["properties"] == []


def test_parse_qualifiers_inverted_order():
    # In 'Prestigious Student', the text is '*General, Minor*<br>'
    res = parse_qualifiers("*General, Minor*<br>")
    assert res["cost"] == "Minor"
    assert res["types"] == ["General"]
    assert res["properties"] == []


def test_parse_qualifiers_dual_cost():
    res1 = parse_qualifiers("*Major or Minor, Personality*<br>")
    assert res1["cost"] == "Minor or Major"
    assert res1["types"] == ["Personality"]
    assert res1["properties"] == []

    res2 = parse_qualifiers("*Minor or Major, Hermetic*<br>")
    assert res2["cost"] == "Minor or Major"
    assert res2["types"] == ["Hermetic"]
    assert res2["properties"] == []


def test_parse_qualifiers_compound_and_multiple_types():
    res1 = parse_qualifiers("*Minor, General and Hermetic*<br>")
    assert res1["cost"] == "Minor"
    assert res1["types"] == ["General and Hermetic"]
    assert res1["properties"] == []

    # 'Sufi' has multiple types separated by comma
    res2 = parse_qualifiers("*Minor, Social Status, Supernatural*<br>")
    assert res2["cost"] == "Minor"
    assert res2["types"] == ["Social Status", "Supernatural"]
    assert res2["properties"] == []


def test_parse_qualifiers_with_properties():
    res1 = parse_qualifiers("*Minor, General, Tainted*<br>")
    assert res1["cost"] == "Minor"
    assert res1["types"] == ["General"]
    assert res1["properties"] == ["Tainted"]

    res2 = parse_qualifiers("*Free, Social Status, animals only*<br>")
    assert res2["cost"] == "Free"
    assert res2["types"] == ["Social Status"]
    assert res2["properties"] == ["animals only"]


def test_model_filename_sanitization():
    e1 = VirtueFlawEntry(
        name="Major Magical Focus",
        category="Virtue",
        cost="Major",
    )
    assert e1.filename == "Major-Magical-Focus.md"

    e2 = VirtueFlawEntry(
        name="Gentleman/woman",
        category="Virtue",
        cost="Minor",
    )
    assert e2.filename == "Gentleman-woman.md"

    e3 = VirtueFlawEntry(
        name="(Land) Regio Network",
        category="Virtue",
        cost="Minor",
    )
    assert e3.filename == "Land-Regio-Network.md"

    e4 = VirtueFlawEntry(
        name="'Alim",
        category="Virtue",
        cost="Minor",
    )
    assert e4.filename == "Alim.md"

    e5 = VirtueFlawEntry(
        name="Horrifying Appearance – Snake Legs",
        category="Flaw",
        cost="Major",
    )
    assert e5.filename == "Horrifying-Appearance-Snake-Legs.md"


def test_model_tags():
    e = VirtueFlawEntry(
        name="Mentored by Demons",
        category="Virtue",
        cost="Minor",
        types=["General"],
        properties=["Tainted"],
    )
    assert e.tags == ["virtue", "general", "minor", "tainted"]

    e_compound = VirtueFlawEntry(
        name="Sufi",
        category="Virtue",
        cost="Minor",
        types=["Social Status", "Supernatural"],
        properties=[],
    )
    assert e_compound.tags == ["virtue", "social-status", "supernatural", "minor"]


def test_format_entry_markdown():
    entry = VirtueFlawEntry(
        name="Mentored by Demons",
        category="Virtue",
        cost="Minor",
        types=["General"],
        properties=["Tainted"],
        selection="Multiple",
        selection_note="different mentors",
        exclusivity_group="Magical Focus",
        incompatible_with=["Large", "Minor Magical Focus"],
        incompatibility_note="Example caveat",
        body="You were taught by demons.\n\nBe careful.",
    )
    md = format_entry_markdown(entry)

    assert md.startswith("---\n")
    assert 'name: "Mentored by Demons"' in md
    assert 'category: "Virtue"' in md
    assert 'cost: "Minor"' in md
    assert 'type:\n  - "General"' in md
    assert 'properties:\n  - "Tainted"' in md
    assert 'selection: "Multiple"' in md
    assert 'selection_note: "different mentors"' in md
    assert 'exclusivity_group: "Magical Focus"' in md
    assert 'incompatible_with:\n  - "[[Large]]"\n  - "[[Minor-Magical-Focus|Minor Magical Focus]]"' in md
    assert 'incompatibility_note: "Example caveat"' in md
    assert 'aliases:\n  - "Mentored by Demons"' in md
    assert 'tags:\n  - "virtue"\n  - "general"\n  - "minor"\n  - "tainted"' in md
    assert "\n# Mentored by Demons\n\n" in md
    assert md.endswith("You were taught by demons.\n\nBe careful.\n")


def test_parse_selection_rules_once_and_false_positive_guards():
    assert parse_selection_rules("You gain a +3 bonus to rolls.") == ("Once", None)
    assert parse_selection_rules(
        "You may not take this Virtue more than once; take Gentle Gift instead."
    ) == ("Once", None)
    assert parse_selection_rules(
        "This Flaw may only be taken once, because taking it more than once makes it less serious."
    ) == ("Once", None)
    assert parse_selection_rules(
        "You may only take this Flaw once, though it can affect multiple Arts."
    ) == ("Once", None)
    # Using a spell/power multiple times is not taking the Virtue multiple times
    assert parse_selection_rules(
        "You can spend Fatigue to boost a spell. You can do this multiple times for the same spell."
    ) == ("Once", None)


def test_parse_selection_rules_twice():
    assert parse_selection_rules(
        "You may take this Virtue twice, and eliminate the penalty altogether."
    ) == ("Twice", None)
    assert parse_selection_rules(
        "You may take this Flaw twice, leaving you with only one point to spend."
    ) == ("Twice", None)
    assert parse_selection_rules(
        "You may take this Virtue twice, for two different Arts."
    ) == ("Twice", "different Arts")


def test_parse_selection_rules_multiple():
    assert parse_selection_rules("You may take this Virtue multiple times.") == ("Multiple", None)
    assert parse_selection_rules(
        "A magus may take the Virtue more than once, and withstand 1 Fatigue level each time."
    ) == ("Multiple", None)
    assert parse_selection_rules(
        "A maga may have, or acquire, this Flaw more than once, losing 1 extra Fatigue level."
    ) == ("Multiple", None)
    assert parse_selection_rules(
        "You may only take this Virtue once for a given Ability, "
        "but may take it again for different Abilities."
    ) == ("Multiple", "once per Ability")
    assert parse_selection_rules(
        "You may only take this Virtue once for a given Ability, "
        "but may take it more than once for different Abilities."
    ) == ("Multiple", "once per Ability")
    assert parse_selection_rules(
        "A character may take this Flaw once for any particular Ability."
    ) == ("Multiple", "once per Ability")
    assert parse_selection_rules(
        "This Virtue may be taken multiple times (once for each Form)."
    ) == ("Multiple", "once per Form")
    assert parse_selection_rules(
        "You may purchase this Flaw more than once for different Forms."
    ) == ("Multiple", "different Forms")
    assert parse_selection_rules(
        "You may take this Virtue twice for the same Characteristic, "
        "and for more than one Characteristic."
    ) == ("Multiple", "up to twice per Characteristic, multiple Characteristics")
    assert parse_selection_rules(
        "You may take this Flaw twice for a single Characteristic, lowering it to –5, "
        "and multiple times for different Characteristics."
    ) == ("Multiple", "up to twice per Characteristic, multiple Characteristics")
    assert parse_selection_rules(
        "Unlike a Magical Focus, a maga may have more than one area of Potent Magic."
    ) == ("Multiple", "different areas")
    assert parse_selection_rules(
        "This Flaw may be taken multiple times, once for each appropriate Supernatural Virtue "
        "that the character possesses, but in each subsequent instance as a Minor Flaw "
        "rather than a Major one."
    ) == ("Multiple", "once per Supernatural Virtue; Minor after first")
    assert parse_selection_rules(
        "You may take this Virtue more than once, though it can account for no more than "
        "half of the character\u2019s total Virtues."
    ) == ("Multiple", "at most half of total Virtues")
    assert parse_selection_rules(
        "You may take this Virtue more than once, but you only gain a +3 bonus even if "
        "more than one set of circumstances applies."
    ) == ("Multiple", "bonuses do not stack")
    assert parse_selection_rules(
        "This Flaw may be taken once for each power the character possesses."
    ) == ("Multiple", "once per Power")


def test_parse_virtues_and_flaws_selection_delegation_and_exclusivities():
    sample = """# Chapter 4: Virtues and Flaws

## List of Virtues
[Major Magical Focus](#major-magical-focus)

## Virtues

#### Major Magical Focus
*Major, Hermetic*<br>
A character can have only one Magical Focus, either major or minor, regardless of the source of the focus.

#### Minor Magical Focus
*Minor, Hermetic*<br>
A magus may only have one Magical Focus, whether major or minor, regardless of the source of the focus.

#### Mythic Blood
*Major, Hermetic*<br>
This Virtue includes a Minor Magical Focus in an area related to your legendary ancestor.

#### Greater Immunity
*Major, Supernatural*<br>
You may take this Virtue more than once, with a different immunity each time.

#### Lesser Immunity
*Minor, Supernatural*<br>
You are immune to a rare hazard. See Greater Immunity, [page 83](#greater-immunity).

#### Faerie Blood
*Minor, Supernatural*<br>
Somewhere in your ancestry there is a faerie.

#### Strong Faerie Blood
*Major, Supernatural*<br>
You may not have both Faerie Blood and Strong Faerie Blood.

#### Gentle Gift
*Major, Hermetic*<br>
Your Gift is subtle and quiet.

#### Wealthy
*Major, General*<br>
As all Hermetic magi are supported by their covenant, no magi may take this Virtue.

#### Hermetic Magus
*Free, Social Status*<br>
All magi must take this as their Social Status.

#### Puissant Ability
*Minor, General*<br>
You may only take this Virtue once for a given Ability, but may take it more than once for different Abilities.

#### Student of (Realm)
*Minor, General*<br>
You may take this Virtue multiple times, for a different realm each time. You may not take Student of (Realm) and Puissant Ability for the same Lore.

#### Demonic Blood
*Major, Supernatural, Tainted*<br>
You cannot take the Infernal Blessings Virtue; the Demonic Powers Virtue replaces that Virtue for the demon-blooded.

#### Demonic Powers
*Minor, Supernatural*<br>
You may also take this Virtue more than once, though it can account for no more than half of the character's total Virtues.

## List of Flaws
[Blatant Gift](#blatant-gift)

## Flaws

#### Blatant Gift
*Major, Hermetic*<br>
People immediately realize something is strange about you.

#### Unbearable to (Beings)
*Minor, Hermetic or General*<br>
Only characters with The Gift or Magical Air may take this Flaw, and it cannot be combined with the Blatant Gift.

#### Magical Air
*Major, General*<br>
You may not take this Flaw if you actually do have The Gift; see The Blatant Gift instead.

#### Poor
*Major, General*<br>
In particular, this Flaw is not available to magi.

# Chapter 5: Abilities
"""
    virtues, flaws = parse_virtues_and_flaws(sample)
    by_name = {e.name: e for e in virtues + flaws}

    # Delegation: Lesser Immunity inherits from Greater Immunity
    assert by_name["Greater Immunity"].selection == "Multiple"
    assert by_name["Greater Immunity"].selection_note == "different immunities"
    assert by_name["Lesser Immunity"].selection == "Multiple"
    assert by_name["Lesser Immunity"].selection_note == "different immunities"

    # Magical Focus group (including Mythic Blood)
    for focus_name in ("Major Magical Focus", "Minor Magical Focus", "Mythic Blood"):
        assert by_name[focus_name].exclusivity_group == "Magical Focus"
    assert by_name["Major Magical Focus"].incompatible_with == [
        "Minor Magical Focus",
        "Mythic Blood",
    ]
    assert by_name["Minor Magical Focus"].incompatible_with == [
        "Major Magical Focus",
        "Mythic Blood",
    ]
    assert by_name["Mythic Blood"].incompatible_with == [
        "Major Magical Focus",
        "Minor Magical Focus",
    ]

    # One-sided exclusion propagated symmetrically (Strong Faerie Blood -> Faerie Blood)
    assert by_name["Faerie Blood"].exclusivity_group == "Faerie Blood"
    assert by_name["Strong Faerie Blood"].exclusivity_group == "Faerie Blood"
    assert by_name["Faerie Blood"].incompatible_with == ["Strong Faerie Blood"]
    assert by_name["Strong Faerie Blood"].incompatible_with == ["Faerie Blood"]

    # Implicit thematic exclusivity groups
    assert by_name["Gentle Gift"].exclusivity_group == "Gift Nature"
    assert by_name["Blatant Gift"].exclusivity_group == "Gift Nature"
    assert "Blatant Gift" in by_name["Gentle Gift"].incompatible_with
    assert "Gentle Gift" in by_name["Blatant Gift"].incompatible_with

    assert by_name["Wealthy"].exclusivity_group == "Wealth"
    assert by_name["Poor"].exclusivity_group == "Wealth"
    assert by_name["Wealthy"].incompatible_with == ["Hermetic Magus", "Poor"]
    assert by_name["Poor"].incompatible_with == ["Hermetic Magus", "Wealthy"]
    assert by_name["Hermetic Magus"].incompatible_with == ["Poor", "Wealthy"]

    # Conditional caveat propagated to both sides
    assert by_name["Student of (Realm)"].incompatible_with == ["Puissant Ability"]
    assert by_name["Puissant Ability"].incompatible_with == ["Student of (Realm)"]
    assert "same Lore" in (by_name["Student of (Realm)"].incompatibility_note or "")
    assert "same Lore" in (by_name["Puissant Ability"].incompatibility_note or "")

    # False-positive guards: semicolon replacement & prerequisite clause
    assert "Demonic Powers" not in by_name["Demonic Blood"].incompatible_with
    assert by_name["Unbearable to (Beings)"].incompatible_with == ["Blatant Gift"]
    assert "Unbearable to (Beings)" not in by_name["Magical Air"].incompatible_with


def test_extract_virtues_and_flaws_synthetic(tmp_path: Path):
    sample_content = """# Chapter 4: Virtues and Flaws

## List of Virtues
[Sample Virtue](#sample-virtue)

## Virtues

#### Sample Virtue
*Minor, General*<br>
This is the description of sample virtue.

It spans two paragraphs.

#### Second Virtue
*Major, Hermetic, Tainted*<br>
Another virtue description.

## List of Flaws
[Sample Flaw](#sample-flaw)

## Flaws

#### Sample Flaw
*Major, Story*<br>
A terrible flaw.

# Chapter 5: Abilities
Abilities section begins.
"""
    doc_path = tmp_path / "sample.md"
    doc_path.write_text(sample_content, encoding="utf-8")

    virtues, flaws = extract_virtues_and_flaws(doc_path)

    assert len(virtues) == 2
    assert virtues[0].name == "Sample Virtue"
    assert virtues[0].cost == "Minor"
    assert virtues[0].types == ["General"]
    assert "This is the description of sample virtue." in virtues[0].body
    assert virtues[0].filename == "Sample-Virtue.md"

    assert virtues[1].name == "Second Virtue"
    assert virtues[1].cost == "Major"
    assert virtues[1].types == ["Hermetic"]
    assert virtues[1].properties == ["Tainted"]

    assert len(flaws) == 1
    assert flaws[0].name == "Sample Flaw"
    assert flaws[0].cost == "Major"
    assert flaws[0].types == ["Story"]


@pytest.mark.skipif(not CORE_RULES_PATH.exists(), reason="Core rules file not found")
def test_extract_virtues_and_flaws_core_rules():
    virtues, flaws = extract_virtues_and_flaws(CORE_RULES_PATH)

    assert len(virtues) == 318
    assert len(flaws) == 308

    # Verify no empty bodies
    for v in virtues:
        assert v.name
        assert v.cost
        assert v.types
        assert len(v.body) > 20, f"Virtue body too short: {v.name}"

    for f in flaws:
        assert f.name
        assert f.cost
        assert f.types
        assert len(f.body) > 20, f"Flaw body too short: {f.name}"

    # Verify cost normalization: no "Major or Minor", and "Minor or Major" is present
    all_costs = {v.cost for v in virtues} | {f.cost for f in flaws}
    assert "Major or Minor" not in all_costs
    assert "Minor or Major" in all_costs

    # Verify 0 filename collisions within each category
    v_filenames = [v.filename for v in virtues]
    assert len(v_filenames) == len(set(v_filenames))

    f_filenames = [f.filename for f in flaws]
    assert len(f_filenames) == len(set(f_filenames))

    # Verify selection values and strict symmetry of incompatible_with across all 626 entries
    all_entries = virtues + flaws
    by_name = {e.name: e for e in all_entries}
    for e in all_entries:
        assert e.selection in {"Once", "Twice", "Multiple"}
        for target in e.incompatible_with:
            assert target in by_name, f"Unknown incompatible target {target} on {e.name}"
            assert target != e.name, f"Self-incompatibility on {e.name}"
            assert e.name in by_name[target].incompatible_with, (
                f"Asymmetric incompatibility: {e.name} -> {target}"
            )

    # Spot-check selection multiplicity rules
    assert by_name["Affinity with Art"].selection == "Twice"
    assert by_name["Affinity with Art"].selection_note == "different Arts"
    assert by_name["Quiet Magic"].selection == "Twice"
    assert by_name["Weak Characteristics"].selection == "Twice"
    assert by_name["Puissant Ability"].selection == "Multiple"
    assert by_name["Puissant Ability"].selection_note == "once per Ability"
    assert by_name["Great (Characteristic)"].selection == "Multiple"
    assert by_name["Poor (Characteristic)"].selection == "Multiple"
    assert by_name["Lesser Immunity"].selection == "Multiple"
    assert by_name["Lesser Immunity"].selection_note == "different immunities"
    assert by_name["Necessary (Realm) Aura for (Ability)"].selection == "Multiple"
    assert by_name["Inoffensive to (Beings)"].selection == "Once"
    assert by_name["Boosted Magic"].selection == "Once"

    # Spot-check exclusivity groups and incompatibilities
    for focus_name in ("Major Magical Focus", "Minor Magical Focus", "Mythic Blood"):
        assert by_name[focus_name].exclusivity_group == "Magical Focus"
    assert by_name["Major Magical Focus"].incompatible_with == [
        "Minor Magical Focus",
        "Mythic Blood",
    ]

    for size_name in ("Blood Of The Nephilim", "Giant Blood", "Large", "Small Frame", "Dwarf"):
        assert by_name[size_name].exclusivity_group == "Size"
    assert set(by_name["Large"].incompatible_with) == {
        "Blood Of The Nephilim",
        "Dwarf",
        "Giant Blood",
        "Small Frame",
    }

    assert by_name["Faerie Blood"].exclusivity_group == "Faerie Blood"
    assert by_name["Strong Faerie Blood"].exclusivity_group == "Faerie Blood"
    assert "Strong Faerie Blood" in by_name["Faerie Blood"].incompatible_with

    assert by_name["Gentle Gift"].exclusivity_group == "Gift Nature"
    assert by_name["Blatant Gift"].exclusivity_group == "Gift Nature"
    assert by_name["Gentle Gift"].incompatible_with == ["Blatant Gift"]

    assert by_name["Wealthy"].exclusivity_group == "Wealth"
    assert by_name["Poor"].exclusivity_group == "Wealth"
    assert "Poor" in by_name["Wealthy"].incompatible_with
    assert "Covenfolk" in by_name["Wealthy"].incompatible_with
    assert "Hermetic Magus" in by_name["Wealthy"].incompatible_with

    assert by_name["Night Terrors"].exclusivity_group == "Sleep"
    assert by_name["Sleep Disorder"].incompatible_with == ["Night Terrors"]

    assert by_name["Withstand Casting"].exclusivity_group == "Casting Fatigue"
    assert by_name["Vulnerable Casting"].incompatible_with == ["Withstand Casting"]

    assert by_name["Unbearable to (Beings)"].incompatible_with == ["Blatant Gift"]
    assert "Demonic Powers" not in by_name["Demonic Blood"].incompatible_with


@pytest.mark.skipif(not CORE_RULES_PATH.exists(), reason="Core rules file not found")
def test_export_virtues_and_flaws(tmp_path: Path):
    counts = export_virtues_and_flaws(CORE_RULES_PATH, tmp_path)

    assert counts["virtues"] == 318
    assert counts["flaws"] == 308

    virtues_dir = tmp_path / "virtues"
    flaws_dir = tmp_path / "flaws"

    assert len(list(virtues_dir.glob("*.md"))) == 318
    assert len(list(flaws_dir.glob("*.md"))) == 308

    sample_virtue = virtues_dir / "Major-Magical-Focus.md"
    assert sample_virtue.exists()
    content = sample_virtue.read_text(encoding="utf-8")
    assert 'name: "Major Magical Focus"' in content
    assert 'selection: "Once"' in content
    assert 'exclusivity_group: "Magical Focus"' in content
    assert '  - "[[Minor-Magical-Focus|Minor Magical Focus]]"' in content
    assert '  - "[[Mythic-Blood|Mythic Blood]]"' in content
    assert "# Major Magical Focus" in content
    assert "> #### Sample Major Magical Foci" in content

    # Verify standalone base files
    assert (tmp_path / "virtues.base").exists()
    assert (tmp_path / "flaws.base").exists()


def test_parse_virtues_and_flaws_in_memory():
    sample = """# Chapter 4: Virtues and Flaws

## List of Virtues
[Pious](#pious)

## Virtues

#### Pious
*Minor, General*<br>
A holy disposition.

## List of Flaws
[Proud](#proud)

## Flaws

#### Proud
*Minor, Personality*<br>
Excessive pride.

# Chapter 5: Abilities
"""
    virtues, flaws = parse_virtues_and_flaws(sample)
    assert len(virtues) == 1
    assert virtues[0].name == "Pious"
    assert virtues[0].cost == "Minor"
    assert virtues[0].types == ["General"]
    assert len(flaws) == 1
    assert flaws[0].name == "Proud"
    assert flaws[0].cost == "Minor"
    assert flaws[0].types == ["Personality"]


def test_extract_virtues_and_flaws_rewrites_local_links(tmp_path: Path):
    sample = """# Chapter 4: Virtues and Flaws

## List of Virtues
[Aristotelian Training](#aristotelian-training)

## Virtues

#### Aristotelian Training
*Minor, General*<br>
See [page 48](#page-48) and [*Art and Academe*, page 103](<Ars Magica 5e - Art & Academe.md#grammar>).

## List of Flaws
[Bound Magic](#bound-magic)

## Flaws

#### Bound Magic
*Minor, Hermetic*<br>
Compare with [page 85](#harnessed-magic) and [*Covenants*, page 11](<Ars Magica 5e - Covenants.md#minor-site-hooks>).

# Chapter 5: Abilities
"""
    doc_path = tmp_path / "Ars Magica - Definitive Edition (Core Rules).md"
    doc_path.write_text(sample, encoding="utf-8")

    virtues, flaws = extract_virtues_and_flaws(doc_path)
    assert (
        "[[sources/Ars Magica - Definitive Edition (Core Rules)#page-48|page 48]]"
        in virtues[0].body
    )
    assert (
        "[[sources/Ars Magica 5e - Art & Academe#grammar|*Art and Academe*, page 103]]"
        in virtues[0].body
    )
    assert (
        "[[sources/Ars Magica - Definitive Edition (Core Rules)#harnessed-magic|page 85]]"
        in flaws[0].body
    )
    assert (
        "[[sources/Ars Magica 5e - Covenants#minor-site-hooks|*Covenants*, page 11]]"
        in flaws[0].body
    )



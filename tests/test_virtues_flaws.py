# SPDX-License-Identifier: MIT
"""Unit and integration tests for Virtues and Flaws extraction."""

from pathlib import Path

import pytest

from obsidian_ars_magica.abilities import extract_abilities
from obsidian_ars_magica.models import VirtueFlawEntry
from obsidian_ars_magica.virtues_flaws import (
    KNOWN_ABILITY_TYPES,
    export_virtues_and_flaws,
    extract_virtues_and_flaws,
    format_entry_markdown,
    parse_ability_type_unlocks,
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
        unlocks_ability_types=["Academic", "Supernatural"],
        unlocks_abilities=["Second Sight"],
        unlocks_ability_types_note="Choose one",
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
    assert 'unlocks_ability_types:\n  - "Academic"\n  - "Supernatural"' in md
    assert 'unlocks_abilities:\n  - "[[abilities/Second-Sight|Second Sight]]"' in md
    assert 'unlocks_ability_types_note: "Choose one"' in md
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


def test_parse_ability_type_unlocks_direct_and_choice():
    assert parse_ability_type_unlocks(
        "You may purchase Academic Abilities during character generation."
    ) == (["Academic"], [], None)
    assert parse_ability_type_unlocks(
        "You may take Martial Abilities at character generation."
    ) == (["Martial"], [], None)
    assert parse_ability_type_unlocks(
        "You may not take the Wealthy Virtue, but you may take Martial Abilities at character creation."
    ) == (["Martial"], [], None)
    assert parse_ability_type_unlocks(
        "At character creation, he is allowed to learn Martial Abilities."
    ) == (["Martial"], [], None)
    assert parse_ability_type_unlocks(
        "You can spend experience points on Arcane Abilities at character creation."
    ) == (["Arcane"], [], None)
    assert parse_ability_type_unlocks(
        "You may take Academic skills during character creation."
    ) == (["Academic"], [], None)
    assert parse_ability_type_unlocks(
        "He may learn any Academic Ability, and may teach it to his students."
    ) == (["Academic"], [], None)
    assert parse_ability_type_unlocks(
        "Academic Abilities may be bought for the character, during character generation."
    ) == (["Academic"], [], None)
    assert parse_ability_type_unlocks(
        "The character receives an additional 300 experience points, "
        "which must be spent on Latin and Academic Abilities."
    ) == (["Academic"], [], None)
    assert parse_ability_type_unlocks(
        "You may take Academic and Martial Abilities during character generation."
    ) == (["Academic", "Martial"], [], None)
    assert parse_ability_type_unlocks(
        "You may learn Academic, Arcane, and Martial Abilities during character creation."
    ) == (["Academic", "Arcane", "Martial"], [], None)

    # Choice-of-type unlocks
    assert parse_ability_type_unlocks(
        "You may take one group of restricted Abilities during character generation, "
        "either Martial, Academic, or Arcane Abilities."
    ) == (["Academic", "Arcane", "Martial"], [], "Choose one")
    assert parse_ability_type_unlocks(
        "You may take one restricted group of Abilities during character creation, "
        "such as Academic or Martial Abilities."
    ) == (["Academic", "Martial"], [], "Choose one")
    assert parse_ability_type_unlocks(
        "You may take either Arcane or Academic Abilities, but not both, at character creation."
    ) == (["Academic", "Arcane"], [], "Choose one")


def test_parse_ability_type_unlocks_supernatural_abilities():
    assert parse_ability_type_unlocks(
        "Choosing this Virtue confers the Ability Second Sight 1 (page 170).",
        entry_types=["Supernatural"],
    ) == (["Supernatural"], ["Second Sight"], None)
    assert parse_ability_type_unlocks(
        "Choosing this Virtue confers the Ability Enchanting (Ability) 1 (page 164).",
        entry_types=["Supernatural"],
    ) == (["Supernatural"], ["Enchanting (Ability)"], None)
    assert parse_ability_type_unlocks(
        "This Virtue bestows the Ability Font of Knowledge 1.",
        entry_types=["Supernatural"],
    ) == (["Supernatural"], ["Font of Knowledge"], None)
    assert parse_ability_type_unlocks(
        "This Virtue gives the character the Supernatural Ability of Corpse Magic, at a score of 1.",
        entry_types=["Supernatural"],
    ) == (["Supernatural"], ["Corpse Magic"], None)
    assert parse_ability_type_unlocks(
        "Selecting this Virtue gives the character the Crafter's Healing Ability at a score of 1.",
        entry_types=["Supernatural"],
    ) == (["Supernatural"], ["Crafter's Healing"], None)
    assert parse_ability_type_unlocks(
        "This gives her the Supernatural Ability Hex at 1.",
        entry_types=["Supernatural"],
    ) == (["Supernatural"], ["Hex"], None)
    assert parse_ability_type_unlocks(
        "She gains the Supernatural Ability Induction (page 166) with a score of 1.",
        entry_types=["Supernatural"],
    ) == (["Supernatural"], ["Induction"], None)
    assert parse_ability_type_unlocks(
        "This Virtue grants a score of 1 in the Supernatural Ability Summon Animals.",
        entry_types=["Supernatural"],
    ) == (["Supernatural"], ["Summon Animals"], None)
    # Hypothetical Supernatural Flaw conferring a Supernatural Ability
    assert parse_ability_type_unlocks(
        "This Flaw gives the character the Supernatural Ability Hex at 1.",
        entry_types=["Supernatural"],
    ) == (["Supernatural"], ["Hex"], None)
    # Magical Blood conditional grant
    assert parse_ability_type_unlocks(
        "*Magic Spirit:* The character gains an appropriate Supernatural Ability "
        "(one associated with a Minor Virtue), such as Magic Sensitivity, Premonitions, "
        "Second Sight, or Wilderness Sense, with an initial score of 1.",
        entry_types=["Supernatural"],
    ) == (
        ["Supernatural"],
        [],
        "Magic Spirit bloodline only; one Minor Supernatural Ability",
    )


def test_parse_ability_type_unlocks_false_positive_guards():
    # Bonus-XP-only exceptions
    assert parse_ability_type_unlocks(
        "You have an additional 50 experience points, which may be spent on General, "
        "Academic, or Martial Abilities. You may not, however, buy Academic or Martial "
        "Abilities with your normal pool of experience points unless you have another "
        "Virtue or Flaw permitting that."
    ) == ([], [], None)
    assert parse_ability_type_unlocks(
        "Giving him 50 additional experience points that may be spent on any Martial "
        "Abilities as well as Athletics, Guile, or Stealth."
    ) == ([], [], None)

    # Specific non-Supernatural ability / Lore enumerations
    assert parse_ability_type_unlocks(
        "They may purchase the Academic Abilities: Latin and Artes Liberales at character generation."
    ) == ([], [], None)
    assert parse_ability_type_unlocks(
        "You may purchase the Ability Infernal Lore, even if you are normally not permitted "
        "to buy Arcane Abilities."
    ) == ([], [], None)
    assert parse_ability_type_unlocks(
        "You may take that Lore at character generation even if you cannot learn other Arcane Abilities."
    ) == ([], [], None)

    # Prerequisites, prohibitions, and unrelated mentions
    assert parse_ability_type_unlocks(
        "To take this Virtue, you must be able to take Academic Abilities."
    ) == ([], [], None)
    assert parse_ability_type_unlocks(
        "For example, he must have a Virtue permitting him to take Arcane Abilities."
    ) == ([], [], None)
    assert parse_ability_type_unlocks(
        "Unless the character has a Virtue that permits it, no other experience points "
        "may be spent on Academic Abilities."
    ) == ([], [], None)
    assert parse_ability_type_unlocks(
        "You are unable to learn Martial Abilities or any other skills involving physical exertion."
    ) == ([], [], None)
    assert parse_ability_type_unlocks(
        "This may be Martial Abilities, or a more limited set of the others."
    ) == ([], [], None)
    assert parse_ability_type_unlocks(
        "While Brawl and Martial Abilities may be used in Performance Magic, the magus needs "
        "to perform semi-ritualistic movements."
    ) == ([], [], None)
    assert parse_ability_type_unlocks(
        "The rabbi must take the Educated (Hebrew) Virtue to provide the required Academic Abilities."
    ) == ([], [], None)

    # Hermetic Outer Mysteries (Arcane, not Supernatural)
    assert parse_ability_type_unlocks(
        "You start with the Ability Heartbeast 1.",
        entry_types=["Hermetic"],
    ) == ([], [], None)
    assert parse_ability_type_unlocks(
        "You have the Ability Faerie Magic 1.",
        entry_types=["Hermetic"],
    ) == ([], [], None)
    assert parse_ability_type_unlocks(
        "You have a score of 1 in Enigmatic Wisdom.",
        entry_types=["Hermetic"],
    ) == ([], [], None)
    assert parse_ability_type_unlocks(
        "All your spells start with a score of 1 in the corresponding Spell Mastery Ability.",
        entry_types=["Hermetic"],
    ) == ([], [], None)


def test_parse_virtues_and_flaws_ability_unlock_delegations():
    sample = """# Chapter 4: Virtues and Flaws

## List of Virtues
[Knight](#knight)

## Virtues

#### Knight
*Minor, Social Status*<br>
You may take Martial Abilities during character generation.

#### Emir
*Minor, Social Status*<br>
This is the same as the Knight Virtue, though with a different upbringing.

#### Brother Knight
*Minor, Social Status*<br>
You may take Academic and Martial Abilities during character generation.

#### Templar Commander
*Major, Social Status*<br>
This Virtue includes the effects of the Brother-Knight Virtue, and likewise can only be taken by male characters.

#### Doctor in (Faculty)
*Major, Social Status*<br>
The character receives an additional 300 experience points, which must be spent on Latin and Academic Abilities.

#### Magister in Medicina
*Major, Social Status*<br>
This Virtue offers the same benefits as Doctor in (Faculty).

#### Second Sight
*Minor, Supernatural*<br>
Choosing this Virtue confers the Ability Second Sight 1 (page 170).

#### Strong Faerie Blood
*Major, Supernatural*<br>
This gives you the Virtue Second Sight (see page 106) at no cost.

#### Spirit Votary
*Free, Mythic Companion*<br>
This Virtue grants the Second Sight Virtue for free, and allows two points of Virtues per Flaw.

#### Dowsing
*Minor, Supernatural*<br>
Choosing this Virtue confers the Ability Dowsing 1 (page 164).

#### Faerie Doctor
*Free, Mythic Companion*<br>
You get the Dowsing Virtue for free.

## List of Flaws
[University Dean](#university-dean)

## Flaws

#### University Dean
*Major, Story*<br>
The character must have the Virtue Doctor in (Faculty), and be at least 40 years old.

# Chapter 5: Abilities
"""
    virtues, flaws = parse_virtues_and_flaws(sample)
    by_name = {e.name: e for e in virtues + flaws}

    assert by_name["Emir"].unlocks_ability_types == ["Martial"]
    assert by_name["Templar Commander"].unlocks_ability_types == ["Academic", "Martial"]
    assert by_name["Magister in Medicina"].unlocks_ability_types == ["Academic"]

    assert by_name["Strong Faerie Blood"].unlocks_ability_types == ["Supernatural"]
    assert by_name["Strong Faerie Blood"].unlocks_abilities == ["Second Sight"]
    assert by_name["Strong Faerie Blood"].unlocked_ability_links == [
        "[[abilities/Second-Sight|Second Sight]]"
    ]

    assert by_name["Spirit Votary"].unlocks_ability_types == ["Supernatural"]
    assert by_name["Spirit Votary"].unlocks_abilities == ["Second Sight"]

    assert by_name["Faerie Doctor"].unlocks_ability_types == ["Supernatural"]
    assert by_name["Faerie Doctor"].unlocks_abilities == ["Dowsing"]

    # Prerequisite must NOT inherit unlocks
    assert by_name["University Dean"].unlocks_ability_types == []
    assert by_name["University Dean"].unlocks_abilities == []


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

    # Verify ability-type unlock invariants across all 626 entries
    supernatural_ability_names = {
        a.name for a in extract_abilities(CORE_RULES_PATH) if a.ability_type == "Supernatural"
    }
    for e in all_entries:
        assert set(e.unlocks_ability_types).issubset(KNOWN_ABILITY_TYPES), (
            f"Unexpected ability type on {e.name}: {e.unlocks_ability_types}"
        )
        assert e.unlocks_ability_types == sorted(
            e.unlocks_ability_types,
            key=lambda t: KNOWN_ABILITY_TYPES.index(t),
        ), f"Non-canonical ability type ordering on {e.name}: {e.unlocks_ability_types}"
        for ab in e.unlocks_abilities:
            assert ab in supernatural_ability_names, (
                f"Unlocked ability {ab!r} on {e.name} is not a Chapter 5 Supernatural Ability"
            )
            assert "Supernatural" in e.unlocks_ability_types

    # Spot-check Academic, Arcane, Martial, multi-type, choice, and delegated unlocks
    assert by_name["Educated"].unlocks_ability_types == ["Academic"]
    assert by_name["Town Magistrate"].unlocks_ability_types == ["Academic"]
    assert by_name["Troubadour/Trobairitz"].unlocks_ability_types == ["Academic"]
    assert by_name["Doctor in (Faculty)"].unlocks_ability_types == ["Academic"]
    assert by_name["Magister in Medicina"].unlocks_ability_types == ["Academic"]
    assert by_name["Failed Monk"].unlocks_ability_types == ["Academic"]

    assert by_name["Arcane Lore"].unlocks_ability_types == ["Arcane"]
    assert by_name["Master Bard"].unlocks_ability_types == ["Arcane"]

    assert by_name["Warrior"].unlocks_ability_types == ["Martial"]
    assert by_name["Knight"].unlocks_ability_types == ["Martial"]
    assert by_name["Emir"].unlocks_ability_types == ["Martial"]
    assert by_name["Outlaw"].unlocks_ability_types == ["Martial"]
    assert by_name["Outlaw Leader"].unlocks_ability_types == ["Martial"]
    assert by_name["Branded Criminal"].unlocks_ability_types == ["Martial"]

    assert by_name["Brother Knight"].unlocks_ability_types == ["Academic", "Martial"]
    assert by_name["Templar Commander"].unlocks_ability_types == ["Academic", "Martial"]
    assert by_name["Redcap"].unlocks_ability_types == ["Academic", "Arcane", "Martial"]
    assert by_name["Failed Apprentice"].unlocks_ability_types == ["Academic", "Arcane", "Martial"]

    assert by_name["Custos"].unlocks_ability_types == ["Academic", "Arcane", "Martial"]
    assert by_name["Custos"].unlocks_ability_types_note == "Choose one"
    assert by_name["Templar Specialist"].unlocks_ability_types == ["Academic", "Martial"]
    assert by_name["Templar Specialist"].unlocks_ability_types_note == "Choose one"
    assert by_name["Wise One"].unlocks_ability_types == ["Academic", "Arcane"]
    assert by_name["Wise One"].unlocks_ability_types_note == "Choose one"

    # Every Chapter 5 Supernatural Ability is unlocked by its matching Supernatural Virtue
    for sup_ab in supernatural_ability_names:
        assert by_name[sup_ab].unlocks_ability_types == ["Supernatural"]
        assert by_name[sup_ab].unlocks_abilities == [sup_ab]
        assert by_name[sup_ab].unlocks_ability_types_note is None

    # Indirect & conditional Supernatural Ability unlocks
    assert by_name["Strong Faerie Blood"].unlocks_ability_types == ["Supernatural"]
    assert by_name["Strong Faerie Blood"].unlocks_abilities == ["Second Sight"]
    assert by_name["Spirit Votary"].unlocks_ability_types == ["Supernatural"]
    assert by_name["Spirit Votary"].unlocks_abilities == ["Second Sight"]
    assert by_name["Faerie Doctor"].unlocks_ability_types == ["Supernatural"]
    assert by_name["Faerie Doctor"].unlocks_abilities == ["Dowsing"]
    assert by_name["Magical Blood"].unlocks_ability_types == ["Supernatural"]
    assert by_name["Magical Blood"].unlocks_abilities == []
    assert by_name["Magical Blood"].unlocks_ability_types_note == (
        "Magic Spirit bloodline only; one Minor Supernatural Ability"
    )

    # Excluded / partial / prerequisite entries must remain empty
    for excluded_name in (
        "Privileged Upbringing",
        "Trained Assassin",
        "University Grammar Teacher",
        "Jurist",
        "Baccalaureus",
        "Faerie Friend",
        "Diabolic Past",
        "Student of (Realm)",
        "Hermetic Magus",
        "The Gift",
        "Heartbeast",
        "Faerie Magic",
        "The Enigma",
        "Flawless Magic",
        "University Dean",
        "Ability Block",
        "Enfeebled",
        "Physician of Salerno",
    ):
        assert by_name[excluded_name].unlocks_ability_types == [], (
            f"Expected no ability-type unlocks on {excluded_name}"
        )
        assert by_name[excluded_name].unlocks_abilities == []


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

    educated_content = (virtues_dir / "Educated.md").read_text(encoding="utf-8")
    assert 'unlocks_ability_types:\n  - "Academic"' in educated_content
    assert "unlocks_abilities: []" in educated_content

    second_sight_content = (virtues_dir / "Second-Sight.md").read_text(encoding="utf-8")
    assert 'unlocks_ability_types:\n  - "Supernatural"' in second_sight_content
    assert 'unlocks_abilities:\n  - "[[abilities/Second-Sight|Second Sight]]"' in second_sight_content

    outlaw_leader_content = (flaws_dir / "Outlaw-Leader.md").read_text(encoding="utf-8")
    assert 'unlocks_ability_types:\n  - "Martial"' in outlaw_leader_content
    assert "unlocks_abilities: []" in outlaw_leader_content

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



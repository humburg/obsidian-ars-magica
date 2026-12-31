# SPDX-License-Identifier: MIT
"""Unit and integration tests for Abilities extraction and export."""

from pathlib import Path

import pytest

from obsidian_ars_magica.abilities import (
    export_abilities,
    extract_abilities,
    extract_abilities_and_sidebars,
    format_ability_frontmatter,
    format_ability_markdown,
    parse_abilities,
    parse_abilities_and_sidebars,
    split_specialties,
)
from obsidian_ars_magica.models import AbilityEntry

CORE_RULES_PATH = Path(
    "Ars-Magica-Open-License/reviewed/Ars Magica - Definitive Edition (Core Rules).md"
)


def test_split_specialties_standard():
    res = split_specialties("falconry, specific animals. (General)")
    assert res == ["falconry", "specific animals"]


def test_split_specialties_with_parentheses():
    raw = (
        "searching for a particular kind of thing (water, gold, etc.), "
        "searching in a particular kind of place. (Supernatural)"
    )
    res = split_specialties(raw)
    assert res == [
        "searching for a particular kind of thing (water, gold, etc.)",
        "searching in a particular kind of place",
    ]


def test_split_specialties_with_html_br_and_colons():
    raw = "<br>*Specialties:* cauterization, diagnosis, binding wounds, setting bones."
    res = split_specialties(raw)
    assert res == ["cauterization", "diagnosis", "binding wounds", "setting bones"]


def test_split_specialties_empty():
    assert split_specialties("") == []
    assert split_specialties("   ") == []


def test_ability_model_filename():
    e1 = AbilityEntry(name="Animal Handling", ability_type="General")
    assert e1.filename == "Animal-Handling.md"

    e2 = AbilityEntry(name="(Area) Lore", ability_type="General")
    assert e2.filename == "Area-Lore.md"

    e3 = AbilityEntry(name="Theology: Christian", ability_type="Academic")
    assert e3.filename == "Theology-Christian.md"

    e4 = AbilityEntry(name="Craft (Type)", ability_type="General")
    assert e4.filename == "Craft-Type.md"


def test_ability_model_tags_and_aliases():
    e1 = AbilityEntry(name="Animal Handling", ability_type="General")
    assert e1.tags == ["ability", "general"]
    assert e1.aliases == ["Animal Handling"]

    e2 = AbilityEntry(name="Chirurgy", ability_type="General")
    assert e2.tags == ["ability", "general"]
    assert e2.aliases == ["Chirurgy", "Chirurgy (kie-RUHR-gee)"]


def test_format_ability_frontmatter():
    entry = AbilityEntry(
        name="Animal Handling",
        ability_type="General",
        specialties=["falconry", "specific animals"],
        untrained=True,
    )
    fm = format_ability_frontmatter(entry)
    assert fm.startswith("---\n")
    assert 'name: "Animal Handling"' in fm
    assert 'category: "Ability"' in fm
    assert 'type: "General"' in fm
    assert "specialties:\n  - \"falconry\"\n  - \"specific animals\"" in fm
    assert "untrained: true" in fm
    assert 'source: "Definitive Edition"' in fm
    assert fm.endswith("---")


def test_format_ability_markdown():
    entry = AbilityEntry(
        name="Animal Handling",
        ability_type="General",
        specialties=["falconry", "specific animals"],
        untrained=True,
        body="Care and use of animals, including raising, tending, grooming, and healing them.\n\n*Specialties:* falconry, specific animals. (General)",
    )
    md = format_ability_markdown(entry)

    assert md.startswith("---\n")
    assert 'name: "Animal Handling"' in md
    assert 'category: "Ability"' in md
    assert 'type: "General"' in md
    assert "specialties:\n  - \"falconry\"\n  - \"specific animals\"" in md
    assert "untrained: true" in md
    assert "aliases:\n  - \"Animal Handling\"" in md
    assert "tags:\n  - \"ability\"\n  - \"general\"" in md
    assert "\n# Animal Handling\n\n" in md
    assert "*Specialties:* falconry, specific animals. (General)" in md


def test_extract_abilities_synthetic(tmp_path: Path):
    sample_content = r"""# Chapter 5: Abilities

## Abilities by Type

#### General Abilities

[Animal Handling](#animal-handling)<br>
[(Area) Lore\*](#area-lore)<br>

#### Supernatural Abilities

[Hex\*](#hex)<br>

## Ability List

#### Animal Handling
Care and use of animals.<br>
*Specialties:* falconry, specific animals. (General)

#### (Area) Lore\*
Knowledge of one particular region.<br>
*Specialties:* geography, history. (General)

#### Hex\*
The character has the power to bring about injury.

#### Hex Delay Modifiers

| Delay | Modifier |
| ----- | -------- |
| day   | -6       |

Specialties: duration, effect. (Supernatural)

#### Hex Effects

| Ease Factor | Severity |
| ----------- | -------- |
| 6+          | Minor    |

# Chapter 6: Covenants
"""
    doc_path = tmp_path / "sample_abilities.md"
    doc_path.write_text(sample_content, encoding="utf-8")

    abilities = extract_abilities(doc_path)

    assert len(abilities) == 3

    # Check Animal Handling
    a1 = abilities[0]
    assert a1.name == "Animal Handling"
    assert a1.ability_type == "General"
    assert a1.untrained is True
    assert a1.specialties == ["falconry", "specific animals"]
    assert "Care and use of animals." in a1.body

    # Check (Area) Lore
    a2 = abilities[1]
    assert a2.name == "(Area) Lore"
    assert a2.ability_type == "General"
    assert a2.untrained is False
    assert a2.specialties == ["geography", "history"]

    # Check Hex (ensuring Hex Delay Modifiers and Hex Effects are absorbed into body)
    a3 = abilities[2]
    assert a3.name == "Hex"
    assert a3.ability_type == "Supernatural"
    assert a3.untrained is False
    assert a3.specialties == ["duration", "effect"]
    assert "#### Hex Delay Modifiers" in a3.body
    assert "#### Hex Effects" in a3.body
    assert "| day   | -6       |" in a3.body


@pytest.mark.skipif(not CORE_RULES_PATH.exists(), reason="Core rules file not found")
def test_extract_abilities_core_rules():
    abilities = extract_abilities(CORE_RULES_PATH)

    # Exactly 78 abilities
    assert len(abilities) == 78

    # Unique filenames
    filenames = [a.filename for a in abilities]
    assert len(filenames) == len(set(filenames))

    # Type counts match canonical categories
    type_counts: dict[str, int] = {}
    for a in abilities:
        type_counts[a.ability_type] = type_counts.get(a.ability_type, 0) + 1
        assert a.name
        assert a.ability_type
        assert len(a.body) > 20, f"Ability body too short: {a.name}"

    assert type_counts["General"] == 29
    assert type_counts["Academic"] == 12
    assert type_counts["Arcane"] == 12
    assert type_counts["Martial"] == 4
    assert type_counts["Supernatural"] == 21

    # Check specific complex abilities (sidebars extracted and linked, not inline)
    by_name = {a.name: a for a in abilities}

    for ab in abilities:
        assert "\n>" not in ab.body, f"Unexpected blockquote in {ab.name}"
        assert not ab.body.startswith(">"), f"Unexpected blockquote in {ab.name}"

    hex_ability = by_name["Hex"]
    assert hex_ability.untrained is False
    assert "#### Hex Delay Modifiers" not in hex_ability.body
    assert "#### Hex Effects" not in hex_ability.body
    assert hex_ability.related_sidebars == ["Hex Delay Modifiers", "Hex Effects"]
    assert len(hex_ability.specialties) >= 3

    art_of_memory = by_name["Art of Memory"]
    assert art_of_memory.untrained is False
    assert "#### Memorization Ease Factors" not in art_of_memory.body
    assert art_of_memory.related_sidebars == ["Memorization Ease Factors"]

    corpse_magic = by_name["Corpse Magic"]
    assert corpse_magic.untrained is False
    assert "#### Corpse Magic Ease Factor Outcome" not in corpse_magic.body
    assert corpse_magic.related_sidebars == ["Corpse Magic Ease Factor Outcome"]
    assert "kings" in corpse_magic.specialties

    curse_throwing = by_name["Curse-Throwing"]
    assert curse_throwing.related_sidebars == ["Example of Curse-Throwing"]

    assert by_name["Entrancement"].related_sidebars == ["Entrancement and Induction"]
    assert by_name["Induction"].related_sidebars == ["Entrancement and Induction"]

    # Verify extracted Ability sidebars and bidirectional links
    _, sidebars = extract_abilities_and_sidebars(CORE_RULES_PATH)
    assert len(sidebars) == 6
    sidebar_by_name = {s.name: s for s in sidebars}
    assert set(sidebar_by_name.keys()) == {
        "Memorization Ease Factors",
        "Corpse Magic Ease Factor Outcome",
        "Example of Curse-Throwing",
        "Hex Delay Modifiers",
        "Hex Effects",
        "Entrancement and Induction",
    }
    assert sidebar_by_name["Entrancement and Induction"].related_entries == [
        ("Entrancement", "abilities"),
        ("Induction", "abilities"),
    ]
    assert sidebar_by_name["Hex Delay Modifiers"].related_entries == [("Hex", "abilities")]
    assert sidebar_by_name["Hex Effects"].related_entries == [("Hex", "abilities")]
    assert sidebar_by_name["Memorization Ease Factors"].related_entries == [
        ("Art of Memory", "abilities")
    ]

    # Chapter-end horizontal rule / page marker trimmed from Wilderness Sense
    assert "---" not in by_name["Wilderness Sense"].body

    chirurgy = by_name["Chirurgy"]
    assert chirurgy.untrained is False
    assert "cauterization" in chirurgy.specialties
    assert "Chirurgy (kie-RUHR-gee)" in chirurgy.aliases

    animal_handling = by_name["Animal Handling"]
    assert animal_handling.untrained is True


@pytest.mark.skipif(not CORE_RULES_PATH.exists(), reason="Core rules file not found")
def test_export_abilities(tmp_path: Path):
    counts = export_abilities(CORE_RULES_PATH, tmp_path)

    assert counts["abilities"] == 80  # 78 DE + 2 supplement weapon abilities
    assert counts["sidebars"] == 6

    abilities_dir = tmp_path / "abilities"
    sidebars_dir = tmp_path / "sidebars"
    files = list(abilities_dir.glob("*.md"))
    assert len(files) == 80
    assert len(list(sidebars_dir.glob("*.md"))) == 6
    assert (abilities_dir / "Crossbow.md").exists()
    assert (abilities_dir / "Profession-Naffatun.md").exists()

    # Check sample file
    sample = abilities_dir / "Animal-Handling.md"
    assert sample.exists()
    content = sample.read_text(encoding="utf-8")
    assert 'name: "Animal Handling"' in content
    assert 'type: "General"' in content
    assert "untrained: true" in content
    assert "sidebars: []" in content
    assert "# Animal Handling" in content
    assert "*Specialties:* falconry, specific animals. (General)" in content

    # Check Ability with linked sidebars and bidirectional sidebar note
    hex_content = (abilities_dir / "Hex.md").read_text(encoding="utf-8")
    assert '  - "[[sidebars/Hex-Delay-Modifiers|Hex Delay Modifiers]]"' in hex_content
    assert '  - "[[sidebars/Hex-Effects|Hex Effects]]"' in hex_content
    assert (
        "**Related Sidebars:** [[sidebars/Hex-Delay-Modifiers|Hex Delay Modifiers]], "
        "[[sidebars/Hex-Effects|Hex Effects]]"
    ) in hex_content

    ei_sidebar = (sidebars_dir / "Entrancement-and-Induction.md").read_text(encoding="utf-8")
    assert 'name: "Entrancement and Induction"' in ei_sidebar
    assert "[[abilities/Entrancement|Entrancement]]" in ei_sidebar
    assert "[[abilities/Induction|Induction]]" in ei_sidebar

    # Verify standalone base file
    assert (tmp_path / "abilities.base").exists()


def test_parse_abilities_in_memory():
    sample = """# Chapter 5: Abilities

## Abilities by Type

#### General Abilities

[Riding](#riding)<br>

## Ability List

#### Riding
Handling horses.
*Specialties:* horses. (General)

# Chapter 6: Covenants
"""
    abilities = parse_abilities(sample)
    assert len(abilities) == 1
    assert abilities[0].name == "Riding"
    assert abilities[0].ability_type == "General"
    assert abilities[0].untrained is True
    assert abilities[0].specialties == ["horses"]


def test_extract_abilities_rewrites_local_links(tmp_path: Path):
    sample = """# Chapter 5: Abilities

## Abilities by Type

#### General Abilities

[Chirurgy\\*](#chirurgy)<br>

## Ability List

#### Chirurgy* (kie-RUHR-gee)
Middle Ages-style surgery. See [page 405](#page-405) for rules.<br>
*Specialties:* cauterization, diagnosis. (General)

# Chapter 6: Covenants
"""
    doc_path = tmp_path / "Core Rules.md"
    doc_path.write_text(sample, encoding="utf-8")

    abilities = extract_abilities(doc_path)
    assert len(abilities) == 1
    assert abilities[0].name == "Chirurgy"
    assert abilities[0].ability_type == "General"
    assert abilities[0].untrained is False
    assert abilities[0].specialties == ["cauterization", "diagnosis"]
    assert "[[sources/Core Rules#page-405|page 405]]" in abilities[0].body


def test_parse_abilities_and_sidebars_synthetic():
    sample = r"""# Chapter 5: Abilities

## Abilities by Type

#### Supernatural Abilities

[Entrancement\*](#entrancement)<br>
[Hex\*](#hex)<br>
[Induction\*](#induction)<br>

## Ability List

#### Entrancement\*
Control over another's mind.<br>
*Specialties:* commands. (Supernatural)

#### Hex\*
First paragraph of Hex.

> #### Hex Delay Modifiers
>
> | Delay | Modifier |
> | ----- | -------- |
> | day   | -6       |

<!-- p. 166 --><a id="page-166"></a>

Second paragraph of Hex. Specialties: duration, effect. (Supernatural)

> #### Hex Effects
>
> | Ease Factor | Severity |
> | ----------- | -------- |
> | 6+          | Minor    |

#### Induction\*
Create illusions in a person's mind.<br>
*Specialties:* illusions. (Supernatural)

> #### Entrancement and Induction
>
> Entrancement and Induction differ in practice.

---

<!-- p. 173 --><a id="page-173"></a>

# Chapter 6: Covenants
"""
    abilities, sidebars = parse_abilities_and_sidebars(sample)
    by_name = {a.name: a for a in abilities}
    sidebar_by_name = {s.name: s for s in sidebars}

    # Mid-body sidebar extracted while preserving paragraph break between halves
    assert "First paragraph of Hex.\n\nSecond paragraph of Hex." in by_name["Hex"].body
    assert "<!-- p. 166 -->" not in by_name["Hex"].body
    assert by_name["Hex"].specialties == ["duration", "effect"]
    assert by_name["Hex"].related_sidebars == ["Hex Delay Modifiers", "Hex Effects"]

    # Multi-ability sidebar links to both Entrancement and Induction
    assert by_name["Entrancement"].related_sidebars == ["Entrancement and Induction"]
    assert by_name["Induction"].related_sidebars == ["Entrancement and Induction"]
    assert sidebar_by_name["Entrancement and Induction"].related_entries == [
        ("Entrancement", "abilities"),
        ("Induction", "abilities"),
    ]
    assert "---" not in by_name["Induction"].body

    # Markdown output includes frontmatter sidebars list and clickable footer
    hex_md = format_ability_markdown(by_name["Hex"])
    assert "**Related Sidebars:** [[sidebars/Hex-Delay-Modifiers|Hex Delay Modifiers]], [[sidebars/Hex-Effects|Hex Effects]]" in hex_md




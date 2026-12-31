# SPDX-License-Identifier: MIT
"""Unit and integration tests for Equipment extraction and export."""

from pathlib import Path

import pytest

from obsidian_ars_magica.equipment import (
    export_equipment,
    extract_equipment,
    format_armor_frontmatter,
    format_armor_markdown,
    format_melee_weapon_frontmatter,
    format_melee_weapon_markdown,
    format_missile_weapon_frontmatter,
    format_missile_weapon_markdown,
    format_signed_stat,
    normalize_cost,
    normalize_equipment_name,
    normalize_weapon_ability,
    parse_equipment,
    parse_stat_int,
)
from obsidian_ars_magica.models import ArmorEntry, MeleeWeaponEntry, MissileWeaponEntry

CORE_RULES_PATH = Path(
    "Ars-Magica-Open-License/reviewed/Ars Magica - Definitive Edition (Core Rules).md"
)


def test_normalize_equipment_name():
    assert normalize_equipment_name("Chain Mail") == ("Chain Mail", "Chain Mail", 0)
    assert normalize_equipment_name("Sword, Long") == ("Long Sword", "Sword, Long", 0)
    assert normalize_equipment_name("Spear, Long***") == ("Long Spear", "Spear, Long", 3)
    assert normalize_equipment_name("Bludgeon*") == ("Bludgeon", "Bludgeon", 1)
    assert normalize_equipment_name("Mace**") == ("Mace", "Mace", 2)
    assert normalize_equipment_name("Bow, Long*") == ("Long Bow", "Bow, Long", 1)
    assert normalize_equipment_name("Axe, Throwing") == ("Throwing Axe", "Axe, Throwing", 0)
    assert normalize_equipment_name("Shield, Buckler") == ("Buckler Shield", "Shield, Buckler", 0)
    assert normalize_equipment_name("Metal Reinf Leather") == (
        "Metal Reinforced Leather",
        "Metal Reinf Leather",
        0,
    )
    assert normalize_equipment_name("Metal Reinf. Leather") == (
        "Metal Reinforced Leather",
        "Metal Reinf. Leather",
        0,
    )
    assert normalize_equipment_name("Quilted/Fur") == ("Quilted/Fur", "Quilted/Fur", 0)


def test_parse_stat_int():
    assert parse_stat_int("0") == 0
    assert parse_stat_int("+4") == 4
    assert parse_stat_int("12") == 12
    assert parse_stat_int("-2") == -2
    assert parse_stat_int("\u20131") == -1  # en-dash
    assert parse_stat_int("\u20143") == -3  # em-dash
    assert parse_stat_int("\u22126") == -6  # minus sign
    assert parse_stat_int("n/a") is None
    assert parse_stat_int("N/A") is None
    assert parse_stat_int("") is None


def test_normalize_cost():
    assert normalize_cost("Inexp.") == "Inexpensive"
    assert normalize_cost("Std.") == "Standard"
    assert normalize_cost("Std") == "Standard"
    assert normalize_cost("Exp.") == "Expensive"
    assert normalize_cost("n/a") is None
    assert normalize_cost("") is None


def test_normalize_weapon_ability():
    assert normalize_weapon_ability("Brawl") == "Brawl"
    assert normalize_weapon_ability("Single") == "Single Weapon"
    assert normalize_weapon_ability("Great") == "Great Weapon"
    assert normalize_weapon_ability("Thrown") == "Thrown Weapon"
    assert normalize_weapon_ability("Bow") == "Bows"


def test_format_signed_stat():
    assert format_signed_stat(4) == "+4"
    assert format_signed_stat(0) == "0"
    assert format_signed_stat(-2) == "-2"
    assert format_signed_stat(None) == "n/a"
    assert format_signed_stat(30, signed=False) == "30"


def test_equipment_model_properties():
    armor = ArmorEntry(
        name="Metal Reinforced Leather",
        raw_name="Metal Reinf Leather",
        partial_prot=2,
        partial_load=2,
        full_prot=4,
        full_load=4,
        cost="Standard",
    )
    assert armor.filename == "Metal-Reinforced-Leather.md"
    assert armor.aliases == ["Metal Reinforced Leather", "Metal Reinf Leather"]
    assert armor.tags == ["equipment", "armor", "standard"]

    buckler = MeleeWeaponEntry(
        name="Buckler Shield",
        raw_name="Shield, Buckler",
        ability="Single Weapon",
        cost="Standard",
    )
    assert buckler.filename == "Buckler-Shield.md"
    assert buckler.ability_link == "[[Single-Weapon|Single Weapon]]"
    assert buckler.aliases == ["Buckler Shield", "Buckler", "Shield, Buckler"]
    assert buckler.tags == ["equipment", "melee-weapon", "single-weapon", "standard"]

    long_bow = MissileWeaponEntry(
        name="Long Bow",
        raw_name="Bow, Long",
        ability="Bows",
        two_handed=True,
        cost="Expensive",
    )
    assert long_bow.filename == "Long-Bow.md"
    assert long_bow.ability_link == "[[Bows]]"
    assert long_bow.aliases == ["Long Bow", "Bow, Long"]
    assert long_bow.tags == ["equipment", "missile-weapon", "bows", "two-handed", "expensive"]

    crossbow = MissileWeaponEntry(name="Crossbow", ability="Crossbow")
    assert crossbow.ability_link == "[[abilities/Crossbow|Crossbow]]"


def test_format_armor_frontmatter_and_markdown():
    entry = ArmorEntry(
        name="Quilted/Fur",
        raw_name="Quilted/Fur",
        partial_prot=1,
        partial_load=2,
        full_prot=None,
        full_load=None,
        cost="Inexpensive",
        body="Quilted cloth, a thin layer of leather, or layers of fur is the most basic of armor.",
    )
    fm = format_armor_frontmatter(entry)
    assert 'name: "Quilted/Fur"' in fm
    assert 'category: "Armor"' in fm
    assert "partial_prot: 1" in fm
    assert "partial_load: 2" in fm
    assert "full_prot:" in fm
    assert "full_load:" in fm
    assert 'cost: "Inexpensive"' in fm
    assert 'armor_type: "Body Armor"' in fm
    assert "animal_only: false" in fm
    assert 'source: "Definitive Edition"' in fm

    md = format_armor_markdown(entry)
    assert "# Quilted/Fur" in md
    assert "> [!metadata] **Armor** | **Cost:** Inexpensive" in md
    assert "> - **Partial:** Prot 1, Load 2" in md
    assert "> - **Full:** n/a" in md
    assert "Quilted cloth, a thin layer of leather" in md


def test_format_melee_weapon_markdown():
    entry = MeleeWeaponEntry(
        name="Long Spear",
        raw_name="Spear, Long",
        ability="Great Weapon",
        init=3,
        atk=3,
        dfn=1,
        dam=7,
        strength=0,
        load=3,
        cost="Inexpensive",
        footnote="Includes the lance, if used dismounted.",
        body="Any spear too long to use one-handed.",
    )
    fm = format_melee_weapon_frontmatter(entry)
    assert 'ability: "Great Weapon"' in fm
    assert "init: 3" in fm
    assert "strength: 0" in fm
    assert 'footnote: "Includes the lance, if used dismounted."' in fm

    md = format_melee_weapon_markdown(entry)
    assert "# Long Spear" in md
    assert "> [!metadata] **Melee Weapon** | **Ability:** [[Great-Weapon|Great Weapon]] | **Cost:** Inexpensive" in md
    assert "> - **Init:** +3 | **Atk:** +3 | **Dfn:** +1 | **Dam:** +7" in md
    assert "> - **Str:** 0 | **Load:** 3" in md
    assert "> - **Note:** Includes the lance, if used dismounted." in md
    assert "Any spear too long to use one-handed." in md


def test_format_missile_weapon_markdown():
    entry = MissileWeaponEntry(
        name="Long Bow",
        raw_name="Bow, Long",
        ability="Bows",
        init=-2,
        atk=4,
        dfn=0,
        dam=8,
        range=30,
        strength=2,
        load=2,
        cost="Expensive",
        two_handed=True,
        footnote="Requires two free hands to load and fire.",
        body="The famous English longbow.",
    )
    fm = format_missile_weapon_frontmatter(entry)
    assert 'ability: "Bows"' in fm
    assert "init: -2" in fm
    assert "range: 30" in fm
    assert "two_handed: true" in fm

    md = format_missile_weapon_markdown(entry)
    assert "# Long Bow" in md
    assert "> [!metadata] **Missile Weapon** | **Ability:** [[Bows]] | **Cost:** Expensive" in md
    assert "> - **Init:** -2 | **Atk:** +4 | **Dfn:** 0 | **Dam:** +8 | **Range:** 30" in md
    assert "> - **Str:** +2 | **Load:** 2" in md
    assert "> - **Note:** Requires two free hands to load and fire." in md
    assert "The famous English longbow." in md


SYNTHETIC_EQUIPMENT = """# Chapter 11: Obstacles

## Combat

### Armor

#### Materials

Quilted cloth is basic armor. At the top of 1220 technology lies chain mail.

#### Armor Table

| <br>Material | Partial<br>Prot | <br>Load | Full<br>Prot | <br>Load | <br>Cost |
| --- | --- | --- | --- | --- | --- |
| Quilted/Fur | 1 | 2 | n/a | n/a | Inexp. |
| Chain Mail | 6 | 4 | 9 | 6 | Exp. |

### Melee Weapon Statistics

| | Ability | Init | Atk | Dfn | Dam | Str | Load | Cost |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Dodge | Brawl | 0 | n/a | 0 | n/a | n/a | 0 | n/a |
| Knife | Brawl | 0 | +1 | 0 | +2 | –6 | 0 | Inexp. |
| Sword, Long | Single | +2 | +4 | +1 | +6 | 0 | 1 | Exp. |
| Spear, Long*** | Great | +3 | +3 | +1 | +7 | 0 | 3 | Inexp. |

\\*\\*\\* Includes the lance, if used dismounted.

### Missile Weapon Statistics

| Weapon | Ability | Init | Atk | Def | Dam | Range | Str | Load | Cost |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Knife | Thrown | 0 | +1 | 0 | +2 | 5 | –2 | 0 | Inexp. |
| Bow, Long* | Bow | –2 | +4 | 0 | +8 | 30 | +2 | 2 | Exp. |

\\* Requires two free hands to load and fire.

### Weapon Descriptions

#### Brawling Weapons

**Dodge:** Simply getting out of the way.

**Knife:** Any sharp knife of 6 inches or lesser length.

#### Single Weapons

**Sword, Long:** Any sword over 28 inches long.

<!-- p. 402 --><a id="page-402"></a>

#### Great Weapons

**Spear, Long:** Any spear too long to use one-handed.

#### Missile Weapons

**Bow, Long:** The famous English longbow.

## Encumbrance

# Chapter 12: Realms

# Reference Guide

### Armor Table
| Material | Partial Prot | Partial Load | Full Prot | Full Load | Cost |
| --- | --- | --- | --- | --- | --- |
| Duplicate Armor | 9 | 9 | 9 | 9 | Exp. |
"""


def test_parse_equipment_synthetic():
    armor, melee, missile = parse_equipment(SYNTHETIC_EQUIPMENT, source_label="synthetic")

    # Reference Guide duplicate table must be ignored
    assert len(armor) == 2
    assert len(melee) == 4
    assert len(missile) == 2

    assert armor[0].name == "Quilted/Fur"
    assert armor[0].partial_prot == 1
    assert armor[0].full_prot is None
    assert armor[0].cost == "Inexpensive"
    assert "Quilted cloth" in armor[0].body

    assert armor[1].name == "Chain Mail"
    assert armor[1].full_prot == 9
    assert "chain mail" in armor[1].body

    # Check Dodge n/a stats
    dodge = melee[0]
    assert dodge.name == "Dodge"
    assert dodge.atk is None
    assert dodge.dam is None
    assert dodge.strength is None
    assert dodge.cost is None
    assert dodge.body == "Simply getting out of the way."

    # Check Long Spear 3-star footnote
    long_spear = melee[3]
    assert long_spear.name == "Long Spear"
    assert long_spear.ability == "Great Weapon"
    assert long_spear.footnote == "Includes the lance, if used dismounted."
    assert long_spear.body == "Any spear too long to use one-handed."

    # Check Knife inherits description from Brawling Weapons for Missile Weapons
    missile_knife = missile[0]
    assert missile_knife.name == "Knife"
    assert missile_knife.ability == "Thrown Weapon"
    assert missile_knife.range == 5
    assert missile_knife.strength == -2
    assert missile_knife.two_handed is False
    assert missile_knife.body == "Any sharp knife of 6 inches or lesser length."

    # Check Long Bow two_handed flag and footnote
    long_bow = missile[1]
    assert long_bow.name == "Long Bow"
    assert long_bow.ability == "Bows"
    assert long_bow.init == -2
    assert long_bow.two_handed is True
    assert long_bow.footnote == "Requires two free hands to load and fire."
    assert long_bow.body == "The famous English longbow."


def test_parse_equipment_missing_sections_raises():
    with pytest.raises(ValueError, match="Could not locate required equipment sections"):
        parse_equipment("# Chapter 11: Obstacles\n\nNo tables here.\n")


def test_export_equipment_synthetic(tmp_path: Path):
    source_file = tmp_path / "rules.md"
    source_file.write_text(SYNTHETIC_EQUIPMENT, encoding="utf-8")
    out_dir = tmp_path / "vault"

    counts = export_equipment(source_file, out_dir)
    assert counts == {"armor": 2, "melee_weapons": 4, "missile_weapons": 2}

    assert (out_dir / "equipment" / "armor" / "Quilted-Fur.md").exists()
    assert (out_dir / "equipment" / "armor" / "Chain-Mail.md").exists()
    assert (out_dir / "equipment" / "melee-weapons" / "Long-Sword.md").exists()
    assert (out_dir / "equipment" / "melee-weapons" / "Knife.md").exists()
    assert (out_dir / "equipment" / "missile-weapons" / "Knife.md").exists()
    assert (out_dir / "equipment" / "missile-weapons" / "Long-Bow.md").exists()

    assert (out_dir / "armor.base").exists()
    assert (out_dir / "melee-weapons.base").exists()
    assert (out_dir / "missile-weapons.base").exists()


def test_extract_equipment_from_core_rules():
    assert CORE_RULES_PATH.exists()
    armor, melee, missile = extract_equipment(CORE_RULES_PATH)

    assert len(armor) == 6
    assert len(melee) == 28
    assert len(missile) == 7

    # Every extracted item should have a combined prose description
    for item in [*armor, *melee, *missile]:
        assert item.body.strip(), f"Missing description for {item.category}: {item.name}"

    armor_by_name = {a.name: a for a in armor}
    melee_by_name = {w.name: w for w in melee}
    missile_by_name = {w.name: w for w in missile}

    # Spot-check Armor
    assert armor_by_name["Quilted/Fur"].full_prot is None
    assert armor_by_name["Heavy Leather"].full_prot is None
    assert armor_by_name["Metal Reinforced Leather"].aliases == [
        "Metal Reinforced Leather",
        "Metal Reinf Leather",
    ]
    assert "reinforcements" in armor_by_name["Metal Reinforced Leather"].body
    assert armor_by_name["Metal Scale"].cost == "Standard"  # 'Std' without period normalized
    assert "overlapping metal plates" in armor_by_name["Metal Scale"].body
    assert armor_by_name["Chain Mail"].full_prot == 9
    assert armor_by_name["Chain Mail"].full_load == 6
    assert armor_by_name["Chain Mail"].cost == "Expensive"

    # Spot-check Melee Weapons
    assert melee_by_name["Dodge"].atk is None
    assert melee_by_name["Bludgeon"].footnote == "Any improvised bashing weapon such as a rock or hand tool"
    assert melee_by_name["Mace"].footnote == "Includes spiked clubs, military hammers, and other bashing weapons"
    assert melee_by_name["Long Spear"].footnote == "Includes the lance, if used dismounted."
    assert melee_by_name["Long Sword"].ability == "Single Weapon"
    assert melee_by_name["Long Sword"].dam == 6
    assert melee_by_name["Buckler Shield"].aliases == ["Buckler Shield", "Buckler", "Shield, Buckler"]
    assert melee_by_name["Knife"].strength == -6

    # Spot-check Missile Weapons
    assert missile_by_name["Knife"].ability == "Thrown Weapon"
    assert missile_by_name["Knife"].strength == -2
    assert missile_by_name["Knife"].range == 5
    assert "6 inches or lesser length" in missile_by_name["Knife"].body
    assert missile_by_name["Sling"].two_handed is True
    assert missile_by_name["Long Bow"].two_handed is True
    assert missile_by_name["Short Bow"].two_handed is True
    assert missile_by_name["Javelin"].two_handed is False
    assert missile_by_name["Throwing Axe"].ability == "Thrown Weapon"
    assert missile_by_name["Long Bow"].ability == "Bows"
    assert missile_by_name["Long Bow"].init == -2
    assert missile_by_name["Long Bow"].range == 30


def test_extract_equipment_rewrites_local_links_in_descriptions_and_footnotes(tmp_path: Path):
    text = """# Chapter 11: Obstacles

### Armor

#### Materials

Chain mail offers flexible metal protection (see [page 401](#page-401)).

#### Armor Table

| Material | Partial Prot | Load | Full Prot | Load | Cost |
| --- | --- | --- | --- | --- | --- |
| Chain Mail | 6 | 4 | 9 | 6 | Exp. |

### Melee Weapon Statistics

| | Ability | Init | Atk | Dfn | Dam | Str | Load | Cost |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Club* | Brawl | +1 | +2 | +1 | +3 | –1 | 1 | Inexp. |

\\* See [page 402](#page-402) for improvised weapons.

### Missile Weapon Statistics

| Weapon | Ability | Init | Atk | Def | Dam | Range | Str | Load | Cost |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Bow, Long* | Bow | –2 | +4 | 0 | +8 | 30 | +2 | 2 | Exp. |

\\* Requires two free hands (see [page 403](#page-403)).

### Weapon Descriptions

#### Brawling Weapons

**Club:** Simple wooden club (see [*City & Guild*, page 65](<Ars Magica 5e - City & Guild.md#page-65>)).

#### Missile Weapons

**Bow, Long:** English longbow.

## Encumbrance
"""
    doc_path = tmp_path / "Core Rules.md"
    doc_path.write_text(text, encoding="utf-8")

    armor, melee, missile = extract_equipment(doc_path)
    assert "[[sources/Core Rules#page-401|page 401]]" in armor[0].body
    assert "[[sources/Core Rules#page-402|page 402]]" in melee[0].footnote
    assert (
        "[[sources/Ars Magica 5e - City & Guild#page-65|*City & Guild*, page 65]]"
        in melee[0].body
    )
    assert missile[0].two_handed is True
    assert "[[sources/Core Rules#page-403|page 403]]" in missile[0].footnote


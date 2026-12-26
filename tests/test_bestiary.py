# SPDX-License-Identifier: MIT
"""Unit and integration tests for Chapter 13 Bestiary extraction and export."""

import re
from pathlib import Path

import pytest

from obsidian_ars_magica.bestiary import (
    export_bestiary,
    extract_bestiary,
    format_creature_frontmatter,
    format_creature_markdown,
    format_natural_weapon_frontmatter,
    format_natural_weapon_markdown,
    normalize_creature_name,
    parse_bestiary,
)
from obsidian_ars_magica.bulk import export_all
from obsidian_ars_magica.models import CreatureEntry, NaturalWeaponEntry

CORE_RULES_PATH = Path(
    "Ars-Magica-Open-License/reviewed/Ars Magica - Definitive Edition (Core Rules).md"
)


def test_normalize_creature_name():
    assert normalize_creature_name("Adder (Viperis)") == ("Adder", "Viperis", [])
    assert normalize_creature_name("Boar, Wild (Aper)") == ("Wild Boar", "Aper", ["Boar, Wild"])
    assert normalize_creature_name("Horse, Courser (Equus)") == (
        "Courser Horse",
        "Equus",
        ["Horse, Courser", "Courser"],
    )
    assert normalize_creature_name("Horse, Destrier (Equus)") == (
        "Destrier Horse",
        "Equus",
        ["Horse, Destrier", "Destrier"],
    )
    assert normalize_creature_name("An Earth Elemental") == ("Earth Elemental", None, [])
    assert normalize_creature_name("A Water Elemental") == ("Water Elemental", None, [])
    assert normalize_creature_name("An Air Elemental") == ("Air Elemental", None, [])
    assert normalize_creature_name("A Fire Elemental") == ("Fire Elemental", None, [])
    assert normalize_creature_name("A Typical Giant") == ("Typical Giant", None, ["Giant"])
    assert normalize_creature_name("A Magical Wolf") == ("Magical Wolf", None, [])
    assert normalize_creature_name("The Buran of Yenghissar") == (
        "Buran of Yenghissar",
        None,
        [],
    )
    assert normalize_creature_name("Revenant, Corpse-Like Form") == (
        "Corpse-Like Revenant",
        None,
        ["Revenant, Corpse-Like Form"],
    )
    assert normalize_creature_name("Revenant, Skeletal Form") == (
        "Skeletal Revenant",
        None,
        ["Revenant, Skeletal Form"],
    )
    assert normalize_creature_name("Dietrich Von Bern") == ("Dietrich von Bern", None, [])
    assert normalize_creature_name("Two-headed Hound") == ("Two-Headed Hound", None, [])
    assert normalize_creature_name("Jumayl, A Jinni Guide") == (
        "Jumayl, a Jinni Guide",
        None,
        ["Jumayl"],
    )
    assert normalize_creature_name("Stellatus, the Dragon") == (
        "Stellatus, the Dragon",
        None,
        ["Stellatus"],
    )


def test_natural_weapon_model_and_formatting():
    entry = NaturalWeaponEntry(
        name="Claws",
        raw_name="Claw",
        ability="Brawl",
        init=-1,
        atk=2,
        dfn=3,
        dam=2,
        extra_aliases=["Talons", "Bony Claws"],
        body="Natural slashing attack using the Brawl Ability.",
    )
    assert entry.filename == "Claws.md"
    assert entry.ability_link == "[[Brawl]]"
    assert entry.aliases == ["Claws", "Claw", "Talons", "Bony Claws"]
    assert entry.tags == ["equipment", "natural-weapon", "brawl"]

    fm = format_natural_weapon_frontmatter(entry)
    assert 'name: "Claws"' in fm
    assert 'category: "Natural Weapon"' in fm
    assert 'ability: "Brawl"' in fm
    assert "init: -1" in fm
    assert "atk: 2" in fm
    assert "dfn: 3" in fm
    assert "dam: 2" in fm

    md = format_natural_weapon_markdown(entry)
    assert "# Claws" in md
    assert "> [!metadata] **Natural Weapon** | **Ability:** [[Brawl]]" in md
    assert "> - **Init:** -1 | **Atk:** +2 | **Dfn:** +3 | **Dam:** +2" in md
    assert "Natural slashing attack" in md


def test_creature_model_and_formatting():
    entry = CreatureEntry(
        name="Wild Boar",
        raw_name="Boar, Wild (Aper)",
        realm="Mundane",
        might=None,
        might_form=None,
        size=0,
        soak=7,
        raw_soak="+7",
        confidence="1 (3)",
        creature_group="Beast",
        latin_name="Aper",
        equipment=["[[Tusks]]"],
        extra_aliases=["Boar, Wild"],
        body="**Characteristics:** Cun +1\n\n**Combat:**\n- [[Tusks]]: Init +1",
    )
    assert entry.filename == "Wild-Boar.md"
    assert entry.aliases == ["Wild Boar", "Boar, Wild (Aper)", "Aper", "Boar, Wild"]
    assert entry.tags == ["creature", "bestiary", "mundane", "beast"]

    fm = format_creature_frontmatter(entry)
    assert 'name: "Wild Boar"' in fm
    assert 'category: "Creature"' in fm
    assert 'realm: "Mundane"' in fm
    assert "might:" in fm
    assert "size: 0" in fm
    assert "soak: 7" in fm
    assert 'latin_name: "Aper"' in fm
    assert '  - "[[Tusks]]"' in fm

    md = format_creature_markdown(entry)
    assert "# Wild Boar" in md
    assert "> [!metadata] **Mundane Beast**" in md
    assert "> - **Size:** 0 | **Soak:** +7 | **Confidence:** 1 (3)" in md
    assert "> - **Equipment:** [[Tusks]]" in md


SYNTHETIC_BESTIARY = """# Chapter 13: Bestiary

## Mundane Beasts

### Bear (Ursus)

Characteristics: Cun +1, Per 0, Pre 0, Com –5, Str +6, Sta +4, Dex +2, Qik 0

Size: +2

Confidence Score: 1 (3)

Qualities: Grapple, Large Claws

Combat:
- Claws: Init 0, Attack +13, Defense +9, Damage +10
- Teeth: Init 0, Attack +11, Defense +7, Damage +7
- Grapple: Init 0, Attack +7, Defense +5, Damage n/a

Soak: +10

Natural Weapons:
- Large Claws: Init 0, Atk +5, Def +3, Dam +4;<br>
- Teeth: Init 0, Atk +3, Def +1, Dam +1.

<!-- p. 430 --><a id="page-430"></a>

Appearance: A large bear.

## Creating Mundane Beasts

### 5. Qualities

**Constriction:** the creature has a long sinuous body, and a constriction attack has the following weapon statistics: Init 0, Atk +3, Dfn 0, Dam n/a.

### 7. Putting It All Together

> ### Natural Weapons Table
>
> | Attack | Init | Atk | Dfn | Dam |
> | --- | --- | --- | --- | --- |
> | Grapple | 0 | 0 | 0 | n/a |
> | Dodge | 0 | n/a | 0 | n/a |
> | Teeth | 0 | +3 | +1 | +1 |
> | Claw | –1 | +2 | +3 | +2 |
> | Large Claws | 0 | +5 | +3 | +4 |

## Creatures of Magic

### Daimons

#### Honos

Magic Might: 30 (Corpus)

Characteristics: Int 0, Per +1, Pre +2, Com +1, Str +3, Sta +5, Dex +4, Qik +4

Size: 0

Combat:
- Long Spear: Init +7, Attack+14, Defense +12, Damage +10

Soak: +14 (silver cuirass)

Vis: Leaves 6 pawns of Corpus in his armor when banished.

### Earth Elementals

Intro text about earth elementals.

> #### Earth Elemental Sample Powers
>
> All earth elementals have the following power:
>
> *Crush*, 0 points, Init equal to (Qik–2), Terram<br>
> R: Touch, D: Sun, T: Ind<br>
> The elemental clubs at an opponent with its heavy limbs.<br>
> Re(Pe)Te 30 (Base 3, +1 Touch, +2 Sun)
>
> Some earth elementals have the following powers.
>
> *The Red Touch*, 1 point, Init equal to (Qik + 5), Terram<br>
> R: Touch, D: Mom, T: Ind<br>
> The touch of the elemental can rust metal.<br>
> PeTe 10 (Base 3, +1 Touch, +2 affect metal)

#### An Earth Elemental

Magic Might: 15 (Terram)

Characteristics: Cun 0, Per +1, Pre –2, Com –4, Str +3, Sta +6, Dex +2, Qik 0

Combat:
- Bludgeon\\*: Init +3, Attack +11, Defense +7, Damage +9

Soak: +9

Powers:

*Crush*, 0 points, Init –2, Terram:<br>
see insert for details

Vis: 3 pawns of Terram, in body

### A Typical Giant

Magic Might: 12 (Corpus)

Characteristics: Int –3, Per +1, Pre 0, Com –3, Str +12, Sta +3, Dex +2, Qik –2

Size: +5

Combat:
- Cudgel: Init –2, Attack +12, Defense +5, Damage +19<br>
- Stone: Init –3, Attack +7, Defense +2, Damage +14

Soak: +9

Equipment: Cudgel, Partial Fur Armor

#### Story Seed: A Cavernous Cage

A giant named Morag lives in the mountains.

## Creatures of Faerie

### Południca

Faerie Might: 10 (Auram)

Characteristics: Int +1, Per 0, Pre +3/–3, Com 0, Str 0, Sta 0, Dex 0, Qik 0

Size: 0

Combat:
- Scythe: Init +1, Attack +6, Defense +4, Damage +5

Soak: +0

## Infernal Creatures

### Bordelon, a Personal Tormentor

Infernal Might: 15 (Corpus)

Characteristics: Int +2, Per +1, Pre 0, Com +2, Str –1, Sta 0, Dex +3, Qik +4

Size: 0

Combat:
- Switch: Init +6, Attack +11, Defense +10, Damage +4

Soak: +2

## Creatures of the Divine

### Seferiel

Divine Might: 50 (Corpus)

Characteristics: Int +3, Per +2, Pre +5, Com +4, Str +6, Sta +5, Dex +4, Qik +6

Size: +1

Combat:
- Flaming Greatsword: Init +18, Attack +21, Defense +18, Damage +25

Soak: +20

Equipment: Shining white robes, flaming greatsword

---

# Chapter 14: Mythic Europe
"""


def test_parse_bestiary_synthetic():
    creatures, natural_weapons, extra_armor, extra_melee = parse_bestiary(
        SYNTHETIC_BESTIARY, source_label="synthetic"
    )

    assert len(creatures) == 7
    by_name = {c.name: c for c in creatures}

    # Normalized names & realms
    assert set(by_name.keys()) == {
        "Bear",
        "Honos",
        "Earth Elemental",
        "Typical Giant",
        "Południca",
        "Bordelon, a Personal Tormentor",
        "Seferiel",
    }

    # Bear: Large Claws context-aware link, Teeth, Grapple, page anchor stripped
    bear = by_name["Bear"]
    assert bear.realm == "Mundane"
    assert bear.latin_name == "Ursus"
    assert bear.creature_group == "Beast"
    assert bear.equipment == ["[[Large-Claws|Large Claws]]", "[[Teeth]]", "[[Grapple]]"]
    assert "- [[Large-Claws|Claws]]:" in bear.body
    assert "<!-- p." not in bear.body

    # Honos: Daimon group, Long Spear + Silver Cuirass
    honos = by_name["Honos"]
    assert honos.realm == "Magic"
    assert honos.might == 30
    assert honos.might_form == "Corpus"
    assert honos.creature_group == "Daimon"
    assert honos.equipment == ["[[Long-Spear|Long Spear]]", "[[Silver-Cuirass|Silver Cuirass]]"]
    assert "[[Silver-Cuirass|silver cuirass]]" in honos.body

    # Earth Elemental: Elemental Sample Powers inlined + Additional Sample Powers appended
    earth = by_name["Earth Elemental"]
    assert earth.creature_group == "Elemental"
    assert earth.equipment == ["[[Bludgeon]]"]
    assert "see insert for details" not in earth.body
    assert "The elemental clubs at an opponent with its heavy limbs." in earth.body
    assert "## Additional Sample Powers" in earth.body
    assert "*The Red Touch*" in earth.body

    # Typical Giant: Story Seed preserved, Cudgel + Stone + Quilted/Fur linked
    giant = by_name["Typical Giant"]
    assert "#### Story Seed: A Cavernous Cage" in giant.body
    assert giant.equipment == ["[[Cudgel]]", "[[Stone]]", "[[Quilted-Fur|Quilted/Fur]]"]
    assert "[[Quilted-Fur|Partial Fur Armor]]" in giant.body

    # Południca: Scythe linked to Farm Implement
    pol = by_name["Południca"]
    assert pol.realm == "Faerie"
    assert pol.equipment == ["[[Farm-Implement|Farm Implement]]"]
    assert "[[Farm-Implement|Scythe]]" in pol.body

    # Bordelon: Switch linked & extracted as extra melee weapon
    bordelon = by_name["Bordelon, a Personal Tormentor"]
    assert bordelon.realm == "Infernal"
    assert bordelon.equipment == ["[[Switch]]"]

    # Seferiel: Flaming Greatsword linked to Great Sword, trailing '---' stripped
    seferiel = by_name["Seferiel"]
    assert seferiel.realm == "Divine"
    assert seferiel.might == 50
    assert seferiel.equipment == ["[[Great-Sword|Great Sword]]"]
    assert not seferiel.body.endswith("---")

    # Natural weapons (Dodge skipped, Claw normalized to Claws, Constriction included)
    nat_names = [nw.name for nw in natural_weapons]
    assert nat_names == ["Grapple", "Teeth", "Claws", "Large Claws", "Constriction"]
    assert "Dodge" not in nat_names

    # Extra non-natural equipment
    assert [a.name for a in extra_armor] == ["Silver Cuirass"]
    assert extra_armor[0].partial_prot == 9
    assert [w.name for w in extra_melee] == ["Switch"]
    assert extra_melee[0].ability == "Single Weapon"


def test_parse_bestiary_missing_chapter_raises():
    with pytest.raises(ValueError, match="Could not locate '# Chapter 13: Bestiary'"):
        parse_bestiary("# Chapter 12: Realms\n\nNo bestiary here.\n")


def test_export_bestiary_synthetic(tmp_path: Path):
    source_file = tmp_path / "rules.md"
    source_file.write_text(SYNTHETIC_BESTIARY, encoding="utf-8")
    out_dir = tmp_path / "vault"

    counts = export_bestiary(source_file, out_dir)
    assert counts == {
        "creatures": 7,
        "natural_weapons": 5,
        "extra_armor": 1,
        "extra_melee_weapons": 1,
    }

    assert (out_dir / "bestiary" / "Bear.md").exists()
    assert (out_dir / "bestiary" / "Earth-Elemental.md").exists()
    assert (out_dir / "bestiary" / "Typical-Giant.md").exists()
    assert (out_dir / "equipment" / "natural-weapons" / "Claws.md").exists()
    assert (out_dir / "equipment" / "natural-weapons" / "Constriction.md").exists()
    assert (out_dir / "equipment" / "armor" / "Silver-Cuirass.md").exists()
    assert (out_dir / "equipment" / "melee-weapons" / "Switch.md").exists()
    assert (out_dir / "bestiary.base").exists()
    assert (out_dir / "natural-weapons.base").exists()


def test_extract_bestiary_from_core_rules():
    assert CORE_RULES_PATH.exists()
    creatures, natural_weapons, extra_armor, extra_melee = extract_bestiary(CORE_RULES_PATH)

    assert len(creatures) == 62
    assert len(natural_weapons) == 11
    assert [a.name for a in extra_armor] == ["Silver Cuirass"]
    assert [w.name for w in extra_melee] == ["Switch"]

    # Check exact realm distribution matching Chapter 13
    realm_counts: dict[str, int] = {}
    for c in creatures:
        realm_counts[c.realm] = realm_counts.get(c.realm, 0) + 1
    assert realm_counts == {
        "Mundane": 12,
        "Magic": 25,
        "Faerie": 10,
        "Infernal": 10,
        "Divine": 5,
    }

    # Check unique filenames across all 62 creatures
    filenames = [c.filename for c in creatures]
    assert len(filenames) == len(set(filenames))

    by_name = {c.name: c for c in creatures}

    # Spot-check normalized creature titles and metadata
    assert "Wild Boar" in by_name
    assert "Courser Horse" in by_name
    assert "Destrier Horse" in by_name
    assert "Corpse-Like Revenant" in by_name
    assert "Skeletal Revenant" in by_name
    assert "Dietrich von Bern" in by_name
    assert "Two-Headed Hound" in by_name
    assert "Jumayl, a Jinni Guide" in by_name
    assert "Buran of Yenghissar" in by_name
    assert "Typical Giant" in by_name
    assert "Magical Wolf" in by_name

    # Spot-check natural weapon overrides & equipment links
    assert by_name["Bear"].equipment == ["[[Large-Claws|Large Claws]]", "[[Teeth]]", "[[Grapple]]"]
    assert by_name["Lion"].equipment == ["[[Large-Claws|Large Claws]]", "[[Large-Teeth|Large Teeth]]"]
    assert by_name["Bull"].equipment == ["[[Large-Horns-Antlers|Large Horns/Antlers]]"]
    assert by_name["Courser Horse"].equipment == ["[[Hooves]]"]
    assert by_name["Destrier Horse"].equipment == ["[[Hooves]]"]
    assert by_name["Falcon"].equipment == ["[[Claws]]", "[[Teeth]]"]
    assert by_name["Sir Giles, a Ghostly Knight"].equipment == [
        "[[Lance]]",
        "[[Heater-Shield|Heater Shield]]",
        "[[Long-Sword|Long Sword]]",
        "[[Chain-Mail|Chain Mail]]",
    ]
    assert by_name["Dietrich von Bern"].equipment == [
        "[[Great-Sword|Great Sword]]",
        "[[Chain-Mail|Chain Mail]]",
    ]
    assert by_name["Baghl, an Earth Jinni"].equipment == ["[[Warhammer]]"]
    assert by_name["Południca"].equipment == ["[[Farm-Implement|Farm Implement]]"]
    assert by_name["Zwergenstimme"].equipment == ["[[Stone]]"]
    assert by_name["Pukis, Dragon of the Hearth"].equipment == [
        "[[Teeth]]",
        "[[Lashing-Tail|Lashing Tail]]",
    ]
    assert by_name["Faerie Knight"].equipment == [
        "[[Gauntlet]]",
        "[[Long-Sword|Long Sword]]",
        "[[Heater-Shield|Heater Shield]]",
        "[[Mace]]",
        "[[Lance]]",
        "[[Metal-Scale|Metal Scale]]",
    ]
    assert by_name["Valkyrie"].equipment == ["[[Axe]]", "[[Round-Shield|Round Shield]]"]
    assert by_name["Jumayl, a Jinni Guide"].equipment == [
        "[[Long-Sword|Long Sword]]",
        "[[Leather-Scale|Leather Scale]]",
    ]
    assert by_name["Baal-Peor, Lord of Filth"].equipment == ["[[Claws]]"]
    assert by_name["Bordelon, a Personal Tormentor"].equipment == ["[[Switch]]"]
    assert by_name["Honos"].equipment == [
        "[[Long-Spear|Long Spear]]",
        "[[Silver-Cuirass|Silver Cuirass]]",
    ]

    # Non-equipment powers must NOT be mislinked as equipment
    assert by_name["Air Elemental"].equipment == []
    assert by_name["Fire Elemental"].equipment == []
    assert by_name["Gydryty-kom the Giant"].equipment == []

    # All 4 sample elementals must have inlined sample powers and no 'see insert' placeholders left
    for elem_name, extra_power in [
        ("Earth Elemental", "*The Red Touch*"),
        ("Water Elemental", "*Sight of the River*"),
        ("Air Elemental", "*Dissolution*"),
        ("Fire Elemental", "*Heat of the Searing Forge*"),
    ]:
        elem = by_name[elem_name]
        assert "see insert" not in elem.body.lower(), f"Unresolved insert in {elem_name}"
        assert extra_power in elem.body, f"Missing {extra_power} in {elem_name}"


def test_all_bestiary_wikilinks_resolve_in_full_vault(tmp_path: Path):
    """End-to-end check: every [[wikilink]] in Bestiary/equipment notes resolves to an exported note or reviewed source book."""
    assert CORE_RULES_PATH.exists()
    export_all(CORE_RULES_PATH, tmp_path)

    exported_stems = {p.stem for p in tmp_path.rglob("*.md")}
    reviewed_stems = {p.stem for p in CORE_RULES_PATH.parent.glob("*.md")}
    link_re = re.compile(r"\[\[([^\]|#]+)")

    checked_dirs = [
        tmp_path / "bestiary",
        tmp_path / "equipment" / "natural-weapons",
        tmp_path / "equipment" / "armor",
        tmp_path / "equipment" / "melee-weapons",
    ]

    unresolved: list[tuple[str, str]] = []
    source_link_count = 0
    for folder in checked_dirs:
        for md_file in folder.glob("*.md"):
            text = md_file.read_text(encoding="utf-8")
            for target in link_re.findall(text):
                if target.startswith("sources/"):
                    source_link_count += 1
                    book_stem = target.removeprefix("sources/")
                    if book_stem not in reviewed_stems:
                        unresolved.append((md_file.name, target))
                elif target not in exported_stems:
                    unresolved.append((md_file.name, target))

    assert source_link_count > 0
    assert unresolved == [], f"Unresolved wikilinks found: {unresolved}"


def test_extract_bestiary_rewrites_local_links_in_creatures_and_natural_weapons(tmp_path: Path):
    text = """# Chapter 13: Bestiary

## Creatures of Magic

### Chnoubis the Serpent

Magic Might: 30 (Mentem)

Characteristics: Cun +2, Per +2, Pre 0, Com +1, Str +3, Sta +3, Dex +1, Qik +1

Size: +1

Powers:
- Augury: Uses Divination & Augury (see [*The Mysteries Revised Edition*, page 58](<Ars Magica 5e - The Mysteries (Revised).md#chapter-seven-divination--augury>)).

Equipment: Strikes as a bludgeon (see [page 400](#page-400)).

Soak: +5

## Creating Mundane Beasts

### 7. Putting It All Together

**Constriction:** Based on grappling ([page 398](#page-398)), Init 0, Atk +3, Dfn 0, Dam n/a. Victim suffers deprivation ([page 407](#page-407)).

# Chapter 14: Mythic Europe
"""
    doc_path = tmp_path / "Core Rules.md"
    doc_path.write_text(text, encoding="utf-8")

    creatures, natural_weapons, _, _ = extract_bestiary(doc_path)
    assert len(creatures) == 1
    body = creatures[0].body
    assert "[[Bludgeon|bludgeon]]" in body
    assert "[[sources/Core Rules#page-400|page 400]]" in body
    assert (
        "[[sources/Ars Magica 5e - The Mysteries (Revised)#chapter-seven-divination--augury|*The Mysteries Revised Edition*, page 58]]"
        in body
    )

    constriction = next(w for w in natural_weapons if w.name == "Constriction")
    assert "[[sources/Core Rules#page-398|page 398]]" in constriction.body
    assert "[[sources/Core Rules#page-407|page 407]]" in constriction.body


# SPDX-License-Identifier: MIT
"""Unit and integration tests for 5e supplement equipment and weapon abilities."""

import re
from pathlib import Path

from obsidian_ars_magica.abilities import extract_abilities
from obsidian_ars_magica.bestiary import extract_bestiary
from obsidian_ars_magica.bulk import export_all
from obsidian_ars_magica.equipment import (
    extract_equipment,
    format_armor_markdown,
    format_melee_weapon_markdown,
    format_missile_weapon_markdown,
)
from obsidian_ars_magica.models import ArmorEntry, MeleeWeaponEntry, MissileWeaponEntry
from obsidian_ars_magica.supplement_equipment import (
    ANCIENT_MAGIC_FILE,
    LORDS_OF_MEN_FILE,
    RIVAL_MAGIC_FILE,
    SUNDERED_EAGLE_FILE,
    extract_supplement_equipment,
    extract_supplement_weapon_abilities,
)

REVIEWED_DIR = Path("Ars-Magica-Open-License/reviewed")
CORE_RULES_PATH = REVIEWED_DIR / "Ars Magica - Definitive Edition (Core Rules).md"


def test_supplement_equipment_synthetic_precedence_and_parsing(tmp_path: Path):
    """Lords of Men overrides earlier supplements; DE overrides everything."""
    lom_text = """# Supplement: Arms & Armor

### Melee Weapon Table

| Item | Ability | Init | Atk | Dfn | Dam | Str | Load | Cost | Avail | Types | Damage Levels | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Sword, Long | Single | 2 | 4 | 1 | 6 | 0 | 1 | Exp. | All | S,P | 2 | |
| Dueling Stick, Short | Single | 2 | 4 | 1 | 2 | –2 | 1 | Inexp. | Ancient | C | 2 | |
| Halberd*** | Great | 2 | 4 | 1 | 10 | 1 | 2 | Std. | Late | S, P | 2 | |

*** A halberd may be used to unseat a rider.

### Missile Weapon Table

| Item | Ability | Init | Atk | Dfn | Dam | Range | Str | Load | Cost | Avail | Types | Damage Levels | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Bow | Bow | –1 | 3 | 0 | 6 | 15 | –1 | 1 | Std. | All | P | 2 | |
| Rock, sharpened | Thrown | 0 | 0 | 1 | 3 | 5 | –1 | 1 | Inexp. | Ancient | C, S | 1 | |
| Bow, Composite | Bow | –2 | 4 | 0 | 7 | 30 | 2 | 2 | Exp. | All | P | 2 | |
| Crossbow | Crossbow | 5 | 5 | 0 | 8* | 25 | 1 | 2 | Exp. | High | P | 2 | Replaces *Covenants* page 18 |

### Using Crossbows

Crossbows are easy to use. The usual three extra botch dice for untrained Ability use do not apply.

### Melee Weapon Descriptions

**Halberd:** Similar to a pole axe with a steel spike.

**Sword, Bastard:** If used two-handed, treat it as a great sword.

### Missile Weapon Descriptions

**Crossbow:** Spanned with a belt hook in three rounds.

#### Inexpensive Materials

- Boiled leather is very tough, but stiff.

#### Expensive Materials

- Plate armor is made of solid pieces of metal.

#### Body Armors

| | Cuirass/Jerkin | | Haubergeon | | Hauberk | | Full* | |
|---|---|---|---|---|---|---|---|---|
| Armor | Prot | Load | Prot | Load | Prot | Load | Prot | Load |
| Mail | +3 | 1.5 | +4 | 2 | +5 | 2.5 | +7 | 3.5 |
| Boiled Leather | +2 | 3 | n/a | n/a | n/a | n/a | +3 | 4.5 |
| Plate | +3 | 3 | n/a | n/a | n/a | n/a | +12 | 6 |

#### Surcoats and Greaves

| Surcoat and Greaves | Prot | Load | Cost |
|---|---|---|---|
| Gambeson | +1 | 1.5 | Inexpensive |

#### Helmets

| Helmet | Prot | Load | Perception Penalty | Cost |
|---|---|---|---|---|
| Bascinet | +2 | 1 | –1 | Expensive (late medieval only) |

### Glossary of Armor Terms

**Bascinet:** A late medieval helmet.

**Gambeson:** A padded garment.
"""
    am_text = """> ### Mongolian Bows
>
> | Weapon | Ability | Init | Atk | Def | Dam | Range | Str | Load | Cost |
> |---|---|---|---|---|---|---|---|---|---|
> | Bow, Composite* | Bow | –2 | +4 | 0 | +7 | 30 | –1 | 2 | Exp. |
> | Arrow, Armor-piercing** | Bow | –1 | –1 | 0 | +2 | –15 | +1 | 0 | Exp. |
> | Arrow, Blunt** | Bow | –1 | –1 | 0 | +2*** | 0 | 0 | 0 | Exp. |

#### Guan Melee Weapons

| Name | Ability | Init | Atk | Def | Dam | Str | Load | Cost |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Dueling Stick, Short | Single | +2 | +4 | +1 | +2 | –2 | 1 | Inexp. |
| Tabona (obsidian knife) | Brawl | 0 | +1 | 0 | +1 | –6 | 0 | Inexp. |

#### Guan Missile Weapons

| Name | Ability | Init | Atk | Def | Dam | Range | Str | Load | Cost |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Rock (sharpened) | Thrown | 0 | +1 | 0 | +3 | 5 | –1 | 1 | Inexp. |
| Javelin (stone-headed) | Thrown | 0 | +2 | 0 | +3 | 10 | 0 | 1 | Inexp. |
"""
    (tmp_path / LORDS_OF_MEN_FILE).write_text(lom_text, encoding="utf-8")
    (tmp_path / ANCIENT_MAGIC_FILE).write_text(am_text, encoding="utf-8")

    de_armor = [ArmorEntry(name="Chain Mail", full_prot=9, full_load=6, cost="Expensive")]
    de_melee = [MeleeWeaponEntry(name="Long Sword", ability="Single Weapon", dam=6)]
    de_missile = [MissileWeaponEntry(name="Short Bow", ability="Bows", range=15, load=1)]

    armor, melee, missile, natural = extract_supplement_equipment(
        tmp_path,
        de_armor=de_armor,
        de_melee=de_melee,
        de_missile=de_missile,
    )
    abilities = extract_supplement_weapon_abilities(tmp_path)

    # DE conflicts skipped
    assert "Chain Mail" not in [a.name for a in armor]
    assert "Mail" not in [a.name for a in armor]
    assert "Long Sword" not in [w.name for w in melee]
    assert "Short Bow" not in [w.name for w in missile]
    assert "Bow" not in [w.name for w in missile]

    # Lords of Men armor + fractional loads + cost annotation stripped cleanly
    armor_by_name = {a.name: a for a in armor}
    assert armor_by_name["Boiled Leather"].full_load == 4.5
    assert armor_by_name["Gambeson"].armor_type == "Surcoat/Greaves"
    assert armor_by_name["Gambeson"].partial_load == 1.5
    assert armor_by_name["Bascinet"].armor_type == "Helmet"
    assert armor_by_name["Bascinet"].perception_penalty == -1
    assert armor_by_name["Bascinet"].cost == "Expensive"
    assert "late medieval only" in armor_by_name["Bascinet"].body

    # Lords of Men melee + prose Bastard Sword; Short Dueling Stick deduplicated
    melee_names = [w.name for w in melee]
    assert melee_names.count("Short Dueling Stick") == 1
    assert "Halberd" in melee_names
    assert "Bastard Sword" in melee_names
    assert "Tabona" in melee_names

    # Lords of Men wins over Ancient Magic with discrepancy notes
    missile_by_name = {w.name: w for w in missile}
    assert missile_by_name["Composite Bow"].strength == 2
    assert "Strength -1" in missile_by_name["Composite Bow"].body
    assert missile_by_name["Sharpened Rock"].atk == 0
    assert missile_by_name["Sharpened Rock"].dfn == 1
    assert "Atk +1, Dfn +0" in missile_by_name["Sharpened Rock"].body
    assert missile_by_name["Crossbow"].ability_link == "[[abilities/Crossbow|Crossbow]]"

    # Arrows marked as ammunition
    assert missile_by_name["Armor-Piercing Arrow"].is_ammunition is True
    assert "ammunition" in missile_by_name["Armor-Piercing Arrow"].tags
    assert "non-lethal" in missile_by_name["Blunt Arrow"].footnote.lower()

    # Crossbow Martial Ability extracted
    assert [a.name for a in abilities] == ["Crossbow"]
    assert abilities[0].ability_type == "Martial"
    assert abilities[0].source == "Lords of Men"
    assert natural == []


def test_supplement_equipment_rival_magic_and_sundered_eagle_synthetic(tmp_path: Path):
    rm_text = """> ### Amazon Armor & Weapons
>
> | Armor Material | Prot | Load | Cost |
> | --- | --- | --- | --- |
> | Amazon Armor | 4 | 4 | Std. |
>
> | Weapon | Ability | Init | Atk | Def | Dam | Range | Str | Load | Cost |
> | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
> | Labrys | Single | +1 | +4 | +0 | +6 | n/a | 0 | 1 | Std. |
> | Scythian Bow | Bow | –1 | +3 | 0 | +6 | 15 | –1 | 2 | Std. |

> **Claws:** The character has huge talons that she can use in combat. These are Brawl weapons that have the following statistics: Init +0, Atk +4, Dfn +3, Dam +4
"""
    se_text = """### Greek Fire

Greek Fire is delivered through hand-held siphons operated by specialist troops called *naffatun*.

A hand-held siphon is operated using the Profession: Naffatun Ability instead of a Martial Ability. The siphon is a missile weapon with the following weapon statistics: Init –2, Attack +4, Defense 0, Damage +10, Range 5 paces, Minimum Strength +2, Load 3, Cost Expensive. Shields do not defend in the usual way.
"""
    (tmp_path / RIVAL_MAGIC_FILE).write_text(rm_text, encoding="utf-8")
    (tmp_path / SUNDERED_EAGLE_FILE).write_text(se_text, encoding="utf-8")

    armor, melee, missile, natural = extract_supplement_equipment(tmp_path)
    abilities = extract_supplement_weapon_abilities(tmp_path)

    assert [a.name for a in armor] == ["Amazon Armor"]
    assert [w.name for w in melee] == ["Labrys"]
    missile_by_name = {w.name: w for w in missile}
    assert missile_by_name["Scythian Bow"].load == 2
    siphon = missile_by_name["Greek Fire Hand-Held Siphon"]
    assert siphon.ability == "Profession: Naffatun"
    assert siphon.ability_link == "[[Profession-Naffatun|Profession: Naffatun]]"
    assert siphon.dam == 10
    assert siphon.range == 5
    assert [n.name for n in natural] == ["Etin-Mod Claws"]
    assert [a.name for a in abilities] == ["Profession: Naffatun"]
    assert abilities[0].ability_type == "General"


def test_animal_only_armor_formatting():
    barding = ArmorEntry(
        name="Metal Scale Barding",
        raw_name="Metal scale barding",
        armor_type="Barding",
        full_prot=7,
        animal_only=True,
        source="Magi of Hermes",
        body="Full metal scale horse armor.",
    )
    assert "barding" in barding.tags
    assert "animal-only" in barding.tags
    md = format_armor_markdown(barding)
    assert "animal_only: true" in md
    assert 'armor_type: "Barding"' in md
    assert 'source: "Magi of Hermes"' in md
    assert "**Animal Only**" in md
    assert "**Source:** Magi of Hermes" in md


def test_weapon_formatting_optional_metadata():
    halberd = MeleeWeaponEntry(
        name="Halberd",
        ability="Great Weapon",
        init=2,
        atk=4,
        dfn=1,
        dam=10,
        strength=1,
        load=2,
        cost="Standard",
        source="Lords of Men",
        availability="Late",
        damage_types=["Slashing", "Piercing"],
        damage_levels=2,
    )
    md = format_melee_weapon_markdown(halberd)
    assert 'source: "Lords of Men"' in md
    assert 'availability: "Late"' in md
    assert 'damage_types:\n  - "Slashing"\n  - "Piercing"' in md
    assert "damage_levels: 2" in md
    assert "**Source:** Lords of Men" in md

    arrow = MissileWeaponEntry(
        name="Blunt Arrow",
        ability="Bows",
        init=-1,
        atk=-1,
        dfn=0,
        dam=2,
        range=0,
        strength=0,
        load=0,
        cost="Expensive",
        is_ammunition=True,
        source="Magic - Ancient Magic",
    )
    amd = format_missile_weapon_markdown(arrow)
    assert "is_ammunition: true" in amd
    assert "ammunition" in arrow.tags
    assert "**Ammunition**" in amd


def test_extract_supplements_from_reviewed_corpus_and_resolve_all_links(tmp_path: Path):
    """Full end-to-end verification against Ars-Magica-Open-License/reviewed/."""
    assert CORE_RULES_PATH.exists()

    de_armor, de_melee, de_missile = extract_equipment(CORE_RULES_PATH)
    de_abilities = extract_abilities(CORE_RULES_PATH)
    _, de_natural, de_extra_armor, de_extra_melee = extract_bestiary(CORE_RULES_PATH)

    supp_armor, supp_melee, supp_missile, supp_natural = extract_supplement_equipment(
        REVIEWED_DIR,
        de_armor=de_armor,
        de_melee=de_melee,
        de_missile=de_missile,
        de_natural=de_natural,
    )
    supp_abilities = extract_supplement_weapon_abilities(
        REVIEWED_DIR, de_abilities=de_abilities
    )

    assert len(supp_armor) == 16
    assert len(supp_melee) == 17
    assert len(supp_missile) == 15
    assert len(supp_natural) == 11
    assert [a.name for a in supp_abilities] == ["Crossbow", "Profession: Naffatun"]

    # Combined counts including DE + Bestiary
    assert len(de_armor) + len(de_extra_armor) + len(supp_armor) == 23
    assert len(de_melee) + len(de_extra_melee) + len(supp_melee) == 46
    assert len(de_missile) + len(supp_missile) == 22
    assert len(de_natural) + len(supp_natural) == 22

    # Verify animal_only marking on barding only
    animal_items = [a.name for a in supp_armor if a.animal_only]
    assert sorted(animal_items) == ["Leather Barding", "Metal Scale Barding"]

    # Full export check
    counts = export_all(CORE_RULES_PATH, tmp_path)
    assert counts["armor"] == 22  # 6 DE + 16 supplement (Silver Cuirass is extra_armor)
    assert counts["extra_armor"] == 1
    assert counts["melee_weapons"] == 45  # 28 DE + 17 supplement (Switch is extra_melee)
    assert counts["extra_melee_weapons"] == 1
    assert counts["missile_weapons"] == 22
    assert counts["natural_weapons"] == 22

    # Verify DE stats win on conflicts
    chain_mail = (tmp_path / "equipment" / "armor" / "Chain-Mail.md").read_text(encoding="utf-8")
    assert "full_prot: 9" in chain_mail
    assert "full_load: 6" in chain_mail
    assert 'source: "Definitive Edition"' in chain_mail

    short_bow = (tmp_path / "equipment" / "missile-weapons" / "Short-Bow.md").read_text(
        encoding="utf-8"
    )
    assert "load: 2" in short_bow
    assert 'source: "Definitive Edition"' in short_bow

    # Verify fractional float YAML is unquoted numeric
    plate_mail = (tmp_path / "equipment" / "armor" / "Plate-and-Mail.md").read_text(
        encoding="utf-8"
    )
    assert "full_prot: 10" in plate_mail
    jambes = (tmp_path / "equipment" / "armor" / "Plate-and-Mail-Jambes.md").read_text(
        encoding="utf-8"
    )
    assert "partial_load: 0.5\n" in jambes
    gambeson = (tmp_path / "equipment" / "armor" / "Gambeson.md").read_text(encoding="utf-8")
    assert "partial_load: 1.5\n" in gambeson

    # Verify weapon -> supplement ability links
    assert (tmp_path / "abilities" / "Crossbow.md").exists()
    assert (tmp_path / "abilities" / "Profession-Naffatun.md").exists()
    xbow_note = (tmp_path / "equipment" / "missile-weapons" / "Crossbow.md").read_text(
        encoding="utf-8"
    )
    assert "[[abilities/Crossbow|Crossbow]]" in xbow_note
    siphon_note = (
        tmp_path / "equipment" / "missile-weapons" / "Greek-Fire-Hand-Held-Siphon.md"
    ).read_text(encoding="utf-8")
    assert "[[Profession-Naffatun|Profession: Naffatun]]" in siphon_note

    # Verify zero unresolved [[wikilinks]] across abilities, bestiary, and all equipment notes
    exported_stems = {p.stem for p in tmp_path.rglob("*.md")}
    exported_rel_paths = {
        p.relative_to(tmp_path).with_suffix("").as_posix() for p in tmp_path.rglob("*.md")
    }
    reviewed_stems = {p.stem for p in REVIEWED_DIR.glob("*.md")}
    link_re = re.compile(r"\[\[([^\]|#]+)")

    checked_dirs = [
        tmp_path / "abilities",
        tmp_path / "bestiary",
        tmp_path / "equipment" / "armor",
        tmp_path / "equipment" / "melee-weapons",
        tmp_path / "equipment" / "missile-weapons",
        tmp_path / "equipment" / "natural-weapons",
    ]
    unresolved: list[tuple[str, str]] = []
    for folder in checked_dirs:
        for md_file in folder.glob("*.md"):
            text = md_file.read_text(encoding="utf-8")
            for target in link_re.findall(text):
                if target.startswith("sources/"):
                    if target.removeprefix("sources/") not in reviewed_stems:
                        unresolved.append((md_file.name, target))
                elif "/" in target:
                    if target not in exported_rel_paths:
                        unresolved.append((md_file.name, target))
                elif target not in exported_stems:
                    unresolved.append((md_file.name, target))

    assert unresolved == [], f"Unresolved wikilinks found: {unresolved}"


def test_alicorn_prefers_natural_weapons_line_over_combat_line(tmp_path: Path):
    """Ensure Alicorn extracts base Natural Weapons stats, not pre-totaled Combat stats."""
    ff_text = """#### Unicorn

Combat:
- Hooves: Init +1, Attack +7, Defense +5, Damage +7
- Alicorn: Init +4, Attack +9, Defense +6, Damage +9

Natural Weapons: Alicorn: Init +2, Atk +3, Def +2, Dam +3
"""
    (tmp_path / "Ars Magica 5e - Faith & Flame - The Provencal Tribunal.md").write_text(
        ff_text, encoding="utf-8"
    )
    _, _, _, natural = extract_supplement_equipment(tmp_path)
    assert len(natural) == 1
    alicorn = natural[0]
    assert alicorn.name == "Alicorn"
    assert (alicorn.init, alicorn.atk, alicorn.dfn, alicorn.dam) == (2, 3, 2, 3)


def test_supplement_notes_content_completeness_and_cleanliness():
    """Verify all 61 new supplement notes have complete bodies, no HTML artifacts,
    accurate stats, no unrelated adjacent prose, and clean aliases.
    """
    de_armor, de_melee, de_missile = extract_equipment(CORE_RULES_PATH)
    de_abilities = extract_abilities(CORE_RULES_PATH)
    _, de_natural, _, _ = extract_bestiary(CORE_RULES_PATH)

    supp_armor, supp_melee, supp_missile, supp_natural = extract_supplement_equipment(
        REVIEWED_DIR,
        de_armor=de_armor,
        de_melee=de_melee,
        de_missile=de_missile,
        de_natural=de_natural,
    )
    supp_abilities = extract_supplement_weapon_abilities(
        REVIEWED_DIR, de_abilities=de_abilities
    )

    all_new = [*supp_abilities, *supp_armor, *supp_melee, *supp_missile, *supp_natural]
    assert len(all_new) == 61

    # 1. Non-empty body, no HTML comments/anchors or <br> tags, no case-duplicate aliases
    for entry in all_new:
        assert entry.body.strip(), f"Empty body in {entry.name}"
        assert "<!--" not in entry.body, f"HTML comment in {entry.name}"
        assert "<a id=" not in entry.body, f"HTML anchor in {entry.name}"
        assert "<br" not in entry.body.lower(), f"HTML <br> in {entry.name}"
        lower_aliases = [a.lower() for a in entry.aliases]
        assert len(lower_aliases) == len(set(lower_aliases)), (
            f"Duplicate aliases in {entry.name}: {entry.aliases}"
        )

    # 2. Alicorn base Natural Weapons stats (NOT Unicorn Combat totals +4/+9/+6/+9)
    nat_by_name = {n.name: n for n in supp_natural}
    alicorn = nat_by_name["Alicorn"]
    assert (alicorn.init, alicorn.atk, alicorn.dfn, alicorn.dam) == (2, 3, 2, 3)

    # 3. No cross-note alias collisions between supplement and DE natural weapons
    de_nat_aliases = {a.lower() for n in de_natural for a in n.aliases}
    for n in supp_natural:
        collisions = {a.lower() for a in n.aliases} & de_nat_aliases
        assert not collisions, f"{n.name} aliases collide with DE natural weapons: {collisions}"

    # 4. Profession: Naffatun excludes unrelated Greek Fire history and invented specialties
    ab_by_name = {a.name: a for a in supp_abilities}
    naffatun = ab_by_name["Profession: Naffatun"]
    assert "Kallinikos" not in naffatun.body
    assert "Acre" not in naffatun.body
    assert naffatun.specialties == []
    assert "*Specialties:*" not in naffatun.body

    # 5. Trident has non-empty description citing Guardians of the Forest
    melee_by_name = {w.name: w for w in supp_melee}
    trident = melee_by_name["Trident"]
    assert "Guardians of the Forest" in trident.body

    # 6. Guan weapons have item-specific prose
    assert "Athletics" in melee_by_name["Long Dueling Stick"].body
    assert "obsidian, shells, or pebbles" in melee_by_name["Stone-Studded Mace"].body
    assert "waist" in melee_by_name["Short Dueling Stick"].body
    assert "staff" in melee_by_name["Medium Dueling Stick"].body.lower()
    assert "Canaria" in melee_by_name["Stone-Bladed Battle Axe"].body
    assert "volcanic glass" in melee_by_name["Tabona"].body.lower()

    # 7. Armor component descriptions match exact materials
    armor_by_name = {a.name: a for a in supp_armor}
    assert "plate-and-mail" in armor_by_name["Plate-and-Mail Jambes"].body.lower()
    assert "boiled-leather" in armor_by_name["Boiled-Leather Greaves"].body.lower()
    assert "plate or boiled-leather" not in armor_by_name["Boiled-Leather Greaves"].body.lower()

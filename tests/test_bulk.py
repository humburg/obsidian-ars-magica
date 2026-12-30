# SPDX-License-Identifier: MIT
"""Unit and integration tests for bulk extraction."""

from pathlib import Path

import pytest

from obsidian_ars_magica.bulk import export_all


def test_export_all_aggregates_counts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Verify export_all delegates to all 6 exporters and computes total."""
    source_file = tmp_path / "mock_rules.md"
    source_file.write_text("# Mock rules", encoding="utf-8")
    output_dir = tmp_path / "out"

    calls = []

    def mock_vf(src: Path, out: Path) -> dict[str, int]:
        calls.append(("vf", src, out))
        return {"virtues": 10, "flaws": 5, "sidebars": 2}

    def mock_ab(src: Path, out: Path) -> dict[str, int]:
        calls.append(("ab", src, out))
        return {"abilities": 20, "sidebars": 3}

    def mock_sp(src: Path, out: Path) -> dict[str, int]:
        calls.append(("sp", src, out))
        return {"spells": 30}

    def mock_gl(src: Path, out: Path) -> dict[str, int]:
        calls.append(("gl", src, out))
        return {"guidelines": 40}

    def mock_eq(src: Path, out: Path) -> dict[str, int]:
        calls.append(("eq", src, out))
        return {"armor": 6, "melee_weapons": 28, "missile_weapons": 7}

    def mock_be(src: Path, out: Path) -> dict[str, int]:
        calls.append(("be", src, out))
        return {
            "creatures": 62,
            "natural_weapons": 11,
            "extra_armor": 1,
            "extra_melee_weapons": 1,
        }

    monkeypatch.setattr("obsidian_ars_magica.bulk.export_virtues_and_flaws", mock_vf)
    monkeypatch.setattr("obsidian_ars_magica.bulk.export_abilities", mock_ab)
    monkeypatch.setattr("obsidian_ars_magica.bulk.export_spells", mock_sp)
    monkeypatch.setattr("obsidian_ars_magica.bulk.export_guidelines", mock_gl)
    monkeypatch.setattr("obsidian_ars_magica.bulk.export_equipment", mock_eq)
    monkeypatch.setattr("obsidian_ars_magica.bulk.export_bestiary", mock_be)

    result = export_all(source_file, output_dir)

    assert result == {
        "virtues": 10,
        "flaws": 5,
        "sidebars": 5,
        "abilities": 20,
        "spells": 30,
        "guidelines": 40,
        "armor": 6,
        "melee_weapons": 28,
        "missile_weapons": 7,
        "creatures": 62,
        "natural_weapons": 11,
        "extra_armor": 1,
        "extra_melee_weapons": 1,
        "total": 226,
    }

    assert len(calls) == 6
    assert calls[0] == ("vf", source_file, output_dir)
    assert calls[1] == ("ab", source_file, output_dir)
    assert calls[2] == ("sp", source_file, output_dir)
    assert calls[3] == ("gl", source_file, output_dir)
    assert calls[4] == ("eq", source_file, output_dir)
    assert calls[5] == ("be", source_file, output_dir)
    assert output_dir.exists()


def test_export_all_progress_callback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Verify progress_callback receives notifications for all stages."""
    source_file = tmp_path / "mock_rules.md"
    source_file.write_text("# Mock rules", encoding="utf-8")
    output_dir = tmp_path / "out"

    monkeypatch.setattr(
        "obsidian_ars_magica.bulk.export_virtues_and_flaws",
        lambda src, out: {"virtues": 1, "flaws": 2},
    )
    monkeypatch.setattr(
        "obsidian_ars_magica.bulk.export_abilities",
        lambda src, out: {"abilities": 3},
    )
    monkeypatch.setattr(
        "obsidian_ars_magica.bulk.export_spells",
        lambda src, out: {"spells": 4},
    )
    monkeypatch.setattr(
        "obsidian_ars_magica.bulk.export_guidelines",
        lambda src, out: {"guidelines": 5},
    )
    monkeypatch.setattr(
        "obsidian_ars_magica.bulk.export_equipment",
        lambda src, out: {"armor": 2, "melee_weapons": 3, "missile_weapons": 1},
    )
    monkeypatch.setattr(
        "obsidian_ars_magica.bulk.export_bestiary",
        lambda src, out: {
            "creatures": 4,
            "natural_weapons": 2,
            "extra_armor": 1,
            "extra_melee_weapons": 1,
        },
    )

    stage_events = []

    def on_progress(stage: str, counts: dict[str, int]) -> None:
        stage_events.append((stage, counts))

    result = export_all(str(source_file), str(output_dir), progress_callback=on_progress)

    assert result["total"] == 29
    assert len(stage_events) == 6
    assert stage_events[0] == ("virtues_flaws", {"virtues": 1, "flaws": 2})
    assert stage_events[1] == ("abilities", {"abilities": 3})
    assert stage_events[2] == ("spells", {"spells": 4})
    assert stage_events[3] == ("guidelines", {"guidelines": 5})
    assert stage_events[4] == ("equipment", {"armor": 2, "melee_weapons": 3, "missile_weapons": 1})
    assert stage_events[5] == (
        "bestiary",
        {"creatures": 4, "natural_weapons": 2, "extra_armor": 1, "extra_melee_weapons": 1},
    )


SYNTHETIC_CORE_RULES = """# Chapter 4: Virtues and Flaws

## List of Virtues
[Affinity with Art](#affinity-with-art)

## Virtues

#### Affinity with Art
*Minor, Hermetic*<br>
Study totals with that Art are increased (see [page 48](#page-48) and [*Covenants*, page 11](<Ars Magica 5e - Covenants.md#minor-site-hooks>)).

## List of Flaws
[Afflicted Tongue](#afflicted-tongue)

## Flaws

#### Afflicted Tongue
*Minor, Personality*<br>
You have difficulty speaking.

# Chapter 5: Abilities

## Abilities by Type

#### General Abilities

[Athletics](#athletics)<br>

## Ability List

#### Athletics
Running, jumping, and climbing.<br>
*Specialties:* running, jumping. (General)

# Chapter 6: Covenants

# Chapter 9: Spells

## Animal Spells

### Creo Animal Guidelines

Guidelines for Creo Animal.

| Level | Creo Animal Guideline |
| ----- | --------------------- |
| 5 | • Create a tiny insect |

### Creo Animal Spells

#### LEVEL 10

##### Beast of Outlandish Size
R: Touch, D: Sun, T: Ind<br>
Increases the size of a beast.<br>
(Base 5, +1 Touch, +2 Sun)

# Chapter 10: Long Term Events

# Chapter 11: Obstacles

### Armor

#### Materials

At the top of 1220 technology lies chain mail.

#### Armor Table

| Material | Partial Prot | Load | Full Prot | Load | Cost |
| --- | --- | --- | --- | --- | --- |
| Chain Mail | 6 | 4 | 9 | 6 | Exp. |

### Melee Weapon Statistics

| | Ability | Init | Atk | Dfn | Dam | Str | Load | Cost |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Sword, Long | Single | +2 | +4 | +1 | +6 | 0 | 1 | Exp. |

### Missile Weapon Statistics

| Weapon | Ability | Init | Atk | Def | Dam | Range | Str | Load | Cost |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Bow, Long* | Bow | –2 | +4 | 0 | +8 | 30 | +2 | 2 | Exp. |

\\* Requires two free hands to load and fire.

### Weapon Descriptions

#### Single Weapons

**Sword, Long:** Any sword over 28 inches long.

#### Missile Weapons

**Bow, Long:** The famous English longbow.

## Encumbrance

# Chapter 12: Realms

# Chapter 13: Bestiary

## Mundane Beasts

### Wolf (Lupus)

Characteristics: Cun +1, Per +2, Pre –2, Com –2, Str +1, Sta +2, Dex +2, Qik +2

Size: –1

Combat:
- Teeth: Init +2, Attack +11, Defense +9, Damage 0

Soak: +4

Natural Weapons:
- Teeth: Init 0, Atk +3, Def +1, Dam +1.

## Creating Mundane Beasts

### 7. Putting It All Together

> ### Natural Weapons Table
>
> | Attack | Init | Atk | Dfn | Dam |
> | --- | --- | --- | --- | --- |
> | Teeth | 0 | +3 | +1 | +1 |

# Chapter 14: Mythic Europe
"""


def test_export_all_synthetic_end_to_end(tmp_path: Path):
    """End-to-end integration test extracting all content from a synthetic core rules file."""
    source_file = tmp_path / "synthetic_rules.md"
    source_file.write_text(SYNTHETIC_CORE_RULES, encoding="utf-8")
    output_dir = tmp_path / "vault"

    counts = export_all(source_file, output_dir)

    assert counts["virtues"] == 1
    assert counts["flaws"] == 1
    assert counts["sidebars"] == 0
    assert counts["abilities"] == 1
    assert counts["spells"] == 1
    assert counts["guidelines"] == 1
    assert counts["armor"] == 1
    assert counts["melee_weapons"] == 1
    assert counts["missile_weapons"] == 1
    assert counts["creatures"] == 1
    assert counts["natural_weapons"] == 1
    assert counts["extra_armor"] == 0
    assert counts["extra_melee_weapons"] == 0
    assert counts["total"] == 10

    # Check generated files in each subfolder
    assert (output_dir / "virtues" / "Affinity-with-Art.md").exists()
    assert (output_dir / "flaws" / "Afflicted-Tongue.md").exists()
    assert (output_dir / "abilities" / "Athletics.md").exists()
    assert (output_dir / "spells" / "Beast-of-Outlandish-Size.md").exists()
    assert (output_dir / "guidelines" / "Creo-Animal-Guidelines.md").exists()
    assert (output_dir / "equipment" / "armor" / "Chain-Mail.md").exists()
    assert (output_dir / "equipment" / "melee-weapons" / "Long-Sword.md").exists()
    assert (output_dir / "equipment" / "missile-weapons" / "Long-Bow.md").exists()
    assert (output_dir / "equipment" / "natural-weapons" / "Teeth.md").exists()
    assert (output_dir / "bestiary" / "Wolf.md").exists()

    # Check generated standalone .base files
    assert (output_dir / "spells.base").exists()
    assert (output_dir / "virtues.base").exists()
    assert (output_dir / "flaws.base").exists()
    assert (output_dir / "abilities.base").exists()
    assert (output_dir / "armor.base").exists()
    assert (output_dir / "melee-weapons.base").exists()
    assert (output_dir / "missile-weapons.base").exists()
    assert (output_dir / "natural-weapons.base").exists()
    assert (output_dir / "bestiary.base").exists()
    assert not (output_dir / "guidelines.base").exists()
    # extract-all does not copy reference books into sources/ (handled by release workflow)
    assert not (output_dir / "sources").exists()

    # Verify local links in extracted notes point to sources/
    virtue_text = (output_dir / "virtues" / "Affinity-with-Art.md").read_text(encoding="utf-8")
    assert "[[sources/synthetic_rules#page-48|page 48]]" in virtue_text
    assert "[[sources/Ars Magica 5e - Covenants#minor-site-hooks|*Covenants*, page 11]]" in virtue_text


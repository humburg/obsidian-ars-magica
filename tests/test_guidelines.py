# SPDX-License-Identifier: MIT
"""Unit and integration tests for Spell Guidelines extraction, formatting, and export."""

from pathlib import Path

from obsidian_ars_magica.guidelines import (
    export_guidelines,
    extract_guidelines,
    format_guideline_frontmatter,
    format_guideline_markdown,
    parse_guidelines,
)
from obsidian_ars_magica.models import GuidelineLevelEntry, GuidelineSection

CORE_RULES_PATH = Path(
    "Ars-Magica-Open-License/reviewed/Ars Magica - Definitive Edition (Core Rules).md"
)


def test_guideline_model_properties():
    sec = GuidelineSection(
        technique="Creo",
        form="Animal",
        intro_body="Most Animal spells cannot be used with Personal range.",
        guidelines_by_level=[
            GuidelineLevelEntry(level=1, bullets=["Give an animal a +1 bonus to Recovery rolls"]),
            GuidelineLevelEntry(level=5, bullets=["Create an animal product", "Create an insect"]),
        ],
    )

    assert sec.primary_arts == "CrAn"
    assert sec.filename == "Creo-Animal-Guidelines.md"
    assert "Creo Animal Guidelines" in sec.aliases
    assert "CrAn Guidelines" in sec.aliases
    assert "spell-guidelines" in sec.tags
    assert "creo" in sec.tags
    assert "animal" in sec.tags
    assert "cran" in sec.tags


def test_format_guideline_markdown():
    sec = GuidelineSection(
        technique="Creo",
        form="Animal",
        intro_body="Introductory rules text.",
        guidelines_by_level=[
            GuidelineLevelEntry(level=1, bullets=["Give an animal a +1 bonus to Recovery rolls"]),
            GuidelineLevelEntry(level=5, bullets=["Create an insect or similar bug"]),
        ],
    )

    fm = format_guideline_frontmatter(sec)
    assert 'name: "Creo Animal Guidelines"' in fm
    assert 'category: "Spell Guidelines"' in fm

    md = format_guideline_markdown(sec)
    assert 'name: "Creo Animal Guidelines"' in md
    assert 'arts: "CrAn"' in md

    assert "# Creo Animal Guidelines" in md
    assert "Introductory rules text." in md
    assert "### Level 1" in md
    assert "- Give an animal a +1 bonus to Recovery rolls ^cran-1-1" in md
    assert "### Level 5" in md
    assert "- Create an insect or similar bug ^cran-5-1" in md
    assert "## Known Spells" in md
    assert "```base" in md
    assert 'file.inFolder("spells")' in md
    assert "'technique == \"Creo\"'" in md
    assert "formulas:\n  name: 'file.asLink(note.name)'" in md
    assert "formula.name:\n    displayName: Spell" in md
    assert "file.name" not in md
    assert "```dataview" not in md


def test_extract_all_guidelines_from_core_rules():
    assert CORE_RULES_PATH.exists()
    guidelines = extract_guidelines(CORE_RULES_PATH)
    # Exactly 50 Technique + Form pairs
    assert len(guidelines) == 50

    # Verify all 5 Techniques and 10 Forms are represented
    seen_arts = {g.primary_arts for g in guidelines}
    assert len(seen_arts) == 50

    # Spot check Creo Animal
    cr_an = next(g for g in guidelines if g.primary_arts == "CrAn")
    assert cr_an.technique == "Creo"
    assert cr_an.form == "Animal"
    assert len(cr_an.guidelines_by_level) > 0
    # Spot check Rego Vim
    re_vi = next(g for g in guidelines if g.primary_arts == "ReVi")
    assert re_vi.technique == "Rego"
    assert re_vi.form == "Vim"
    assert any(entry.level == "General" for entry in re_vi.guidelines_by_level)


def test_export_guidelines(tmp_path):
    counts = export_guidelines(CORE_RULES_PATH, tmp_path)
    assert counts["guidelines"] == 50

    guidelines_dir = tmp_path / "guidelines"
    assert guidelines_dir.exists()
    assert (guidelines_dir / "Creo-Animal-Guidelines.md").exists()
    assert (guidelines_dir / "Rego-Vim-Guidelines.md").exists()
    assert len(list(guidelines_dir.glob("*.md"))) == 50

    # Ensure standalone guidelines.base is not created per design
    assert not (tmp_path / "guidelines.base").exists()


def test_parse_guidelines_in_memory():
    text = """# Chapter 9: Spells

### Creo Animal Guidelines

Intro text.

| Level | Creo Animal Guideline |
| ----- | --------------------- |
| 5 | • Create a tiny insect |

### Creo Animal Spells

# Chapter 10: Long Term Events
"""
    guidelines = parse_guidelines(text)
    assert len(guidelines) == 1
    sec = guidelines[0]
    assert sec.technique == "Creo"
    assert sec.form == "Animal"
    assert sec.intro_body == "Intro text."
    assert len(sec.guidelines_by_level) == 1
    assert sec.guidelines_by_level[0].level == 5
    assert sec.guidelines_by_level[0].bullets == ["Create a tiny insect"]


def test_parse_guidelines_stops_at_chapter_10_regardless_of_title():
    text = """# Chapter 9: Spells

### Creo Animal Guidelines

Intro text.

| Level | Creo Animal Guideline |
| ----- | --------------------- |
| 5 | • Create a tiny insect |

# Chapter 10: Long-Term Events

### Rego Vim Guidelines

| Level | Rego Vim Guideline |
| ----- | ------------------ |
| 10 | • Should not be parsed |
"""
    guidelines = parse_guidelines(text)
    assert len(guidelines) == 1
    assert guidelines[0].primary_arts == "CrAn"
    assert len(guidelines[0].guidelines_by_level) == 1
    assert guidelines[0].guidelines_by_level[0].level == 5


def test_extract_guidelines_rewrites_local_links_in_intro_and_bullets(tmp_path: Path):
    text = """# Chapter 9: Spells

### Creo Vim Guidelines

See [page 8](#page-8) for general rules.

| Level | Creo Vim Guideline |
| ----- | ------------------ |
| 5 | • Modify Arcane Connection decay on [page 220](#page-220) and [page 250](#page-250). |

### Creo Vim Spells

# Chapter 10: Long-Term Events
"""
    doc_path = tmp_path / "Core Rules.md"
    doc_path.write_text(text, encoding="utf-8")

    guidelines = extract_guidelines(doc_path)
    assert len(guidelines) == 1
    sec = guidelines[0]
    assert "[[sources/Core Rules#page-8|page 8]]" in sec.intro_body
    assert (
        "[[sources/Core Rules#page-220|page 220]]" in sec.guidelines_by_level[0].bullets[0]
    )
    assert (
        "[[sources/Core Rules#page-250|page 250]]" in sec.guidelines_by_level[0].bullets[0]
    )
    rendered = format_guideline_markdown(sec)
    assert "```base" in rendered
    assert 'file.inFolder("spells")' in rendered





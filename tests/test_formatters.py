# SPDX-License-Identifier: MIT
"""Unit tests for formatters utility module."""

from obsidian_ars_magica.formatters import (
    SOURCES_FOLDER,
    dump_frontmatter,
    rewrite_local_links,
    sanitize_filename,
    yaml_quote,
)


def test_yaml_quote_escaping():
    assert yaml_quote("Simple") == '"Simple"'
    assert yaml_quote('With "quotes"') == r'"With \"quotes\""'
    assert yaml_quote(r"With \backslashes") == r'"With \\backslashes"'


def test_sanitize_filename():
    assert sanitize_filename("Animal Handling") == "Animal-Handling.md"
    assert sanitize_filename("(Area) Lore") == "Area-Lore.md"
    assert sanitize_filename("Theology: Christian") == "Theology-Christian.md"
    assert sanitize_filename("Ball of Abysmal Flame") == "Ball-of-Abysmal-Flame.md"


def test_dump_frontmatter_types():
    data = {
        "title": "Sample Note",
        "level": 25,
        "partial_load": 1.5,
        "whole_float": 2.0,
        "weights": [0.5, 2.0, "heavy"],
        "ritual": True,
        "empty_list": [],
        "tags": ["spell", "creo", "ignem"],
        "none_val": None,
    }
    fm = dump_frontmatter(data)
    assert fm.startswith("---\n")
    assert fm.endswith("---")
    assert 'title: "Sample Note"' in fm
    assert "level: 25" in fm
    assert "partial_load: 1.5" in fm
    assert "whole_float: 2" in fm
    assert "weights:\n  - 0.5\n  - 2\n  - \"heavy\"" in fm
    assert "ritual: true" in fm
    assert "empty_list: []" in fm
    assert "tags:\n  - \"spell\"\n  - \"creo\"\n  - \"ignem\"" in fm
    assert "none_val:" in fm


def test_rewrite_local_links_same_file_anchors():
    text = "See [page 405](#page-405) and [The Breakthrough](#the-breakthrough) for rules."
    result = rewrite_local_links(text, source_stem="Ars Magica - Definitive Edition (Core Rules)")
    assert result == (
        "See [[sources/Ars Magica - Definitive Edition (Core Rules)#page-405|page 405]] "
        "and [[sources/Ars Magica - Definitive Edition (Core Rules)#the-breakthrough|The Breakthrough]] "
        "for rules."
    )


def test_rewrite_local_links_same_file_anchor_without_source_stem():
    text = "See [page 405](#page-405) and [empty](#)."
    assert rewrite_local_links(text, source_stem=None) == text


def test_rewrite_local_links_cross_book_angle_brackets():
    text = (
        "See [*Art and Academe*, page 103](<Ars Magica 5e - Art & Academe.md#grammar>), "
        "[*The Mysteries Revised Edition*, page 58](<Ars Magica 5e - The Mysteries (Revised).md#chapter-seven-divination--augury>), "
        "and [*The Cradle and the Crescent*, from page 162](<Ars Magica 5e - Magic - The Cradle & the Crescent.md>)."
    )
    result = rewrite_local_links(text)
    assert result == (
        "See [[sources/Ars Magica 5e - Art & Academe#grammar|*Art and Academe*, page 103]], "
        "[[sources/Ars Magica 5e - The Mysteries (Revised)#chapter-seven-divination--augury|*The Mysteries Revised Edition*, page 58]], "
        "and [[sources/Ars Magica 5e - Magic - The Cradle & the Crescent|*The Cradle and the Crescent*, from page 162]]."
    )


def test_rewrite_local_links_bare_and_encoded_md_paths():
    text = (
        "Read [Covenants](Ars%20Magica%205e%20-%20Covenants.md#page-11), "
        "[Local](./Dr.%20Book.md), and [Prefixed](sources/Already.md#sec)."
    )
    result = rewrite_local_links(text)
    assert result == (
        "Read [[sources/Ars Magica 5e - Covenants#page-11|Covenants]], "
        "[[sources/Dr. Book|Local]], and [[sources/Already#sec|Prefixed]]."
    )


def test_rewrite_local_links_preserves_external_images_wikilinks_and_non_md():
    text = (
        "Visit [Atlas](https://atlas-games.com) or [mail](mailto:info@example.com), "
        "view ![Diagram](diagram.png), open [Sheet](sheet.pdf), "
        "or check [[Brawl]] and [[Creo-Ignem-Guidelines#Level 5|Base 5]]."
    )
    assert rewrite_local_links(text, source_stem="Core Rules") == text


def test_rewrite_local_links_source_stem_md_suffix_and_custom_folder():
    assert SOURCES_FOLDER == "sources"
    text = "See [page 10](#page-10) and [sources/Core Rules#page-10](#page-10)."
    result = rewrite_local_links(text, source_stem="Core Rules.md", sources_folder="sources/")
    assert result == (
        "See [[sources/Core Rules#page-10|page 10]] and [[sources/Core Rules#page-10]]."
    )



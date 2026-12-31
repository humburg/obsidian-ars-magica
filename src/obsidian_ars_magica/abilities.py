# SPDX-License-Identifier: MIT
"""Extractor and formatter for Ars Magica Abilities."""

import re
from pathlib import Path

from obsidian_ars_magica.bases import generate_abilities_base
from obsidian_ars_magica.formatters import dump_frontmatter, rewrite_local_links, yaml_quote
from obsidian_ars_magica.models import AbilityEntry, SidebarEntry
from obsidian_ars_magica.sidebars import (
    GENERIC_SIDEBAR_TITLES,
    RawSidebar,
    format_related_sidebars_footer,
    format_sidebar_markdown,
    heading_matches_entry,
    is_section_end_marker,
    make_unique_sidebar_name,
    split_entry_and_sidebars,
    unwrap_sidebar_markdown,
)


def split_specialties(raw_specialties_text: str) -> list[str]:
    """Split comma-separated specialties, preserving commas nested within parentheses.

    Example inputs:
        'falconry, specific animals' -> ['falconry', 'specific animals']
        'searching for a particular kind of thing (water, gold, etc.), searching in a particular kind of place'
            -> ['searching for a particular kind of thing (water, gold, etc.)', 'searching in a particular kind of place']
    """
    clean = re.sub(r"<\s*br\s*/?\s*>", "", raw_specialties_text).strip()
    # Strip any leading Specialties / Specialities label if present
    clean = re.sub(r"^\*?Speciali?t(?:ies|y)\*?:?\*?\s*", "", clean, flags=re.IGNORECASE).strip()
    # Strip any trailing (Type) designation such as (General), (Academic), etc.
    clean = re.sub(
        r"\s*\((?:General|Academic|Arcane|Martial|Supernatural)\)\.?\s*$",
        "",
        clean,
        flags=re.IGNORECASE,
    ).strip()
    clean = clean.rstrip(".").lstrip(":").strip()

    parts: list[str] = []
    current: list[str] = []
    depth = 0

    for char in clean:
        if char == "(":
            depth += 1
        elif char == ")":
            depth = max(0, depth - 1)

        if char == "," and depth == 0:
            item = "".join(current).strip()
            if item:
                parts.append(item)
            current = []
        else:
            current.append(char)

    last_item = "".join(current).strip()
    if last_item:
        parts.append(last_item)

    return parts


def format_ability_frontmatter(entry: AbilityEntry) -> str:
    """Format YAML frontmatter for an Ability note."""
    return dump_frontmatter(
        {
            "name": entry.name,
            "category": entry.category,
            "type": entry.ability_type,
            "specialties": entry.specialties,
            "untrained": entry.untrained,
            "source": entry.source,
            "sidebars": entry.sidebar_links,
            "aliases": entry.aliases,
            "tags": entry.tags,
        }
    )


def format_ability_markdown(entry: AbilityEntry) -> str:
    """Format full markdown document with frontmatter, H1 heading, and body."""
    frontmatter = format_ability_frontmatter(entry)
    body_text = entry.body.strip()
    footer = format_related_sidebars_footer(entry.sidebar_links)
    if footer:
        return f"{frontmatter}\n\n# {entry.name}\n\n{body_text}\n\n{footer}\n"
    return f"{frontmatter}\n\n# {entry.name}\n\n{body_text}\n"


def _clean_heading_name(raw_heading: str) -> tuple[str, bool]:
    """Extract clean ability name and whether it had an asterisk indicating trained-only."""
    has_star = "*" in raw_heading or r"\*" in raw_heading
    cleaned = raw_heading.replace(r"\*", "").replace("*", "").strip()
    return cleaned, has_star


def _resolve_ability_sidebars(
    abilities: list[AbilityEntry],
    raw_sidebars: list[RawSidebar],
    source_stem: str | None = None,
) -> list[SidebarEntry]:
    """Convert extracted Ability sidebars into standalone SidebarEntry notes and link them."""
    if not raw_sidebars:
        return []

    used_filenames: set[str] = set()
    sidebars: list[SidebarEntry] = []

    for sb in raw_sidebars:
        # Match every Ability explicitly named in the sidebar heading(s)
        # (e.g. "Entrancement and Induction" matches both Entrancement and Induction).
        matched_abilities: list[AbilityEntry] = []
        if sb.title.lower() not in GENERIC_SIDEBAR_TITLES:
            for ab in abilities:
                if any(heading_matches_entry(h, ab.name) for h in sb.headings):
                    matched_abilities.append(ab)

        # Fallback to the enclosing Ability when the heading does not name an Ability
        # (e.g. "Memorization Ease Factors" inside Art of Memory, or generic "Example").
        if not matched_abilities and 0 <= sb.after_entry_index < len(abilities):
            matched_abilities = [abilities[sb.after_entry_index]]

        if sb.title.lower() in GENERIC_SIDEBAR_TITLES and matched_abilities:
            base_name = f"{matched_abilities[0].name} {sb.title}"
        else:
            base_name = sb.title

        sidebar_name = make_unique_sidebar_name(base_name, used_filenames)
        unwrapped = unwrap_sidebar_markdown(sb.raw_text, sb.title)
        rewritten_body = rewrite_local_links(unwrapped, source_stem=source_stem)

        related_refs: list[tuple[str, str]] = []
        for ab in sorted(matched_abilities, key=lambda item: item.name):
            related_refs.append((ab.name, "abilities"))
            if sidebar_name not in ab.related_sidebars:
                ab.related_sidebars.append(sidebar_name)

        sidebars.append(
            SidebarEntry(
                name=sidebar_name,
                category="Sidebar",
                body=rewritten_body,
                source_line=sb.source_line,
                related_entries=related_refs,
            )
        )

    return sidebars


def parse_abilities_and_sidebars(
    text: str,
    source_label: str = "source",
    source_stem: str | None = None,
) -> tuple[list[AbilityEntry], list[SidebarEntry]]:
    """Parse all Abilities and their standalone Sidebars from markdown rules text."""
    lines = text.splitlines(keepends=True)

    abt_idx: int | None = None
    al_idx: int | None = None
    end_idx: int | None = None

    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped == "## Abilities by Type" and abt_idx is None:
            abt_idx = idx
        elif stripped == "## Ability List" and al_idx is None:
            al_idx = idx
        elif stripped.startswith("# Chapter 6:") and end_idx is None:
            end_idx = idx

    if al_idx is None:
        raise ValueError(f"Could not locate '## Ability List' section in {source_label}.")

    if end_idx is None:
        end_idx = len(lines)

    # 1. Parse '## Abilities by Type' to build canonical ability metadata if present
    canonical_metadata: dict[str, dict[str, str | bool]] = {}
    if abt_idx is not None and abt_idx < al_idx:
        abt_content = "".join(lines[abt_idx:al_idx])
        type_sections = re.findall(
            r"#### (.*?) Abilities\n(.*?)(?=(?:####|\Z))", abt_content, re.DOTALL
        )
        for ability_type, section_content in type_sections:
            links = re.findall(r"\[(.*?)\]\(#(.*?)\)", section_content)
            for raw_link_name, anchor in links:
                clean_name, has_star = _clean_heading_name(raw_link_name)
                canonical_metadata[clean_name] = {
                    "type": ability_type,
                    "anchor": anchor,
                    "has_star": has_star,
                }

    # 2. Identify ability headings in ## Ability List
    known_subheadings = {"hex delay modifiers", "hex effects"}

    ability_headings: list[tuple[int, str, str, str, bool]] = []
    # tuple: (line_index, raw_heading, clean_name, ability_type, has_star)

    i = al_idx + 1
    while i < end_idx:
        line = lines[i]
        if line.startswith("#### "):
            raw_heading = line[5:].strip()
            clean_name, has_star = _clean_heading_name(raw_heading)
            # Normalize possible pronunciation guide in heading, e.g. Chirurgy (kie-RUHR-gee)
            base_name = re.sub(r"\s*\(.*?\)", "", clean_name).strip()

            matched_name: str | None = None
            ability_type: str = "General"

            if clean_name.lower() in known_subheadings:
                i += 1
                continue

            if canonical_metadata:
                if clean_name in canonical_metadata:
                    matched_name = clean_name
                    ability_type = str(canonical_metadata[clean_name]["type"])
                    has_star = has_star or bool(canonical_metadata[clean_name]["has_star"])
                elif base_name in canonical_metadata:
                    matched_name = base_name
                    ability_type = str(canonical_metadata[base_name]["type"])
                    has_star = has_star or bool(canonical_metadata[base_name]["has_star"])
            else:
                # Synthetic document without canonical 'Abilities by Type' list
                matched_name = base_name if base_name else clean_name

            if matched_name:
                ability_headings.append((i, raw_heading, matched_name, ability_type, has_star))
        i += 1

    # 3. Parse entries, extract blockquote sidebars, and parse specialties
    entries: list[AbilityEntry] = []
    raw_sidebars: list[RawSidebar] = []

    for h_idx, (start_line_i, _raw_heading, name, ability_type, has_star) in enumerate(
        ability_headings
    ):
        end_line_i = (
            ability_headings[h_idx + 1][0] if h_idx + 1 < len(ability_headings) else end_idx
        )

        # Trim trailing chapter-end horizontal rule / page markers
        trimmed_end = start_line_i + 1
        while trimmed_end < end_line_i:
            if is_section_end_marker(lines, trimmed_end, end_line_i):
                break
            trimmed_end += 1

        entry_lines = lines[start_line_i + 1 : trimmed_end]
        raw_body, entry_sidebars = split_entry_and_sidebars(
            entry_lines,
            body_start_line_no=start_line_i + 2,
            section_category="Ability",
            entry_index=h_idx,
        )
        raw_sidebars.extend(entry_sidebars)
        source_line = start_line_i + 1

        # Extract specialties list from the body text
        specialties: list[str] = []

        # Check line-based specialties format: e.g. '*Specialties:* ...' or '*Specialities:* ...'
        spec_match = re.search(
            r"(?:\n|^)(?:<\s*br\s*/?\s*>\s*)?\*?Speciali?t(?:ies|y)\*?:?\*?\s*(.*?)(?=\n|$)",
            raw_body,
            re.IGNORECASE,
        )
        if spec_match:
            raw_spec_text = spec_match.group(1).strip()
            specialties = split_specialties(raw_spec_text)
        else:
            # Check inline format (e.g. Hex ending with 'Specialties: ... (Supernatural)')
            inline_match = re.search(
                r"Speciali?t(?:ies|y):?\s*(.*?)\s*\((?:General|Academic|Arcane|Martial|Supernatural)\)\.?",
                raw_body,
                re.IGNORECASE,
            )
            if inline_match:
                specialties = split_specialties(inline_match.group(1).strip())

        # An ability without an asterisk can be used untrained (Score 0)
        can_be_used_untrained = not has_star

        entry = AbilityEntry(
            name=name,
            ability_type=ability_type,
            specialties=specialties,
            untrained=can_be_used_untrained,
            category="Ability",
            body=rewrite_local_links(raw_body, source_stem=source_stem),
            source_line=source_line,
        )
        entries.append(entry)

    sidebars = _resolve_ability_sidebars(entries, raw_sidebars, source_stem=source_stem)
    return entries, sidebars


def parse_abilities(
    text: str,
    source_label: str = "source",
    source_stem: str | None = None,
) -> list[AbilityEntry]:
    """Parse all Abilities from markdown rules text."""
    entries, _ = parse_abilities_and_sidebars(
        text, source_label=source_label, source_stem=source_stem
    )
    return entries


def extract_abilities_and_sidebars(
    file_path: Path | str,
) -> tuple[list[AbilityEntry], list[SidebarEntry]]:
    """Extract all Abilities and their standalone Sidebars from the core rules markdown file."""
    path = Path(file_path)
    content = path.read_text(encoding="utf-8")
    return parse_abilities_and_sidebars(content, source_label=str(file_path), source_stem=path.stem)


def extract_abilities(
    file_path: Path | str,
) -> list[AbilityEntry]:
    """Extract all Abilities from the core rules markdown file."""
    entries, _ = extract_abilities_and_sidebars(file_path)
    return entries


def export_abilities(
    source_path: Path | str,
    output_dir: Path | str,
    *,
    supplements_dir: Path | str | None = None,
    include_supplements: bool = True,
) -> dict[str, int]:
    """Parse core rules (and optional supplement weapon abilities) and export Ability notes."""
    source = Path(source_path)
    target_root = Path(output_dir)

    abilities_dir = target_root / "abilities"
    abilities_dir.mkdir(parents=True, exist_ok=True)

    abilities, sidebars = extract_abilities_and_sidebars(source)

    if include_supplements:
        from obsidian_ars_magica.supplement_equipment import extract_supplement_weapon_abilities

        supp_dir = Path(supplements_dir) if supplements_dir is not None else source.parent
        abilities.extend(extract_supplement_weapon_abilities(supp_dir, de_abilities=abilities))

    for a in abilities:
        file_path = abilities_dir / a.filename
        content = format_ability_markdown(a)
        file_path.write_text(content, encoding="utf-8")

    if sidebars:
        sidebars_dir = target_root / "sidebars"
        sidebars_dir.mkdir(parents=True, exist_ok=True)
        for s in sidebars:
            file_path = sidebars_dir / s.filename
            content = format_sidebar_markdown(s)
            file_path.write_text(content, encoding="utf-8")

    # Generate standalone abilities.base database file
    abilities_base_path = target_root / "abilities.base"
    abilities_base_path.write_text(generate_abilities_base(), encoding="utf-8")

    return {
        "abilities": len(abilities),
        "sidebars": len(sidebars),
    }


__all__ = [
    "export_abilities",
    "extract_abilities",
    "extract_abilities_and_sidebars",
    "format_ability_frontmatter",
    "format_ability_markdown",
    "parse_abilities",
    "parse_abilities_and_sidebars",
    "split_specialties",
    "yaml_quote",
]

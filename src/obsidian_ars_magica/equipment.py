# SPDX-License-Identifier: MIT
"""Extractor and formatter for Ars Magica Equipment (Armor, Melee & Missile Weapons)."""

import re
from pathlib import Path

from obsidian_ars_magica.bases import (
    generate_armor_base,
    generate_melee_weapons_base,
    generate_missile_weapons_base,
)
from obsidian_ars_magica.formatters import dump_frontmatter, rewrite_local_links
from obsidian_ars_magica.models import (
    ArmorEntry,
    MeleeWeaponEntry,
    MissileWeaponEntry,
)

COST_CANONICAL: dict[str, str] = {
    "inexp": "Inexpensive",
    "inexpensive": "Inexpensive",
    "std": "Standard",
    "standard": "Standard",
    "exp": "Expensive",
    "expensive": "Expensive",
}

WEAPON_ABILITY_CANONICAL: dict[str, str] = {
    "brawl": "Brawl",
    "single": "Single Weapon",
    "single weapon": "Single Weapon",
    "great": "Great Weapon",
    "great weapon": "Great Weapon",
    "thrown": "Thrown Weapon",
    "thrown weapon": "Thrown Weapon",
    "bow": "Bows",
    "bows": "Bows",
    "crossbow": "Crossbow",
    "profession: naffatun": "Profession: Naffatun",
}

# Known table abbreviations expanded for display titles
NAME_EXPANSIONS: dict[str, str] = {
    "metal reinf leather": "Metal Reinforced Leather",
    "metal reinf. leather": "Metal Reinforced Leather",
}

# Mapping from canonical weapon ability to Weapon Descriptions subsection key
ABILITY_TO_SUBSECTION: dict[str, str] = {
    "Brawl": "brawling",
    "Single Weapon": "single",
    "Great Weapon": "great",
    "Thrown Weapon": "missile",
    "Bows": "missile",
}


def normalize_equipment_name(raw_name: str) -> tuple[str, str, int]:
    """Normalize an equipment table item name into natural display order.

    Strips trailing footnote asterisks, expands known table abbreviations
    (e.g. 'Metal Reinf Leather' -> 'Metal Reinforced Leather'), and converts
    inverted comma names (e.g. 'Sword, Long' -> 'Long Sword').

    Returns:
        Tuple of (display_name, clean_table_name, footnote_star_count).
    """
    stripped = raw_name.strip()
    star_match = re.search(r"((?:\\?\*)+)\s*$", stripped)
    footnote_count = 0
    if star_match:
        footnote_count = star_match.group(1).count("*")
        stripped = stripped[: star_match.start()].strip()

    clean_table_name = re.sub(r"\s+", " ", stripped)

    expanded = NAME_EXPANSIONS.get(clean_table_name.lower())
    if expanded:
        return expanded, clean_table_name, footnote_count

    if "," in clean_table_name:
        base, modifier = [part.strip() for part in clean_table_name.split(",", 1)]
        if base and modifier:
            display_name = f"{modifier} {base}"
            return display_name, clean_table_name, footnote_count

    return clean_table_name, clean_table_name, footnote_count


def parse_stat_num(raw_value: str) -> int | float | None:
    """Parse an int or float statistic cell, handling Unicode dashes, '+', '*', and 'n/a'."""
    cleaned = raw_value.strip()
    cleaned = re.sub(r"(?:\\?\*)+\s*$", "", cleaned).strip()
    if not cleaned or cleaned.lower() == "n/a":
        return None
    cleaned = cleaned.replace("\u2013", "-").replace("\u2014", "-").replace("\u2212", "-")
    cleaned = cleaned.lstrip("+").strip()
    val = float(cleaned)
    return int(val) if val.is_integer() else val


def parse_stat_int(raw_value: str) -> int | None:
    """Parse an integer statistic cell, handling Unicode dashes, '+' signs, and 'n/a'."""
    val = parse_stat_num(raw_value)
    if val is None:
        return None
    return int(val)


def normalize_cost(raw_value: str) -> str | None:
    """Normalize abbreviated equipment cost labels (Inexp., Std., Std, Exp., n/a)."""
    cleaned = raw_value.strip().rstrip(".").lower()
    if not cleaned or cleaned == "n/a":
        return None
    return COST_CANONICAL.get(cleaned, raw_value.strip())


def normalize_weapon_ability(raw_value: str) -> str:
    """Normalize table ability shorthand to canonical Chapter 5 Ability names."""
    cleaned = raw_value.strip()
    return WEAPON_ABILITY_CANONICAL.get(cleaned.lower(), cleaned)


def format_signed_stat(value: float | None, *, signed: bool = True) -> str:
    """Format a stat value for metadata callouts ('+4', '-1', '0', '1.5', or 'n/a')."""
    if value is None:
        return "n/a"
    display = str(int(value)) if isinstance(value, float) and value.is_integer() else str(value)
    if signed and value > 0:
        return f"+{display}"
    return display


def _is_separator_row(cells: list[str]) -> bool:
    """Return True if a markdown table row consists solely of separator dashes/colons."""
    return bool(cells) and all(bool(c) and all(ch in "-: " for ch in c) for c in cells)


def _parse_markdown_table(
    lines: list[str],
    start_idx: int,
    end_idx: int,
) -> tuple[list[tuple[int, list[str]]], dict[int, str]]:
    """Extract data rows and trailing asterisk footnotes from the first markdown table in range.

    Returns:
        Tuple of (data_rows, footnotes) where data_rows is a list of (1-based line_num, cells)
        and footnotes maps asterisk count (1, 2, 3) to footnote text.
    """
    table_lines: list[tuple[int, list[str]]] = []
    in_table = False
    table_end_idx = start_idx

    for idx in range(start_idx, end_idx):
        stripped = lines[idx].strip()
        if stripped.startswith("|") and stripped.endswith("|"):
            in_table = True
            cells = [cell.strip() for cell in stripped.split("|")[1:-1]]
            table_lines.append((idx + 1, cells))
            table_end_idx = idx + 1
        elif in_table:
            break

    data_rows: list[tuple[int, list[str]]] = []
    # Skip header row (index 0) and separator row
    for row_idx, (line_num, cells) in enumerate(table_lines):
        if row_idx == 0 or _is_separator_row(cells):
            continue
        data_rows.append((line_num, cells))

    # Parse asterisk footnotes immediately following the table before legend or next heading
    footnotes: dict[int, str] = {}
    for idx in range(table_end_idx, end_idx):
        stripped = lines[idx].strip()
        if not stripped:
            continue
        if stripped.startswith(("#", "**")):
            break
        fn_match = re.match(r"^((?:\\?\*)+)\s+(.*)$", stripped)
        if fn_match:
            star_count = fn_match.group(1).count("*")
            fn_text = re.sub(r"<\s*br\s*/?\s*>", "", fn_match.group(2)).strip()
            footnotes[star_count] = fn_text

    return data_rows, footnotes


def _parse_armor_material_sentences(
    lines: list[str],
    armor_start: int,
    armor_end: int,
) -> list[str]:
    """Extract individual sentences from the '#### Materials' paragraph under '### Armor'."""
    mat_idx: int | None = None
    for idx in range(armor_start, armor_end):
        if lines[idx].strip() == "#### Materials":
            mat_idx = idx
            break

    if mat_idx is None:
        return []

    prose_lines: list[str] = []
    for idx in range(mat_idx + 1, armor_end):
        stripped = lines[idx].strip()
        if stripped.startswith("#"):
            break
        if stripped.startswith("<!--"):
            continue
        if stripped:
            prose_lines.append(stripped)

    if not prose_lines:
        return []

    paragraph = " ".join(prose_lines)
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", paragraph) if s.strip()]


def _match_armor_description(
    display_name: str,
    raw_name: str,
    row_index: int,
    sentences: list[str],
) -> str:
    """Match an armor material row to its prose sentence from '#### Materials'."""
    if not sentences:
        return ""

    key = f"{display_name} {raw_name}".lower()

    def _find_sentence(predicate) -> str | None:
        for sent in sentences:
            if predicate(sent.lower()):
                return sent
        return None

    matched: str | None = None
    if "quilted" in key or "fur" in key:
        matched = _find_sentence(lambda s: "quilted" in s or "fur" in s)
    elif "heavy leather" in key:
        matched = _find_sentence(lambda s: "thick leather" in s or "hardening leather" in s)
    elif "reinf" in key:
        matched = _find_sentence(lambda s: "reinforcements" in s or "studs" in s)
    elif "leather scale" in key:
        matched = _find_sentence(
            lambda s: ("leather" in s and "scale" in s and "metal plates" not in s)
        )
    elif "metal scale" in key:
        matched = _find_sentence(
            lambda s: "metal plates" in s or "replacing the leather scales" in s
        )
    elif "chain mail" in key:
        matched = _find_sentence(lambda s: "chain mail" in s)

    if matched:
        return matched

    if row_index < len(sentences):
        return sentences[row_index]

    return ""


def _parse_weapon_descriptions(
    lines: list[str],
    desc_start: int,
    desc_end: int,
) -> tuple[dict[tuple[str, str], str], dict[str, str]]:
    """Parse '**Weapon:** description' entries under '### Weapon Descriptions'.

    Returns:
        (by_section, global_by_key) mapping normalized weapon keys to description text.
    """
    by_section: dict[tuple[str, str], str] = {}
    global_by_key: dict[str, str] = {}

    current_section = ""
    current_keys: list[str] = []
    current_lines: list[str] = []

    def _flush() -> None:
        if not current_keys or not current_lines:
            return
        text = " ".join(current_lines).strip()
        for k in current_keys:
            if current_section:
                by_section[(current_section, k)] = text
            global_by_key.setdefault(k, text)

    for idx in range(desc_start + 1, desc_end):
        stripped = lines[idx].strip()

        # Skip page comment anchors like <!-- p. 402 --><a id="page-402"></a>
        if stripped.startswith("<!--"):
            continue

        if stripped.startswith("#### "):
            _flush()
            current_keys = []
            current_lines = []
            heading = stripped[5:].strip().lower()
            if "brawl" in heading:
                current_section = "brawling"
            elif "single" in heading:
                current_section = "single"
            elif "great" in heading:
                current_section = "great"
            elif "missile" in heading:
                current_section = "missile"
            else:
                current_section = heading
            continue

        if stripped.startswith(("# ", "## ", "### ")):
            break

        if not stripped:
            _flush()
            current_keys = []
            current_lines = []
            continue

        item_match = re.match(r"^\*\*([^*]+?):\*\*\s*(.*)$", stripped)
        if item_match:
            _flush()
            raw_item = item_match.group(1).strip()
            desc_first = item_match.group(2).strip()
            display_name, clean_table_name, _ = normalize_equipment_name(raw_item)
            current_keys = list(
                dict.fromkeys([clean_table_name.lower(), display_name.lower()])
            )
            current_lines = [desc_first] if desc_first else []
        elif current_keys:
            current_lines.append(stripped)

    _flush()
    return by_section, global_by_key


def _lookup_weapon_description(
    display_name: str,
    raw_name: str,
    ability: str,
    by_section: dict[tuple[str, str], str],
    global_by_key: dict[str, str],
) -> str:
    """Look up a weapon's prose description, preferring its ability subsection with global fallback."""
    section_key = ABILITY_TO_SUBSECTION.get(ability, "")
    candidate_keys = list(dict.fromkeys([raw_name.lower(), display_name.lower()]))

    if section_key:
        for key in candidate_keys:
            if (section_key, key) in by_section:
                return by_section[(section_key, key)]

    for key in candidate_keys:
        if key in global_by_key:
            return global_by_key[key]

    return ""


def parse_equipment(
    text: str,
    source_label: str = "source",
    source_stem: str | None = None,
) -> tuple[list[ArmorEntry], list[MeleeWeaponEntry], list[MissileWeaponEntry]]:
    """Parse Armor, Melee Weapons, and Missile Weapons from core rules markdown text.

    Returns:
        Tuple of (armor_entries, melee_weapons, missile_weapons).
    """
    lines = text.splitlines()

    # Scope strictly to Chapter 11 (before Chapter 12 or Reference Guide) when present,
    # avoiding duplicate tables repeated in the Reference Guide appendix.
    scope_start = 0
    scope_end = len(lines)
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("# Chapter 11:") and scope_start == 0:
            scope_start = idx
        elif idx > scope_start and stripped.startswith(("# Chapter 12:", "# Reference Guide")):
            scope_end = idx
            break

    armor_idx: int | None = None
    armor_table_idx: int | None = None
    melee_idx: int | None = None
    missile_idx: int | None = None
    desc_idx: int | None = None
    desc_end_idx: int = scope_end

    for idx in range(scope_start, scope_end):
        stripped = lines[idx].strip()
        if stripped == "### Armor" and armor_idx is None:
            armor_idx = idx
        elif stripped == "#### Armor Table" and armor_table_idx is None:
            armor_table_idx = idx
        elif stripped == "### Melee Weapon Statistics" and melee_idx is None:
            melee_idx = idx
        elif stripped == "### Missile Weapon Statistics" and missile_idx is None:
            missile_idx = idx
        elif stripped == "### Weapon Descriptions" and desc_idx is None:
            desc_idx = idx
        elif desc_idx is not None and idx > desc_idx and stripped.startswith("## "):
            desc_end_idx = idx
            break

    if armor_table_idx is None or melee_idx is None or missile_idx is None:
        raise ValueError(
            f"Could not locate required equipment sections in {source_label}. "
            f"Found: Armor={armor_idx}, ArmorTable={armor_table_idx}, "
            f"Melee={melee_idx}, Missile={missile_idx}, Descriptions={desc_idx}"
        )

    # Determine section end indices in document order
    armor_sec_start = armor_idx if armor_idx is not None else armor_table_idx
    armor_sec_end = melee_idx
    melee_sec_end = missile_idx
    missile_sec_end = desc_idx if desc_idx is not None else scope_end

    # 1. Parse Armor
    armor_sentences = _parse_armor_material_sentences(lines, armor_sec_start, armor_sec_end)
    armor_rows, _ = _parse_markdown_table(lines, armor_table_idx, armor_sec_end)
    armor_entries: list[ArmorEntry] = []

    for row_i, (line_num, cells) in enumerate(armor_rows):
        if len(cells) < 6:
            continue
        display_name, clean_table_name, _ = normalize_equipment_name(cells[0])
        body = rewrite_local_links(
            _match_armor_description(display_name, clean_table_name, row_i, armor_sentences),
            source_stem=source_stem,
        )
        armor_entries.append(
            ArmorEntry(
                name=display_name,
                raw_name=clean_table_name,
                partial_prot=parse_stat_int(cells[1]),
                partial_load=parse_stat_int(cells[2]),
                full_prot=parse_stat_int(cells[3]),
                full_load=parse_stat_int(cells[4]),
                cost=normalize_cost(cells[5]),
                body=body,
                source_line=line_num,
            )
        )

    # 2. Parse Weapon Descriptions (if present)
    if desc_idx is not None:
        desc_by_section, desc_global = _parse_weapon_descriptions(lines, desc_idx, desc_end_idx)
    else:
        desc_by_section, desc_global = {}, {}

    # 3. Parse Melee Weapons
    melee_rows, melee_footnotes = _parse_markdown_table(lines, melee_idx, melee_sec_end)
    melee_entries: list[MeleeWeaponEntry] = []

    for line_num, cells in melee_rows:
        if len(cells) < 9:
            continue
        display_name, clean_table_name, fn_stars = normalize_equipment_name(cells[0])
        ability = normalize_weapon_ability(cells[1])
        footnote = rewrite_local_links(
            melee_footnotes.get(fn_stars, "") if fn_stars else "",
            source_stem=source_stem,
        )
        body = rewrite_local_links(
            _lookup_weapon_description(
                display_name, clean_table_name, ability, desc_by_section, desc_global
            ),
            source_stem=source_stem,
        )
        melee_entries.append(
            MeleeWeaponEntry(
                name=display_name,
                raw_name=clean_table_name,
                ability=ability,
                init=parse_stat_int(cells[2]),
                atk=parse_stat_int(cells[3]),
                dfn=parse_stat_int(cells[4]),
                dam=parse_stat_int(cells[5]),
                strength=parse_stat_int(cells[6]),
                load=parse_stat_int(cells[7]),
                cost=normalize_cost(cells[8]),
                footnote=footnote,
                body=body,
                source_line=line_num,
            )
        )

    # 4. Parse Missile Weapons
    missile_rows, missile_footnotes = _parse_markdown_table(lines, missile_idx, missile_sec_end)
    missile_entries: list[MissileWeaponEntry] = []

    for line_num, cells in missile_rows:
        if len(cells) < 10:
            continue
        display_name, clean_table_name, fn_stars = normalize_equipment_name(cells[0])
        ability = normalize_weapon_ability(cells[1])
        raw_footnote = missile_footnotes.get(fn_stars, "") if fn_stars else ""
        two_handed = "two free hands" in raw_footnote.lower()
        footnote = rewrite_local_links(raw_footnote, source_stem=source_stem)
        body = rewrite_local_links(
            _lookup_weapon_description(
                display_name, clean_table_name, ability, desc_by_section, desc_global
            ),
            source_stem=source_stem,
        )
        missile_entries.append(
            MissileWeaponEntry(
                name=display_name,
                raw_name=clean_table_name,
                ability=ability,
                init=parse_stat_int(cells[2]),
                atk=parse_stat_int(cells[3]),
                dfn=parse_stat_int(cells[4]),
                dam=parse_stat_int(cells[5]),
                range=parse_stat_int(cells[6]),
                strength=parse_stat_int(cells[7]),
                load=parse_stat_int(cells[8]),
                cost=normalize_cost(cells[9]),
                two_handed=two_handed,
                footnote=footnote,
                body=body,
                source_line=line_num,
            )
        )

    return armor_entries, melee_entries, missile_entries


def extract_equipment(
    file_path: Path | str,
) -> tuple[list[ArmorEntry], list[MeleeWeaponEntry], list[MissileWeaponEntry]]:
    """Extract all Armor, Melee Weapons, and Missile Weapons from the core rules markdown file."""
    path = Path(file_path)
    content = path.read_text(encoding="utf-8")
    return parse_equipment(content, source_label=str(file_path), source_stem=path.stem)


def format_armor_frontmatter(entry: ArmorEntry) -> str:
    """Format YAML frontmatter for an Armor note."""
    return dump_frontmatter({
        "name": entry.name,
        "category": entry.category,
        "armor_type": entry.armor_type,
        "partial_prot": entry.partial_prot,
        "partial_load": entry.partial_load,
        "full_prot": entry.full_prot,
        "full_load": entry.full_load,
        "perception_penalty": entry.perception_penalty,
        "cost": entry.cost,
        "animal_only": entry.animal_only,
        "source": entry.source,
        "aliases": entry.aliases,
        "tags": entry.tags,
    })


def format_armor_markdown(entry: ArmorEntry) -> str:
    """Format full markdown document for an Armor note."""
    fm = format_armor_frontmatter(entry)
    cost_disp = entry.cost or "n/a"

    header_parts = ["**Armor**", f"**Cost:** {cost_disp}"]
    if entry.armor_type and entry.armor_type != "Body Armor":
        header_parts.append(f"**Type:** {entry.armor_type}")
    if entry.animal_only:
        header_parts.append("**Animal Only**")
    if entry.source and entry.source != "Definitive Edition":
        header_parts.append(f"**Source:** {entry.source}")

    callout_lines = [f"> [!metadata] {' | '.join(header_parts)}"]
    if entry.armor_type in ("Surcoat/Greaves", "Helmet"):
        stat_line = (
            f"> - **Prot:** {format_signed_stat(entry.partial_prot)} | "
            f"**Load:** {format_signed_stat(entry.partial_load, signed=False)}"
        )
        if entry.perception_penalty is not None:
            stat_line += f" | **Perception Penalty:** {format_signed_stat(entry.perception_penalty)}"
        callout_lines.append(stat_line)
    else:
        if entry.partial_prot is not None or entry.partial_load is not None:
            partial_line = (
                f"Prot {format_signed_stat(entry.partial_prot, signed=False)}, "
                f"Load {format_signed_stat(entry.partial_load, signed=False)}"
            )
        else:
            partial_line = "n/a"

        if entry.full_prot is not None or entry.full_load is not None:
            full_line = (
                f"Prot {format_signed_stat(entry.full_prot, signed=False)}, "
                f"Load {format_signed_stat(entry.full_load, signed=False)}"
            )
        else:
            full_line = "n/a"

        callout_lines.append(f"> - **Partial:** {partial_line}")
        callout_lines.append(f"> - **Full:** {full_line}")

    callout = "\n".join(callout_lines)
    body = entry.body.strip()
    if body:
        return f"{fm}\n\n# {entry.name}\n\n{callout}\n\n{body}\n"
    return f"{fm}\n\n# {entry.name}\n\n{callout}\n"


def format_melee_weapon_frontmatter(entry: MeleeWeaponEntry) -> str:
    """Format YAML frontmatter for a Melee Weapon note."""
    meta: dict = {
        "name": entry.name,
        "category": entry.category,
        "ability": entry.ability,
        "init": entry.init,
        "atk": entry.atk,
        "dfn": entry.dfn,
        "dam": entry.dam,
        "strength": entry.strength,
        "load": entry.load,
        "cost": entry.cost,
        "animal_only": entry.animal_only,
        "source": entry.source,
        "footnote": entry.footnote or None,
    }
    if entry.availability is not None:
        meta["availability"] = entry.availability
    if entry.damage_types:
        meta["damage_types"] = entry.damage_types
    if entry.damage_levels is not None:
        meta["damage_levels"] = entry.damage_levels
    meta["aliases"] = entry.aliases
    meta["tags"] = entry.tags
    return dump_frontmatter(meta)


def format_melee_weapon_markdown(entry: MeleeWeaponEntry) -> str:
    """Format full markdown document for a Melee Weapon note."""
    fm = format_melee_weapon_frontmatter(entry)
    cost_disp = entry.cost or "n/a"
    ability_disp = entry.ability_link or entry.ability

    header_parts = [
        "**Melee Weapon**",
        f"**Ability:** {ability_disp}",
        f"**Cost:** {cost_disp}",
    ]
    if entry.animal_only:
        header_parts.append("**Animal Only**")
    if entry.source and entry.source != "Definitive Edition":
        header_parts.append(f"**Source:** {entry.source}")

    callout_lines = [
        f"> [!metadata] {' | '.join(header_parts)}",
        (
            f"> - **Init:** {format_signed_stat(entry.init)} | "
            f"**Atk:** {format_signed_stat(entry.atk)} | "
            f"**Dfn:** {format_signed_stat(entry.dfn)} | "
            f"**Dam:** {format_signed_stat(entry.dam)}"
        ),
        (
            f"> - **Str:** {format_signed_stat(entry.strength)} | "
            f"**Load:** {format_signed_stat(entry.load, signed=False)}"
        ),
    ]
    if entry.footnote:
        callout_lines.append(f"> - **Note:** {entry.footnote}")

    callout = "\n".join(callout_lines)
    body = entry.body.strip()
    if body:
        return f"{fm}\n\n# {entry.name}\n\n{callout}\n\n{body}\n"
    return f"{fm}\n\n# {entry.name}\n\n{callout}\n"


def format_missile_weapon_frontmatter(entry: MissileWeaponEntry) -> str:
    """Format YAML frontmatter for a Missile Weapon note."""
    meta: dict = {
        "name": entry.name,
        "category": entry.category,
        "ability": entry.ability,
        "init": entry.init,
        "atk": entry.atk,
        "dfn": entry.dfn,
        "dam": entry.dam,
        "range": entry.range,
        "strength": entry.strength,
        "load": entry.load,
        "cost": entry.cost,
        "two_handed": entry.two_handed,
        "is_ammunition": entry.is_ammunition,
        "animal_only": entry.animal_only,
        "source": entry.source,
        "footnote": entry.footnote or None,
    }
    if entry.availability is not None:
        meta["availability"] = entry.availability
    if entry.damage_types:
        meta["damage_types"] = entry.damage_types
    if entry.damage_levels is not None:
        meta["damage_levels"] = entry.damage_levels
    meta["aliases"] = entry.aliases
    meta["tags"] = entry.tags
    return dump_frontmatter(meta)


def format_missile_weapon_markdown(entry: MissileWeaponEntry) -> str:
    """Format full markdown document for a Missile Weapon note."""
    fm = format_missile_weapon_frontmatter(entry)
    cost_disp = entry.cost or "n/a"
    ability_disp = entry.ability_link or entry.ability

    header_parts = [
        "**Missile Weapon**",
        f"**Ability:** {ability_disp}",
        f"**Cost:** {cost_disp}",
    ]
    if entry.is_ammunition:
        header_parts.append("**Ammunition**")
    if entry.animal_only:
        header_parts.append("**Animal Only**")
    if entry.source and entry.source != "Definitive Edition":
        header_parts.append(f"**Source:** {entry.source}")

    callout_lines = [
        f"> [!metadata] {' | '.join(header_parts)}",
        (
            f"> - **Init:** {format_signed_stat(entry.init)} | "
            f"**Atk:** {format_signed_stat(entry.atk)} | "
            f"**Dfn:** {format_signed_stat(entry.dfn)} | "
            f"**Dam:** {format_signed_stat(entry.dam)} | "
            f"**Range:** {format_signed_stat(entry.range, signed=False)}"
        ),
        (
            f"> - **Str:** {format_signed_stat(entry.strength)} | "
            f"**Load:** {format_signed_stat(entry.load, signed=False)}"
        ),
    ]
    if entry.footnote:
        callout_lines.append(f"> - **Note:** {entry.footnote}")

    callout = "\n".join(callout_lines)
    body = entry.body.strip()
    if body:
        return f"{fm}\n\n# {entry.name}\n\n{callout}\n\n{body}\n"
    return f"{fm}\n\n# {entry.name}\n\n{callout}\n"


def export_equipment(
    source_path: Path | str,
    output_dir: Path | str,
    *,
    supplements_dir: Path | str | None = None,
    include_supplements: bool = True,
) -> dict[str, int]:
    """Parse core rules (and optional supplements) and export Equipment notes and Bases."""
    source = Path(source_path)
    target_root = Path(output_dir)

    armor_dir = target_root / "equipment" / "armor"
    melee_dir = target_root / "equipment" / "melee-weapons"
    missile_dir = target_root / "equipment" / "missile-weapons"

    armor_dir.mkdir(parents=True, exist_ok=True)
    melee_dir.mkdir(parents=True, exist_ok=True)
    missile_dir.mkdir(parents=True, exist_ok=True)

    armor_entries, melee_entries, missile_entries = extract_equipment(source)
    supp_natural = []

    if include_supplements:
        from obsidian_ars_magica.supplement_equipment import extract_supplement_equipment

        supp_dir = Path(supplements_dir) if supplements_dir is not None else source.parent
        supp_armor, supp_melee, supp_missile, supp_natural = extract_supplement_equipment(
            supp_dir,
            de_armor=armor_entries,
            de_melee=melee_entries,
            de_missile=missile_entries,
        )
        armor_entries.extend(supp_armor)
        melee_entries.extend(supp_melee)
        missile_entries.extend(supp_missile)

    for armor in armor_entries:
        (armor_dir / armor.filename).write_text(
            format_armor_markdown(armor), encoding="utf-8"
        )

    for weapon in melee_entries:
        (melee_dir / weapon.filename).write_text(
            format_melee_weapon_markdown(weapon), encoding="utf-8"
        )

    for weapon in missile_entries:
        (missile_dir / weapon.filename).write_text(
            format_missile_weapon_markdown(weapon), encoding="utf-8"
        )

    if supp_natural:
        from obsidian_ars_magica.bases import generate_natural_weapons_base
        from obsidian_ars_magica.bestiary import format_natural_weapon_markdown

        natural_dir = target_root / "equipment" / "natural-weapons"
        natural_dir.mkdir(parents=True, exist_ok=True)
        for nw in supp_natural:
            (natural_dir / nw.filename).write_text(
                format_natural_weapon_markdown(nw), encoding="utf-8"
            )
        (target_root / "natural-weapons.base").write_text(
            generate_natural_weapons_base(), encoding="utf-8"
        )

    # Generate standalone .base database files at output root
    (target_root / "armor.base").write_text(generate_armor_base(), encoding="utf-8")
    (target_root / "melee-weapons.base").write_text(
        generate_melee_weapons_base(), encoding="utf-8"
    )
    (target_root / "missile-weapons.base").write_text(
        generate_missile_weapons_base(), encoding="utf-8"
    )

    counts: dict[str, int] = {
        "armor": len(armor_entries),
        "melee_weapons": len(melee_entries),
        "missile_weapons": len(missile_entries),
    }
    if supp_natural:
        counts["natural_weapons"] = len(supp_natural)
    return counts


__all__ = [
    "COST_CANONICAL",
    "NAME_EXPANSIONS",
    "WEAPON_ABILITY_CANONICAL",
    "export_equipment",
    "extract_equipment",
    "format_armor_frontmatter",
    "format_armor_markdown",
    "format_melee_weapon_frontmatter",
    "format_melee_weapon_markdown",
    "format_missile_weapon_frontmatter",
    "format_missile_weapon_markdown",
    "format_signed_stat",
    "normalize_cost",
    "normalize_equipment_name",
    "normalize_weapon_ability",
    "parse_equipment",
    "parse_stat_int",
    "parse_stat_num",
]

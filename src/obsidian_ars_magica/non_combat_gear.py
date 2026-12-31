# SPDX-License-Identifier: MIT
"""Extractor and formatter for Ars Magica 5e non-combat gear, Things of Virtue, and references."""

import re
from pathlib import Path

from obsidian_ars_magica.bases import (
    generate_alchemy_medicine_base,
    generate_things_of_virtue_base,
    generate_tools_gear_base,
    generate_vehicles_base,
)
from obsidian_ars_magica.formatters import dump_frontmatter, rewrite_local_links
from obsidian_ars_magica.models import (
    EquipmentReferenceEntry,
    FormulaItemEntry,
    GearEntry,
    ThingOfVirtueEntry,
    VehicleEntry,
)

# Source book filenames inside Ars-Magica-Open-License/reviewed/
GROGS_FILE = "Ars Magica 5e - Social - Grogs.md"
MYSTERIES_FILE = "Ars Magica 5e - The Mysteries (Revised).md"
HERMETIC_PROJECTS_FILE = "Ars Magica 5e - Magic - Hermetic Projects.md"
CITY_GUILD_FILE = "Ars Magica 5e - City & Guild.md"
COVENANTS_FILE = "Ars Magica 5e - Covenants.md"
ART_ACADEME_FILE = "Ars Magica 5e - Art & Academe.md"
HEDGE_MAGIC_FILE = "Ars Magica 5e - Magic - Hedge Magic (Revised).md"
ROP_MAGIC_FILE = "Ars Magica 5e - Realms of Power - Magic.md"
LEGENDS_OF_HERMES_FILE = "Ars Magica 5e - Legends of Hermes.md"
MYTHIC_LOCATIONS_FILE = "Ars Magica 5e - Mythic Locations.md"
CHURCH_FILE = "Ars Magica 5e - The Church.md"
SUNDERED_EAGLE_FILE = "Ars Magica 5e - The Sundered Eagle - The Theban Tribunal.md"
SOCIETATES_FILE = "Ars Magica 5e - Houses of Hermes - Societates.md"
LORDS_OF_MEN_FILE = "Ars Magica 5e - Lords of Men.md"

_WORD_NUMBERS: dict[str, int] = {
    "a": 1,
    "an": 1,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
}

_GEAR_NAME_OVERRIDES: dict[str, tuple[str, str]] = {
    "pole (at least 10 foot)": ("10-Foot Pole", "Pole (at least 10 foot)"),
    "whip or crop": ("Whip or Crop", "Whip or crop"),
    "astronomical tables": ("Astronomical Tables", "Astronomical tables"),
    "fine wine": ("Fine Wine", "Fine wine"),
    "flickering light": ("Flickering Light", "Flickering light"),
    "good clothing": ("Good Clothing", "Good clothing"),
    "guild badge": ("Guild Badge", "Guild badge"),
    "bird lime": ("Bird Lime", "Bird Lime"),
    "concealed blade": ("Concealed Blade", "Concealed blade"),
    "cantled saddle": ("Cantled Saddle", "Cantled saddle"),
    "flawless crystal": ("Flawless Crystal", "Flawless Crystal"),
}

_SHIP_INFO_MAP: dict[str, tuple[str, list[str]]] = {
    "small river ferry": ("Small River Ferry", []),
    "lighter": ("Lighter", []),
    "river barge": ("River Barge", []),
    "coastal buss, knarr, small cog": ("Coastal Buss", ["Knarr", "Small Cog"]),
    "medium cog, large nef": ("Medium Cog", ["Large Nef"]),
    "large merchant cog": ("Large Merchant Cog", []),
    "mediterranean grain barge": ("Mediterranean Grain Barge", []),
    "large mediterranean grain barge": ("Large Mediterranean Grain Barge", []),
}

_OBJECT_ALIASES: dict[str, list[str]] = {
    "bufonites": ["Toad Stone"],
    "ovum anguinum": ["Serpent's Egg"],
    "cornu ammonis": ["Horn of Ammon"],
    "glossopetrae": ["Stone Adder's Tongue"],
}

_HTML_COMMENT_OR_ANCHOR_RE = re.compile(r"<!--.*?-->|<a\s+[^>]*>.*?</a>", re.IGNORECASE)
_BR_RE = re.compile(r"<\s*br\s*/?\s*>", re.IGNORECASE)


def _strip_quote(line: str) -> str:
    return re.sub(r"^>\s?", "", line.rstrip())


def _is_page_artifact(line: str) -> bool:
    s = line.strip()
    return s.startswith(("<!--", "<a id=")) and _HTML_COMMENT_OR_ANCHOR_RE.sub("", s).strip() == ""


def _clean_text(text: str, source_stem: str | None = None) -> str:
    """Remove HTML page anchors and <br> tags, normalize blank lines, and rewrite local links."""
    cleaned_lines: list[str] = []
    for raw_line in text.splitlines():
        if _is_page_artifact(raw_line):
            continue
        line = _HTML_COMMENT_OR_ANCHOR_RE.sub("", raw_line)
        line = _BR_RE.sub("", line).rstrip()
        cleaned_lines.append(line)
    # Collapse 3+ consecutive blank lines down to a single blank line
    joined = "\n".join(cleaned_lines)
    joined = re.sub(r"\n{3,}", "\n\n", joined).strip()
    return rewrite_local_links(joined, source_stem=source_stem)


def _unwrap_blockquote_lines(lines: list[str]) -> list[str]:
    return [_strip_quote(ln) for ln in lines]


def _is_separator_row(cells: list[str]) -> bool:
    return bool(cells) and all(bool(c) and all(ch in "-: " for ch in c) for c in cells)


def _extract_blockquote_section(lines: list[str], heading_pattern: str) -> tuple[list[str], int]:
    """Return unwrapped lines of a blockquote section starting at ``heading_pattern``."""
    rx = re.compile(heading_pattern, re.IGNORECASE)
    for idx, ln in enumerate(lines):
        if ln.lstrip().startswith(">") and rx.search(_strip_quote(ln).strip()):
            block: list[str] = []
            for cur in lines[idx:]:
                if not cur.lstrip().startswith(">"):
                    break
                block.append(_strip_quote(cur))
            return block, idx + 1
    return [], 0


def _strip_leading_heading(lines: list[str], title: str) -> list[str]:
    """Drop a leading markdown heading if its text matches ``title`` (case-insensitive)."""
    idx = 0
    while idx < len(lines) and not lines[idx].strip():
        idx += 1
    if idx < len(lines):
        m = re.match(r"^#{1,6}\s+(.*)$", lines[idx].strip())
        if m and m.group(1).strip().lower() == title.strip().lower():
            idx += 1
            while idx < len(lines) and not lines[idx].strip():
                idx += 1
            return lines[idx:]
    return lines


def _normalize_heading_levels(text: str, target_top_level: int = 2) -> str:
    """Shift ATX markdown heading levels so the shallowest heading is ``target_top_level``."""
    lines = text.splitlines()
    levels = [
        len(m.group(1))
        for ln in lines
        if (m := re.match(r"^(#{1,6})\s+", ln.strip()))
    ]
    if not levels:
        return text
    delta = target_top_level - min(levels)
    if delta == 0:
        return text
    out: list[str] = []
    for ln in lines:
        m = re.match(r"^(\s*)(#{1,6})(\s+.*)$", ln)
        if m:
            new_lvl = min(6, max(2, len(m.group(2)) + delta))
            out.append(f"{m.group(1)}{'#' * new_lvl}{m.group(3)}")
        else:
            out.append(ln)
    return "\n".join(out)


def _merge_consecutive_same_header_tables(lines: list[str]) -> list[str]:
    """Merge consecutive Markdown tables separated only by blank lines/artifacts with identical headers."""
    result: list[str] = []
    i = 0
    n = len(lines)
    current_header: str | None = None

    while i < n:
        ln = lines[i]
        s = ln.strip()
        if s.startswith("|") and s.endswith("|"):
            if current_header is None:
                current_header = s
            result.append(ln)
            i += 1
            continue

        # Look ahead past blank lines and page artifacts to see if the next table repeats the header
        if current_header is not None and (not s or _is_page_artifact(ln)):
            j = i
            while j < n and (not lines[j].strip() or _is_page_artifact(lines[j])):
                j += 1
            if j < n and lines[j].strip() == current_header:
                # Skip the blank/artifact gap, the duplicate header row, and its separator row
                i = j + 1
                if i < n:
                    sep = lines[i].strip()
                    if sep.startswith("|") and _is_separator_row(
                        [c.strip() for c in sep.split("|")[1:-1]]
                    ):
                        i += 1
                continue

        current_header = None
        result.append(ln)
        i += 1

    return result


def _extract_section(
    lines: list[str],
    heading_pattern: str,
    *,
    stop_level: int = 3,
    skip_blockquotes: bool = False,
) -> tuple[list[str], int]:
    """Extract lines from a markdown heading until the next heading of <= ``stop_level``."""
    rx = re.compile(heading_pattern, re.IGNORECASE)
    start_idx: int | None = None
    for idx, ln in enumerate(lines):
        if rx.search(ln.strip()):
            start_idx = idx
            break
    if start_idx is None:
        return [], 0

    stop_re = re.compile(rf"^#{{1,{stop_level}}}\s+")
    collected: list[str] = []
    for ln in lines[start_idx + 1 :]:
        if stop_re.match(ln.strip()):
            break
        if skip_blockquotes and ln.lstrip().startswith(">"):
            continue
        collected.append(ln)
    return collected, start_idx + 1


# ---------------------------------------------------------------------------
# A. Tools & Gear (Social - Grogs & The Mysteries (Revised))
# ---------------------------------------------------------------------------


def _parse_tools_and_gear(supplements_dir: Path) -> list[GearEntry]:
    entries: list[GearEntry] = []

    grogs_path = supplements_dir / GROGS_FILE
    if grogs_path.exists():
        lines = grogs_path.read_text(encoding="utf-8").splitlines()
        block, start_line = _extract_blockquote_section(lines, r"^### Equipment Bonuses$")
        if block:
            header_skipped = False
            for offset, raw_ln in enumerate(block):
                s = raw_ln.strip()
                if not (s.startswith("|") and s.endswith("|")):
                    continue
                cells = [c.strip() for c in s.split("|")[1:-1]]
                if _is_separator_row(cells):
                    continue
                if not header_skipped:
                    header_skipped = True
                    continue
                if len(cells) < 3:
                    continue
                raw_item = cells[0].strip()
                disp, raw_clean = _GEAR_NAME_OVERRIDES.get(
                    raw_item.lower(), (raw_item.title() if raw_item.islower() else raw_item, raw_item)
                )
                ab_raw = cells[1].strip()
                ab_m = re.match(r"^([^(]+?)(?:\s*\(([^)]+)\))?$", ab_raw)
                ability = ab_m.group(1).strip() if ab_m else ab_raw
                specialty = ab_m.group(2).strip() if (ab_m and ab_m.group(2)) else None
                assistance = cells[2].strip()
                ef_mod = "-3 Ease Factor" if assistance.lower() == "major" else "-1 Ease Factor"
                spec_desc = f" ({specialty})" if specialty else ""
                body = (
                    f"Provides **{assistance}** equipment assistance ({ef_mod}) to "
                    f"**{ability}{spec_desc}** rolls when not essential to the task. "
                    "Only one equipment bonus may apply per roll "
                    f"([[sources/{grogs_path.stem}#equipment-bonuses|*Social: Grogs*, page 47]])."
                )
                gear_type = "Adventuring Gear" if disp in ("Rope", "10-Foot Pole", "Map") else "Tool"
                entries.append(
                    GearEntry(
                        name=disp,
                        raw_name=raw_clean,
                        gear_type=gear_type,
                        ability=ability,
                        specialty=specialty,
                        assistance=assistance,
                        bonus_note=ef_mod,
                        source="Social - Grogs",
                        body=body,
                        source_line=start_line + offset,
                    )
                )

        # Pulley and Lever / Crowbar from Encumbrance and Load
        enc_line = next(
            (i + 1 for i, ln in enumerate(lines) if "pulley to assist in lifting" in ln.lower()),
            0,
        )
        if enc_line:
            entries.append(
                GearEntry(
                    name="Pulley",
                    gear_type="Tool",
                    bonus_note="+3 effective Strength when lifting",
                    source="Social - Grogs",
                    body=(
                        "Using a pulley to assist in lifting a load adds +3 to the character's "
                        "effective Strength "
                        f"([[sources/{grogs_path.stem}#encumbrance-and-load|*Social: Grogs*, page 47]])."
                    ),
                    source_line=enc_line,
                )
            )
            entries.append(
                GearEntry(
                    name="Lever",
                    gear_type="Tool",
                    extra_aliases=["Crowbar"],
                    bonus_note="+3 effective Strength when pushing",
                    source="Social - Grogs",
                    body=(
                        "Using a lever (or crowbar) to assist in pushing a load adds +3 to the "
                        "character's effective Strength "
                        f"([[sources/{grogs_path.stem}#encumbrance-and-load|*Social: Grogs*, page 47]])."
                    ),
                    source_line=enc_line,
                )
            )

    # Alchemical Equipment from The Mysteries (Revised)
    myst_path = supplements_dir / MYSTERIES_FILE
    if myst_path.exists():
        lines = myst_path.read_text(encoding="utf-8").splitlines()
        block, start_line = _extract_blockquote_section(lines, r"^### Alchemical Equipment$")
        for offset, raw_ln in enumerate(block):
            s = raw_ln.strip()
            m = re.match(r"^\*\*([^*]+?):\*\*\s*(.*)$", s)
            if not m:
                continue
            name = m.group(1).strip()
            desc = _clean_text(m.group(2).strip(), source_stem=myst_path.stem)
            entries.append(
                GearEntry(
                    name=name,
                    gear_type="Alchemical Apparatus",
                    source="The Mysteries (Revised)",
                    body=desc,
                    source_line=start_line + offset,
                )
            )

    return entries


# ---------------------------------------------------------------------------
# B. Ships & Vehicles (Hermetic Projects, City & Guild, Covenants)
# ---------------------------------------------------------------------------


def _parse_ships_and_vehicles(supplements_dir: Path) -> list[VehicleEntry]:
    entries: list[VehicleEntry] = []

    hp_path = supplements_dir / HERMETIC_PROJECTS_FILE
    if hp_path.exists():
        lines = hp_path.read_text(encoding="utf-8").splitlines()
        block, start_line = _extract_blockquote_section(lines, r"^### Ship Sizes and Capacity$")
        knarr_prose = ""
        lighter_prose = ""
        river_barge_prose = ""
        cog_prose = ""
        buss_prose = ""
        nef_prose = ""
        for ln in lines:
            s = ln.strip()
            if s.startswith("The knarr is an open Scandinavian vessel"):
                knarr_prose = s
            elif s.startswith("Lighters are small vessels designed to take goods"):
                lighter_prose = s
            elif s.startswith("River barges are flat-bottomed"):
                river_barge_prose = s.split("The hulk is a blocky vessel", 1)[0].strip()
            elif s.startswith("The cog is a high-sided vessel"):
                buss_marker = "Smaller than the cog, the buss"
                var_marker = "Variations on the cog"
                nef_marker = "The nef fills the same role as the cog"
                if buss_marker in s and var_marker in s and nef_marker in s:
                    cog_main, rest = s.split(buss_marker, 1)
                    buss_part, rest2 = rest.split(var_marker, 1)
                    cog_var, nef_part = rest2.split(nef_marker, 1)
                    cog_prose = f"{cog_main.strip()} {var_marker}{cog_var.rstrip()}"
                    buss_prose = f"{buss_marker}{buss_part.rstrip()}"
                    nef_prose = f"{nef_marker}{nef_part.rstrip()}"
                else:
                    cog_prose = s

        lateen_note = (
            "Lateen-rigged ships typically require half as many crew again as square-rigged "
            "ships (already factored into Mediterranean grain barges)."
        )
        header_skipped = False
        for offset, raw_ln in enumerate(block):
            s = raw_ln.strip()
            if not (s.startswith("|") and s.endswith("|")):
                continue
            cells = [c.strip() for c in s.split("|")[1:-1]]
            if _is_separator_row(cells):
                continue
            if not header_skipped:
                header_skipped = True
                continue
            if len(cells) < 6:
                continue
            size_val = int(cells[0].replace("+", "").strip())
            capacity = cells[1].strip()
            crew = int(cells[2].strip())
            cost = cells[3].strip()
            dam_mod = int(cells[4].strip())
            example_raw = cells[5].strip()
            name, aliases = _SHIP_INFO_MAP.get(example_raw.lower(), (example_raw, []))

            body_parts = [f"Typical ship class encompassing: *{example_raw}*."]
            if name == "Lighter" and lighter_prose:
                body_parts.append(lighter_prose)
            elif name == "River Barge" and river_barge_prose:
                body_parts.append(river_barge_prose)
            elif name == "Coastal Buss":
                if buss_prose and cog_prose:
                    body_parts.append(f"{buss_prose} {cog_prose}")
                elif buss_prose:
                    body_parts.append(buss_prose)
                if knarr_prose:
                    body_parts.append(knarr_prose)
            elif name == "Medium Cog":
                if cog_prose:
                    body_parts.append(cog_prose)
                if nef_prose:
                    body_parts.append(nef_prose)
            elif name == "Large Merchant Cog" and cog_prose:
                body_parts.append(cog_prose)
            body_parts.append(lateen_note)
            body = _clean_text("\n\n".join(body_parts), source_stem=hp_path.stem)
            entries.append(
                VehicleEntry(
                    name=name,
                    raw_name=example_raw,
                    extra_aliases=aliases,
                    vehicle_type="Ship",
                    size=size_val,
                    capacity=capacity,
                    crew=crew,
                    cost=cost,
                    damage_modifier=dam_mod,
                    source="Magic - Hermetic Projects",
                    body=body,
                    source_line=start_line + offset,
                )
            )

    cg_path = supplements_dir / CITY_GUILD_FILE
    if cg_path.exists():
        lines = cg_path.read_text(encoding="utf-8").splitlines()
        in_price_list = False
        for idx, ln in enumerate(lines, 1):
            s = ln.strip()
            if s == "## Price List":
                in_price_list = True
                continue
            if in_price_list and s.startswith("# "):
                break
            if not in_price_list:
                continue
            m = re.match(r"^\|\s*(Cart|Wagon)\s*\|\s*([^|]+?)\s*\|$", s, re.IGNORECASE)
            if m:
                vname = m.group(1).strip().title()
                price = m.group(2).strip()
                if vname == "Cart":
                    body = (
                        "Standard two-wheeled medieval cart priced at 10 pennies "
                        f"([[sources/{cg_path.stem}#price-list|*City & Guild*, page 144]])."
                    )
                else:
                    body = (
                        "Standard four-wheeled medieval wagon priced at 20 pennies "
                        f"([[sources/{cg_path.stem}#price-list|*City & Guild*, page 144]]). "
                        "*Covenants* bulk price: 12 wagons for 1 pound; *City & Guild* craft "
                        "benchmark: 8 wagons per season."
                    )
                entries.append(
                    VehicleEntry(
                        name=vname,
                        vehicle_type="Land Vehicle",
                        cost=price,
                        source="City & Guild",
                        body=body,
                        source_line=idx,
                    )
                )

    cov_path = supplements_dir / COVENANTS_FILE
    if cov_path.exists():
        lines = cov_path.read_text(encoding="utf-8").splitlines()
        for idx, ln in enumerate(lines, 1):
            if "12 wagons, or one coach" in ln.lower():
                entries.append(
                    VehicleEntry(
                        name="Coach",
                        vehicle_type="Land Vehicle",
                        cost="1 pound",
                        source="Covenants",
                        body=(
                            "Passenger coach priced at 1 Mythic Pound in the *Covenants* bulk "
                            f"price list ([[sources/{cov_path.stem}#travel|*Covenants*, page 71]])."
                        ),
                        source_line=idx,
                    )
                )
                break

    return entries


# ---------------------------------------------------------------------------
# C. Alchemy & Medicine (Art & Academe & Hedge Magic)
# ---------------------------------------------------------------------------


def _parse_formula_entries_from_lines(
    lines: list[str],
    start_line_offset: int,
    *,
    formula_type: str,
    ability: str,
    param_label: str,
    source: str,
    source_stem: str,
    default_vis_per_5_levels: bool = False,
) -> list[FormulaItemEntry]:
    """Parse ``##### <Name>`` Reagent or Theriac blocks, skipping any embedded blockquotes."""
    entries: list[FormulaItemEntry] = []
    cur_name: str | None = None
    cur_line = 0
    cur_lines: list[str] = []

    def _flush() -> None:
        nonlocal cur_name, cur_lines
        if not cur_name:
            return
        level = 0
        parameter = ""
        vis_cost: str | None = None
        body_parts: list[str] = []

        for raw in cur_lines:
            if _is_page_artifact(raw):
                continue
            s = _BR_RE.sub("", _HTML_COMMENT_OR_ANCHOR_RE.sub("", raw)).strip()
            if not s:
                if body_parts and body_parts[-1] != "":
                    body_parts.append("")
                continue
            lvl_m = re.match(r"^(?:Reagent|Theriac)\s+Level\s+(\d+)$", s, re.IGNORECASE)
            if lvl_m:
                level = int(lvl_m.group(1))
                continue
            param_m = re.match(rf"^{re.escape(param_label)}:\s*(.+)$", s, re.IGNORECASE)
            if param_m:
                parameter = param_m.group(1).strip()
                continue
            body_parts.append(s)

        body = _clean_text("\n".join(body_parts), source_stem=source_stem)
        vis_m = re.search(
            r"requires\s+([^.]+\bvis\b[^.]*)\.",
            body,
            re.IGNORECASE,
        )
        if vis_m:
            vis_cost = vis_m.group(1).strip()
        elif default_vis_per_5_levels and level > 0:
            pawns = (level + 4) // 5
            unit = "pawn" if pawns == 1 else "pawns"
            vis_cost = f"{pawns} {unit} of Vim or appropriate Form vis per dose"

        is_poison = bool(
            formula_type == "Pharmaceutical Theriac"
            and re.search(r"\bthis poison\b", body, re.IGNORECASE)
        )
        entries.append(
            FormulaItemEntry(
                name=cur_name,
                category=formula_type,
                formula_type=formula_type,
                level=level,
                parameter=parameter,
                ability=ability,
                vis_cost=vis_cost,
                is_poison=is_poison,
                source=source,
                body=body,
                source_line=cur_line,
            )
        )
        cur_name = None
        cur_lines = []

    for idx, raw_ln in enumerate(lines):
        # Skip embedded sidebar blockquotes so Guidelines never leak into an item
        if raw_ln.lstrip().startswith(">"):
            continue
        s = raw_ln.strip()
        if s.startswith("##### "):
            _flush()
            cur_name = s[6:].strip()
            cur_line = start_line_offset + idx
            cur_lines = []
        elif cur_name is not None:
            cur_lines.append(raw_ln)

    _flush()
    return entries


def _parse_alchemy_and_medicine(supplements_dir: Path) -> list[FormulaItemEntry]:
    entries: list[FormulaItemEntry] = []

    aa_path = supplements_dir / ART_ACADEME_FILE
    if aa_path.exists():
        lines = aa_path.read_text(encoding="utf-8").splitlines()
        reag_lines, reag_start = _extract_section(
            lines, r"^### Example Reagents$", stop_level=3, skip_blockquotes=True
        )
        entries.extend(
            _parse_formula_entries_from_lines(
                reag_lines,
                reag_start + 1,
                formula_type="Alchemical Reagent",
                ability="Philosophiae",
                param_label="Alteration",
                source="Art & Academe",
                source_stem=aa_path.stem,
            )
        )

        ther_lines, ther_start = _extract_section(
            lines, r"^### Example Theriacs$", stop_level=3, skip_blockquotes=True
        )
        entries.extend(
            _parse_formula_entries_from_lines(
                ther_lines,
                ther_start + 1,
                formula_type="Pharmaceutical Theriac",
                ability="Medicine",
                param_label="Potency",
                source="Art & Academe",
                source_stem=aa_path.stem,
            )
        )

    hm_path = supplements_dir / HEDGE_MAGIC_FILE
    if hm_path.exists():
        lines = hm_path.read_text(encoding="utf-8").splitlines()
        block, start_line = _extract_blockquote_section(lines, r"^#### Example Reagents$")
        # Skip the heading line itself inside the unwrapped blockquote
        inner = block[1:] if block else []
        entries.extend(
            _parse_formula_entries_from_lines(
                inner,
                start_line + 1,
                formula_type="Alchemical Reagent",
                ability="Philosophiae",
                param_label="Alteration",
                source="Magic - Hedge Magic (Revised)",
                source_stem=hm_path.stem,
                default_vis_per_5_levels=True,
            )
        )

    return entries


# ---------------------------------------------------------------------------
# D. Things of Virtue (RoP: Magic, Legends of Hermes, Mythic Locations)
# ---------------------------------------------------------------------------


def _parse_vis_info(text: str) -> tuple[int | None, str | None]:
    m = re.search(
        r"\b(\d+|an?|one|two|three|four|five|six)\s+pawns?\s+of\s+"
        r"(?:Divinely-aligned\s+)?([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)(?:\s+[Dd]edicated)?\s+[Vv]is\b",
        text,
    )
    if not m:
        return None, None
    raw_count = m.group(1).lower()
    pawns = int(raw_count) if raw_count.isdigit() else _WORD_NUMBERS.get(raw_count)
    art = m.group(2).strip()
    return pawns, art


def _parse_sm_bonus_table(lines: list[str], heading_pattern: str) -> dict[str, list[str]]:
    block, _ = _extract_blockquote_section(lines, heading_pattern)
    bonuses: dict[str, list[str]] = {}
    for ln in block:
        m = re.match(r"^\*\*([^*]+?):\*\*\s*(.+)$", ln.strip())
        if m:
            key = m.group(1).strip().lower()
            parts = [p.strip() for p in m.group(2).split(",") if p.strip()]
            bonuses[key] = parts
    return bonuses


def _parse_things_of_virtue(supplements_dir: Path) -> list[ThingOfVirtueEntry]:
    entries: list[ThingOfVirtueEntry] = []

    # 1. Realms of Power - Magic (Herbs, Objects, Formed Stones, Trees of Virtue)
    ropm_path = supplements_dir / ROP_MAGIC_FILE
    if ropm_path.exists():
        lines = ropm_path.read_text(encoding="utf-8").splitlines()
        sm_map: dict[str, list[str]] = {}
        sm_map.update(
            _parse_sm_bonus_table(lines, r"^### Shape and Material Bonuses for Herbs of Virtue$")
        )
        sm_map.update(
            _parse_sm_bonus_table(lines, r"^### Shape and Material Bonuses for Objects of Virtue$")
        )

        sections = [
            (r"^### Herbs of Virtue$", "Herb of Virtue", 3),
            (r"^### Objects of Virtue$", "Object of Virtue", 3),
            (r"^### Formed Stones$", "Formed Stone", 3),
            (r"^### Trees of Virtue$", "Tree of Virtue", 3),
        ]
        for pat, item_type, stop_lvl in sections:
            sec_lines, start_ln = _extract_section(
                lines, pat, stop_level=stop_lvl, skip_blockquotes=True
            )
            cur_name: str | None = None
            cur_line = 0
            cur_lines: list[str] = []

            def _flush_tov(
                name: str | None,
                src_line: int,
                buf: list[str],
                item_type: str = item_type,
                stem: str = ropm_path.stem,
            ) -> None:
                if not name:
                    return
                body = _clean_text("\n".join(buf), source_stem=stem)
                pawns, art = _parse_vis_info(body)
                bonuses = sm_map.get(name.lower(), [])
                entries.append(
                    ThingOfVirtueEntry(
                        name=name,
                        virtue_item_type=item_type,
                        vis_pawns=pawns,
                        vis_art=art,
                        shape_material_bonuses=bonuses,
                        extra_aliases=list(_OBJECT_ALIASES.get(name.lower(), [])),
                        source="Realms of Power - Magic",
                        body=body,
                        source_line=src_line,
                    )
                )

            for offset, raw_ln in enumerate(sec_lines):
                s = raw_ln.strip()
                if s.startswith("#### "):
                    _flush_tov(cur_name, cur_line, cur_lines)
                    cur_name = None
                    cur_lines = []
                    title = s[5:].strip()
                    # Stop before the Animated Tree character stat block inside Trees of Virtue
                    if title.lower().startswith("character guide"):
                        break
                    cur_name = title
                    cur_line = start_ln + offset + 1
                elif cur_name is not None:
                    cur_lines.append(raw_ln)
            _flush_tov(cur_name, cur_line, cur_lines)

    # 2. Legends of Hermes (3 Herbs of Virtue)
    loh_path = supplements_dir / LEGENDS_OF_HERMES_FILE
    if loh_path.exists():
        lines = loh_path.read_text(encoding="utf-8").splitlines()
        sec_lines, start_ln = _extract_section(
            lines, r"^#### Enriched Herbs of Virtue$", stop_level=4, skip_blockquotes=True
        )
        cur_name = None
        cur_line = 0
        cur_lines = []

        def _flush_loh() -> None:
            nonlocal cur_name, cur_lines
            if not cur_name:
                return
            body = _clean_text("\n".join(cur_lines), source_stem=loh_path.stem)
            pawns, art = _parse_vis_info(body)
            entries.append(
                ThingOfVirtueEntry(
                    name=cur_name,
                    virtue_item_type="Herb of Virtue",
                    vis_pawns=pawns,
                    vis_art=art,
                    source="Legends of Hermes",
                    body=body,
                    source_line=cur_line,
                )
            )
            cur_name = None
            cur_lines = []

        for offset, raw_ln in enumerate(sec_lines):
            s = raw_ln.strip()
            if s.startswith("##### "):
                _flush_loh()
                cur_name = s[6:].strip()
                cur_line = start_ln + offset + 1
                cur_lines = []
            elif cur_name is not None:
                cur_lines.append(raw_ln)
        _flush_loh()

    # 3. Mythic Locations (Beech Tree, Poplar Tree, Truffles of Virtue)
    ml_path = supplements_dir / MYTHIC_LOCATIONS_FILE
    if ml_path.exists():
        lines = ml_path.read_text(encoding="utf-8").splitlines()
        ml_specs = [
            (r"^#### Beech Tree of Virtue$", "Beech Tree of Virtue", "Tree of Virtue", 4),
            (r"^#### Poplar Tree of Virtue$", "Poplar Tree of Virtue", "Tree of Virtue", 4),
            # Stop at level 5 so '##### Spell-like Creo Herbam Vis' does not leak in
            (r"^#### Truffles of Virtue$", "Truffles of Virtue", "Herb of Virtue", 5),
        ]
        for pat, name, item_type, stop_lvl in ml_specs:
            sec_lines, start_ln = _extract_section(
                lines, pat, stop_level=stop_lvl, skip_blockquotes=True
            )
            if not sec_lines:
                continue
            body = _clean_text("\n".join(sec_lines), source_stem=ml_path.stem)
            pawns, art = _parse_vis_info(body)
            entries.append(
                ThingOfVirtueEntry(
                    name=name,
                    virtue_item_type=item_type,
                    vis_pawns=pawns,
                    vis_art=art,
                    source="Mythic Locations",
                    body=body,
                    source_line=start_ln,
                )
            )

    return entries


# ---------------------------------------------------------------------------
# E. Equipment References & Tables (equipment/references/ — 10 notes)
# ---------------------------------------------------------------------------


def _parse_equipment_references(supplements_dir: Path) -> list[EquipmentReferenceEntry]:
    refs: list[EquipmentReferenceEntry] = []

    # 1. The Grog Pack + Encumbrance & Material Weights (Social - Grogs)
    grogs_path = supplements_dir / GROGS_FILE
    if grogs_path.exists():
        lines = grogs_path.read_text(encoding="utf-8").splitlines()
        pack, p_ln = _extract_blockquote_section(lines, r"^### The Grog Pack$")
        enc, _ = _extract_blockquote_section(lines, r"^### Expanded Encumbrance Table$")
        mat, _ = _extract_blockquote_section(lines, r"^### Weight of Common Materials$")
        if pack:
            pack_clean = _strip_leading_heading(pack, "The Grog Pack")
            parts = ["\n".join(pack_clean)]
            if enc:
                parts.append(_normalize_heading_levels("\n".join(enc), target_top_level=2))
            if mat:
                parts.append(_normalize_heading_levels("\n".join(mat), target_top_level=2))
            refs.append(
                EquipmentReferenceEntry(
                    name="The Grog Pack",
                    reference_type="Equipment Kit",
                    source="Social - Grogs",
                    body=_clean_text("\n\n".join(parts), source_stem=grogs_path.stem),
                    source_line=p_ln,
                )
            )

    # 2. Templar Equipment (The Church)
    church_path = supplements_dir / CHURCH_FILE
    if church_path.exists():
        lines = church_path.read_text(encoding="utf-8").splitlines()
        block, start_ln = _extract_blockquote_section(lines, r"^### Templar Equipment$")
        if block:
            cleaned_block = _strip_leading_heading(block, "Templar Equipment")
            refs.append(
                EquipmentReferenceEntry(
                    name="Templar Equipment",
                    reference_type="Equipment Kit",
                    source="The Church",
                    body=_clean_text(
                        _normalize_heading_levels("\n".join(cleaned_block), target_top_level=2),
                        source_stem=church_path.stem,
                    ),
                    source_line=start_ln,
                )
            )

    # 3 & 4. City & Guild: Prices of Goods + Personal Price List & Craft Benchmarks
    cg_path = supplements_dir / CITY_GUILD_FILE
    if cg_path.exists():
        lines = cg_path.read_text(encoding="utf-8").splitlines()
        pog_intro, _ = _extract_section(lines, r"^## Prices of Goods$", stop_level=2)
        g1, g1_ln = _extract_section(lines, r"^## Prices of Goods Table$", stop_level=2)
        g2, _ = _extract_section(lines, r"^## Prices of Goods Table, Continued$", stop_level=2)
        if g1:
            g1_clean = [
                ln
                for ln in g1
                if not ln.strip().lower().startswith("*continued on next page*")
                and not _is_page_artifact(ln)
            ]
            while g1_clean and not g1_clean[-1].strip():
                g1_clean.pop()
            # Merge data rows of continued table right into the first table
            g2_rows = [
                ln
                for ln in g2
                if ln.strip().startswith("|")
                and not _is_separator_row([c.strip() for c in ln.strip().split("|")[1:-1]])
                and not ln.strip().lower().startswith("| commodity |")
            ]
            merged_table = "\n".join(g1_clean) + ("\n" + "\n".join(g2_rows) if g2_rows else "")
            pog_parts: list[str] = []
            if pog_intro:
                pog_parts.append(
                    _normalize_heading_levels("\n".join(pog_intro).strip(), target_top_level=2)
                )
                pog_parts.append("## Prices of Goods Table\n\n" + merged_table.strip())
            else:
                pog_parts.append(merged_table.strip())
            refs.append(
                EquipmentReferenceEntry(
                    name="Prices of Goods",
                    reference_type="Price List",
                    source="City & Guild",
                    body=_clean_text("\n\n".join(pog_parts), source_stem=cg_path.stem),
                    source_line=g1_ln,
                )
            )

        pl, pl_ln = _extract_section(lines, r"^## Price List$", stop_level=2)
        craft, _ = _extract_section(
            lines,
            r"^#### Standard Quality Items Constructed in a Season$",
            stop_level=4,
            skip_blockquotes=True,
        )
        if pl:
            pl_merged = _merge_consecutive_same_header_tables(pl)
            parts = ["\n".join(pl_merged)]
            if craft:
                parts.append(
                    "## Standard Quality Items Constructed in a Season\n\n" + "\n".join(craft)
                )
            refs.append(
                EquipmentReferenceEntry(
                    name="Personal Price List and Craft Benchmarks",
                    reference_type="Price List",
                    source="City & Guild",
                    body=_clean_text("\n\n".join(parts), source_stem=cg_path.stem),
                    source_line=pl_ln,
                )
            )

    # 5 & 6. Covenants: Covenant Price List + Writing and Laboratory Equipment
    cov_path = supplements_dir / COVENANTS_FILE
    if cov_path.exists():
        lines = cov_path.read_text(encoding="utf-8").splitlines()
        cpl, cpl_ln = _extract_section(lines, r"^## Price List$", stop_level=1)
        if cpl:
            refs.append(
                EquipmentReferenceEntry(
                    name="Covenant Price List",
                    reference_type="Price List",
                    source="Covenants",
                    body=_clean_text(
                        _normalize_heading_levels("\n".join(cpl), target_top_level=2),
                        source_stem=cov_path.stem,
                    ),
                    source_line=cpl_ln,
                )
            )

        w_eq, w_ln = _extract_section(
            lines, r"^#### Writing Equipment$", stop_level=3, skip_blockquotes=True
        )
        l_eq, _ = _extract_section(
            lines, r"^### Laboratory Equipment$", stop_level=3, skip_blockquotes=True
        )
        if w_eq or l_eq:
            parts = []
            if w_eq:
                parts.append("## Writing Equipment\n\n" + "\n".join(w_eq))
            if l_eq:
                parts.append("## Laboratory Equipment\n\n" + "\n".join(l_eq))
            refs.append(
                EquipmentReferenceEntry(
                    name="Writing and Laboratory Equipment",
                    reference_type="Apparatus Reference",
                    source="Covenants",
                    body=_clean_text("\n\n".join(parts), source_stem=cov_path.stem),
                    source_line=w_ln,
                )
            )

    # 7. Mediterranean Ships (The Sundered Eagle)
    se_path = supplements_dir / SUNDERED_EAGLE_FILE
    if se_path.exists():
        lines = se_path.read_text(encoding="utf-8").splitlines()
        ms, ms_ln = _extract_section(lines, r"^### Mediterranean Ships$", stop_level=2)
        if ms:
            refs.append(
                EquipmentReferenceEntry(
                    name="Mediterranean Ships",
                    reference_type="Vessel Reference",
                    source="The Sundered Eagle",
                    body=_clean_text("\n".join(ms), source_stem=se_path.stem),
                    source_line=ms_ln,
                )
            )

    # 8. Ligatures (Art & Academe)
    aa_path = supplements_dir / ART_ACADEME_FILE
    if aa_path.exists():
        lines = aa_path.read_text(encoding="utf-8").splitlines()
        lig, lig_ln = _extract_section(
            lines, r"^## Ligatures$", stop_level=2, skip_blockquotes=True
        )
        lig_tbl, _ = _extract_blockquote_section(lines, r"^### Ligature Bonus Table$")
        if lig:
            parts = ["\n".join(lig)]
            if lig_tbl:
                parts.append(_normalize_heading_levels("\n".join(lig_tbl), target_top_level=2))
            refs.append(
                EquipmentReferenceEntry(
                    name="Ligatures",
                    reference_type="Consumable Rules",
                    source="Art & Academe",
                    body=_clean_text("\n\n".join(parts), source_stem=aa_path.stem),
                    source_line=lig_ln,
                )
            )

    # 9. Mythic Herbalism Concoctions (HoH: Societates)
    soc_path = supplements_dir / SOCIETATES_FILE
    if soc_path.exists():
        lines = soc_path.read_text(encoding="utf-8").splitlines()
        mh_intro, mh_intro_ln = _extract_section(
            lines,
            r"^#### Major Supernatural Virtue: Mythic Herbalism$",
            stop_level=4,
            skip_blockquotes=True,
        )
        mh_tbl, mh_ln = _extract_blockquote_section(
            lines, r"^### Mythic Herbalism Ease Factor Table$"
        )
        if mh_intro or mh_tbl:
            mh_parts: list[str] = []
            if mh_intro:
                mh_clean = [
                    ln for ln in mh_intro if not ln.strip().startswith("**Specialties")
                ]
                mh_parts.append("\n".join(mh_clean).strip())
            if mh_tbl:
                mh_parts.append(_normalize_heading_levels("\n".join(mh_tbl), target_top_level=2))
            refs.append(
                EquipmentReferenceEntry(
                    name="Mythic Herbalism Concoctions",
                    reference_type="Consumable Rules",
                    source="Houses of Hermes - Societates",
                    body=_clean_text("\n\n".join(mh_parts), source_stem=soc_path.stem),
                    source_line=mh_intro_ln or mh_ln,
                )
            )

    # 10. Kennels, Mews, Stables, and Siege Supplies (Lords of Men)
    lom_path = supplements_dir / LORDS_OF_MEN_FILE
    if lom_path.exists():
        lines = lom_path.read_text(encoding="utf-8").splitlines()
        kms, kms_ln = _extract_blockquote_section(lines, r"^### Kennels, Mews, and Stables Tables$")
        sup, _ = _extract_section(lines, r"^#### Supplies$", stop_level=3)
        if kms or sup:
            parts = []
            if kms:
                parts.append(_normalize_heading_levels("\n".join(kms), target_top_level=2))
            if sup:
                parts.append("## Siege Supplies\n\n" + "\n".join(sup))
            refs.append(
                EquipmentReferenceEntry(
                    name="Kennels, Mews, Stables, and Siege Supplies",
                    reference_type="Establishment Reference",
                    source="Lords of Men",
                    body=_clean_text("\n\n".join(parts), source_stem=lom_path.stem),
                    source_line=kms_ln,
                )
            )

    return refs


# ---------------------------------------------------------------------------
# Formatters
# ---------------------------------------------------------------------------


def format_gear_frontmatter(entry: GearEntry) -> str:
    return dump_frontmatter({
        "name": entry.name,
        "category": entry.category,
        "gear_type": entry.gear_type,
        "ability": entry.ability,
        "specialty": entry.specialty,
        "assistance": entry.assistance,
        "bonus_note": entry.bonus_note,
        "source": entry.source,
        "aliases": entry.aliases,
        "tags": entry.tags,
    })


def format_gear_markdown(entry: GearEntry) -> str:
    fm = format_gear_frontmatter(entry)
    header = [f"**{entry.gear_type}**", f"**Source:** {entry.source}"]
    callout_lines = [f"> [!metadata] {' | '.join(header)}"]
    if entry.ability:
        ab_disp = entry.ability_link or entry.ability
        spec = f" ({entry.specialty})" if entry.specialty else ""
        detail = f"**Ability:** {ab_disp}{spec}"
        if entry.assistance:
            detail += f" | **Assistance:** {entry.assistance}"
        callout_lines.append(f"> - {detail}")
    if entry.bonus_note:
        callout_lines.append(f"> - **Bonus:** {entry.bonus_note}")
    callout = "\n".join(callout_lines)
    body = entry.body.strip()
    return f"{fm}\n\n# {entry.name}\n\n{callout}\n\n{body}\n" if body else f"{fm}\n\n# {entry.name}\n\n{callout}\n"


def format_vehicle_frontmatter(entry: VehicleEntry) -> str:
    return dump_frontmatter({
        "name": entry.name,
        "category": entry.category,
        "vehicle_type": entry.vehicle_type,
        "size": entry.size,
        "capacity": entry.capacity,
        "crew": entry.crew,
        "cost": entry.cost,
        "damage_modifier": entry.damage_modifier,
        "source": entry.source,
        "aliases": entry.aliases,
        "tags": entry.tags,
    })


def format_vehicle_markdown(entry: VehicleEntry) -> str:
    fm = format_vehicle_frontmatter(entry)
    header = [f"**{entry.vehicle_type}**", f"**Source:** {entry.source}"]
    if entry.cost:
        header.insert(1, f"**Cost:** {entry.cost}")
    callout_lines = [f"> [!metadata] {' | '.join(header)}"]
    stats: list[str] = []
    if entry.size is not None:
        stats.append(f"**Size:** +{entry.size}" if entry.size > 0 else f"**Size:** {entry.size}")
    if entry.capacity:
        stats.append(f"**Capacity:** {entry.capacity}")
    if entry.crew is not None:
        stats.append(f"**Crew:** {entry.crew}")
    if entry.damage_modifier is not None:
        stats.append(f"**Damage Mod:** {entry.damage_modifier}")
    if stats:
        callout_lines.append(f"> - {' | '.join(stats)}")
    callout = "\n".join(callout_lines)
    body = entry.body.strip()
    return f"{fm}\n\n# {entry.name}\n\n{callout}\n\n{body}\n" if body else f"{fm}\n\n# {entry.name}\n\n{callout}\n"


def format_formula_item_frontmatter(entry: FormulaItemEntry) -> str:
    return dump_frontmatter({
        "name": entry.name,
        "category": entry.category,
        "formula_type": entry.formula_type,
        "level": entry.level,
        "parameter": entry.parameter,
        "ability": entry.ability,
        "vis_cost": entry.vis_cost,
        "is_poison": entry.is_poison,
        "source": entry.source,
        "aliases": entry.aliases,
        "tags": entry.tags,
    })


def format_formula_item_markdown(entry: FormulaItemEntry) -> str:
    fm = format_formula_item_frontmatter(entry)
    param_label = "Alteration" if "reagent" in entry.formula_type.lower() else "Potency"
    header = [
        f"**{entry.formula_type}**",
        f"**Level:** {entry.level}",
        f"**Ability:** {entry.ability_link}",
        f"**Source:** {entry.source}",
    ]
    if entry.is_poison:
        header.insert(2, "**Poison**")
    callout_lines = [
        f"> [!metadata] {' | '.join(header)}",
        f"> - **{param_label}:** {entry.parameter}",
    ]
    if entry.vis_cost:
        callout_lines.append(f"> - **Vis Cost:** {entry.vis_cost}")
    callout = "\n".join(callout_lines)
    body = entry.body.strip()
    return f"{fm}\n\n# {entry.name}\n\n{callout}\n\n{body}\n" if body else f"{fm}\n\n# {entry.name}\n\n{callout}\n"


def format_thing_of_virtue_frontmatter(entry: ThingOfVirtueEntry) -> str:
    return dump_frontmatter({
        "name": entry.name,
        "category": entry.category,
        "virtue_item_type": entry.virtue_item_type,
        "vis_pawns": entry.vis_pawns,
        "vis_art": entry.vis_art,
        "shape_material_bonuses": entry.shape_material_bonuses,
        "source": entry.source,
        "aliases": entry.aliases,
        "tags": entry.tags,
    })


def format_thing_of_virtue_markdown(entry: ThingOfVirtueEntry) -> str:
    fm = format_thing_of_virtue_frontmatter(entry)
    header = [f"**{entry.virtue_item_type}**", f"**Source:** {entry.source}"]
    callout_lines = [f"> [!metadata] {' | '.join(header)}"]
    if entry.vis_pawns is not None and entry.vis_art:
        unit = "pawn" if entry.vis_pawns == 1 else "pawns"
        callout_lines.append(f"> - **Vis:** {entry.vis_pawns} {unit} of {entry.vis_art} vis")
    if entry.shape_material_bonuses:
        callout_lines.append(
            f"> - **Shape & Material:** {', '.join(entry.shape_material_bonuses)}"
        )
    callout = "\n".join(callout_lines)
    body = entry.body.strip()
    return f"{fm}\n\n# {entry.name}\n\n{callout}\n\n{body}\n" if body else f"{fm}\n\n# {entry.name}\n\n{callout}\n"


def format_equipment_reference_frontmatter(entry: EquipmentReferenceEntry) -> str:
    return dump_frontmatter({
        "name": entry.name,
        "category": entry.category,
        "reference_type": entry.reference_type,
        "source": entry.source,
        "aliases": entry.aliases,
        "tags": entry.tags,
    })


def format_equipment_reference_markdown(entry: EquipmentReferenceEntry) -> str:
    fm = format_equipment_reference_frontmatter(entry)
    callout = f"> [!metadata] **{entry.reference_type}** | **Source:** {entry.source}"
    body = entry.body.strip()
    return f"{fm}\n\n# {entry.name}\n\n{callout}\n\n{body}\n" if body else f"{fm}\n\n# {entry.name}\n\n{callout}\n"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def extract_non_combat_gear(
    supplements_dir: Path | str,
) -> tuple[
    list[GearEntry],
    list[VehicleEntry],
    list[FormulaItemEntry],
    list[ThingOfVirtueEntry],
    list[EquipmentReferenceEntry],
]:
    """Extract non-combat gear, ships/vehicles, alchemy/medicine, Things of Virtue, and references."""
    supp_dir = Path(supplements_dir)
    if not supp_dir.exists():
        return [], [], [], [], []
    gear = _parse_tools_and_gear(supp_dir)
    vehicles = _parse_ships_and_vehicles(supp_dir)
    formulae = _parse_alchemy_and_medicine(supp_dir)
    tov = _parse_things_of_virtue(supp_dir)
    refs = _parse_equipment_references(supp_dir)
    return gear, vehicles, formulae, tov, refs


def export_non_combat_gear(
    supplements_dir: Path | str,
    output_dir: Path | str,
) -> dict[str, int]:
    """Export non-combat gear, Things of Virtue, reference notes, and standalone .base files."""
    target_root = Path(output_dir)
    gear, vehicles, formulae, tov, refs = extract_non_combat_gear(supplements_dir)

    if gear:
        d = target_root / "equipment" / "tools-and-gear"
        d.mkdir(parents=True, exist_ok=True)
        for item in gear:
            (d / item.filename).write_text(format_gear_markdown(item), encoding="utf-8")
        (target_root / "tools-and-gear.base").write_text(
            generate_tools_gear_base(), encoding="utf-8"
        )

    if vehicles:
        d = target_root / "equipment" / "ships-and-vehicles"
        d.mkdir(parents=True, exist_ok=True)
        for item in vehicles:
            (d / item.filename).write_text(format_vehicle_markdown(item), encoding="utf-8")
        (target_root / "ships-and-vehicles.base").write_text(
            generate_vehicles_base(), encoding="utf-8"
        )

    if formulae:
        d = target_root / "equipment" / "alchemy-and-medicine"
        d.mkdir(parents=True, exist_ok=True)
        for item in formulae:
            (d / item.filename).write_text(format_formula_item_markdown(item), encoding="utf-8")
        (target_root / "alchemy-and-medicine.base").write_text(
            generate_alchemy_medicine_base(), encoding="utf-8"
        )

    if tov:
        d = target_root / "equipment" / "things-of-virtue"
        d.mkdir(parents=True, exist_ok=True)
        for item in tov:
            (d / item.filename).write_text(
                format_thing_of_virtue_markdown(item), encoding="utf-8"
            )
        (target_root / "things-of-virtue.base").write_text(
            generate_things_of_virtue_base(), encoding="utf-8"
        )

    if refs:
        d = target_root / "equipment" / "references"
        d.mkdir(parents=True, exist_ok=True)
        for item in refs:
            (d / item.filename).write_text(
                format_equipment_reference_markdown(item), encoding="utf-8"
            )

    return {
        "tools_and_gear": len(gear),
        "ships_and_vehicles": len(vehicles),
        "alchemy_and_medicine": len(formulae),
        "things_of_virtue": len(tov),
        "references": len(refs),
    }


__all__ = [
    "export_non_combat_gear",
    "extract_non_combat_gear",
    "format_equipment_reference_frontmatter",
    "format_equipment_reference_markdown",
    "format_formula_item_frontmatter",
    "format_formula_item_markdown",
    "format_gear_frontmatter",
    "format_gear_markdown",
    "format_thing_of_virtue_frontmatter",
    "format_thing_of_virtue_markdown",
    "format_vehicle_frontmatter",
    "format_vehicle_markdown",
]

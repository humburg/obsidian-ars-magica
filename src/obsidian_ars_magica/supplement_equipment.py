# SPDX-License-Identifier: MIT
"""Extractor for Ars Magica 5e supplement equipment, natural weapons, and weapon abilities.

Enforces precedence:
    Definitive Edition > Lords of Men > earlier supplements (Covenants, Ancient Magic, etc.)

All animal-specific gear (such as horse/wolf barding) is explicitly marked with
``animal_only=True`` and ``armor_type="Barding"``.
"""

import re
from pathlib import Path

from obsidian_ars_magica.formatters import rewrite_local_links
from obsidian_ars_magica.models import (
    AbilityEntry,
    ArmorEntry,
    MeleeWeaponEntry,
    MissileWeaponEntry,
    NaturalWeaponEntry,
)

# Source book filenames inside Ars-Magica-Open-License/reviewed/
LORDS_OF_MEN_FILE = "Ars Magica 5e - Lords of Men.md"
ANCIENT_MAGIC_FILE = "Ars Magica 5e - Magic - Ancient Magic.md"
RIVAL_MAGIC_FILE = "Ars Magica 5e - Magic - Rival Magic.md"
HERMETIC_PROJECTS_FILE = "Ars Magica 5e - Magic - Hermetic Projects.md"
SUNDERED_EAGLE_FILE = "Ars Magica 5e - The Sundered Eagle - The Theban Tribunal.md"
MAGI_OF_HERMES_FILE = "Ars Magica 5e - Magi of Hermes.md"
ROP_FAERIE_FILE = "Ars Magica 5e - Realms of Power - Faerie.md"
BETWEEN_SAND_SEA_FILE = "Ars Magica 5e - Between Sand & Sea - Mythic Africa.md"
LANDS_OF_NILE_FILE = "Ars Magica 5e - Lands of the Nile - Egypt, Ethiopia & Nubia.md"
COVENANTS_FILE = "Ars Magica 5e - Covenants.md"
FAITH_FLAME_FILE = "Ars Magica 5e - Faith & Flame - The Provencal Tribunal.md"
ROP_MAGIC_FILE = "Ars Magica 5e - Realms of Power - Magic.md"

# DE canonical equivalence maps (lowercased supplement label -> DE canonical name)
DE_ARMOR_ALIASES: dict[str, str] = {
    "padded": "Quilted/Fur",
    "quilted/fur": "Quilted/Fur",
    "heavy leather": "Heavy Leather",
    "reinforced": "Metal Reinforced Leather",
    "metal reinf leather": "Metal Reinforced Leather",
    "metal reinf. leather": "Metal Reinforced Leather",
    "metal reinforced leather": "Metal Reinforced Leather",
    "rigid scale": "Leather Scale",
    "leather scale": "Leather Scale",
    "metal scale": "Metal Scale",
    "mail": "Chain Mail",
    "chain mail": "Chain Mail",
}

DE_MELEE_ALIASES: dict[str, str] = {
    "unarmed": "Fist",
    "spear": "Short Spear",
    "polearm": "Pole Arm",
    "buckler": "Buckler Shield",
    "shield, buckler": "Buckler Shield",
    "shield, round": "Round Shield",
    "shield, heater": "Heater Shield",
    "sword, short": "Short Sword",
    "sword, long": "Long Sword",
    "sword, great": "Great Sword",
    "spear, long": "Long Spear",
}

DE_MISSILE_ALIASES: dict[str, str] = {
    "bow": "Short Bow",
    "bow, short": "Short Bow",
    "bow, long": "Long Bow",
    "axe, throwing": "Throwing Axe",
}

# Explicit display names for Guan / supplement items where generic comma inversion is awkward
SUPPLEMENT_NAME_OVERRIDES: dict[str, str] = {
    "cap, iron": "Iron Cap",
    "helmet, open": "Open Helmet",
    "boiled-leather greaves": "Boiled-Leather Greaves",
    "plate jambes": "Plate Jambes",
    "plate-and-mail jambes": "Plate-and-Mail Jambes",
    "battle axe (stone-bladed)": "Stone-Bladed Battle Axe",
    "mace (club studded with stone)": "Stone-Studded Mace",
    "dueling stick, short": "Short Dueling Stick",
    "dueling stick, medium": "Medium Dueling Stick",
    "dueling stick, long": "Long Dueling Stick",
    "threshing flail (stone head on leather thongs)": "Stone Threshing Flail",
    "tabona (obsidian knife)": "Tabona",
    "javelin (stone-headed)": "Stone-Headed Javelin",
    "rock, sharpened": "Sharpened Rock",
    "rock (sharpened)": "Sharpened Rock",
    "arbalest, heavy": "Heavy Arbalest",
    "arrow, normal": "Normal Arrow",
    "arrow, armor-piercing": "Armor-Piercing Arrow",
    "arrow, blunt": "Blunt Arrow",
    "arrow, flaming": "Flaming Arrow",
    "arrow, signal": "Signal Arrow",
    "shield, infantry": "Infantry Shield",
    "sword, bastard": "Bastard Sword",
}

DAMAGE_TYPE_MAP: dict[str, str] = {
    "c": "Crushing",
    "p": "Piercing",
    "s": "Slashing",
}

BODY_ARMOR_COST_BY_NAME: dict[str, str] = {
    "boiled leather": "Inexpensive",
    "plate": "Expensive",
    "plate and mail": "Expensive",
}

_COST_MAP: dict[str, str] = {
    "inexp": "Inexpensive",
    "inexpensive": "Inexpensive",
    "std": "Standard",
    "standard": "Standard",
    "exp": "Expensive",
    "expensive": "Expensive",
}

_ABILITY_MAP: dict[str, str] = {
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


def _strip_quote(line: str) -> str:
    return re.sub(r"^>\s*", "", line.strip())


def _normalize_dashes(value: str) -> str:
    return value.replace("\u2013", "-").replace("\u2014", "-").replace("\u2212", "-")


def _clean_raw_name(raw: str) -> tuple[str, int]:
    """Strip trailing footnote asterisks (escaped or unescaped) and collapse whitespace."""
    stripped = raw.strip()
    m = re.search(r"((?:\\?\*)+)\s*$", stripped)
    stars = 0
    if m:
        stars = m.group(1).count("*")
        stripped = stripped[: m.start()].strip()
    return re.sub(r"\s+", " ", stripped), stars


def _display_name(raw_name: str) -> tuple[str, str, int]:
    """Return (display_name, clean_raw_name, star_count) for a supplement equipment row."""
    clean, stars = _clean_raw_name(raw_name)
    override = SUPPLEMENT_NAME_OVERRIDES.get(clean.lower())
    if override:
        return override, clean, stars
    if "," in clean:
        base, mod = [p.strip() for p in clean.split(",", 1)]
        if base and mod:
            return f"{mod} {base}", clean, stars
    return clean, clean, stars


def _parse_num(raw_value: str) -> tuple[int | float | None, int]:
    """Parse an int or float stat cell, returning (number_or_None, trailing_star_count)."""
    cleaned = raw_value.strip()
    m = re.search(r"((?:\\?\*)+)\s*$", cleaned)
    stars = 0
    if m:
        stars = m.group(1).count("*")
        cleaned = cleaned[: m.start()].strip()
    cleaned = _normalize_dashes(cleaned).lstrip("+").strip()
    if not cleaned or cleaned.lower() == "n/a":
        return None, stars
    num = float(cleaned)
    return (int(num) if num.is_integer() else num), stars


def _parse_int(raw_value: str) -> tuple[int | None, int]:
    val, stars = _parse_num(raw_value)
    if val is None:
        return None, stars
    return int(val), stars


def _norm_cost(raw_value: str) -> str | None:
    cleaned = raw_value.strip().rstrip(".").lower()
    if not cleaned or cleaned == "n/a" or cleaned in ("*", r"\*"):
        return None
    # Handle annotations such as "Expensive (late medieval only)"
    for key, canonical in _COST_MAP.items():
        if cleaned == key or cleaned.startswith(f"{key} "):
            return canonical
    return raw_value.strip()


def _norm_ability(raw_value: str) -> str:
    return _ABILITY_MAP.get(raw_value.strip().lower(), raw_value.strip())


def _parse_damage_types(raw_value: str) -> list[str]:
    cleaned = raw_value.strip()
    if not cleaned or cleaned.lower() == "n/a":
        return []
    result: list[str] = []
    for part in re.split(r"[,/]", cleaned):
        code = part.strip().lower()
        if code in DAMAGE_TYPE_MAP:
            result.append(DAMAGE_TYPE_MAP[code])
    return result


def _is_separator_row(cells: list[str]) -> bool:
    return bool(cells) and all(bool(c) and all(ch in "-: " for ch in c) for c in cells)


def _find_table_after_heading(
    lines: list[str],
    heading_pattern: str,
    *,
    start_idx: int = 0,
    end_idx: int | None = None,
    skip_header_rows: int = 1,
) -> tuple[list[tuple[int, list[str]]], dict[int, str], int]:
    """Locate a heading matching ``heading_pattern`` and parse the first table after it.

    Returns ``(data_rows, footnotes, table_end_idx)``.
    """
    limit = end_idx if end_idx is not None else len(lines)
    rx = re.compile(heading_pattern, re.IGNORECASE)
    head_idx: int | None = None
    for idx in range(start_idx, limit):
        if rx.search(_strip_quote(lines[idx])):
            head_idx = idx
            break
    if head_idx is None:
        return [], {}, start_idx

    raw_rows: list[tuple[int, list[str]]] = []
    in_table = False
    table_end = head_idx + 1
    for idx in range(head_idx + 1, limit):
        s = _strip_quote(lines[idx])
        if s.startswith("|") and s.endswith("|"):
            in_table = True
            cells = [c.strip() for c in s.split("|")[1:-1]]
            raw_rows.append((idx + 1, cells))
            table_end = idx + 1
        elif in_table:
            break

    data_rows: list[tuple[int, list[str]]] = []
    header_seen = 0
    for line_num, cells in raw_rows:
        if _is_separator_row(cells):
            continue
        if header_seen < skip_header_rows:
            header_seen += 1
            continue
        data_rows.append((line_num, cells))

    # Parse asterisk footnotes immediately after the table
    footnotes: dict[int, str] = {}
    for idx in range(table_end, limit):
        s = _strip_quote(lines[idx])
        if not s:
            continue
        if s.startswith("#"):
            break
        if s.startswith("**") and not re.match(r"^(?:\\?\*)+(?:\s+)", s):
            break
        fn_m = re.match(r"^((?:\\?\*)+)\s+(.*)$", s)
        if fn_m:
            star_count = fn_m.group(1).count("*")
            fn_text = re.sub(r"<\s*br\s*/?\s*>", "", fn_m.group(2)).strip()
            footnotes[star_count] = fn_text

    return data_rows, footnotes, table_end


def _parse_bold_descriptions(
    lines: list[str],
    heading_pattern: str,
    *,
    stop_patterns: tuple[str, ...] = ("#",),
) -> dict[str, str]:
    """Parse ``**Name:** description`` entries beneath a section heading."""
    rx = re.compile(heading_pattern, re.IGNORECASE)
    start: int | None = None
    for idx, ln in enumerate(lines):
        if rx.search(_strip_quote(ln)):
            start = idx + 1
            break
    if start is None:
        return {}

    descriptions: dict[str, str] = {}
    for idx in range(start, len(lines)):
        s = _strip_quote(lines[idx])
        if not s or s.startswith("<!--"):
            continue
        if any(s.startswith(p) for p in stop_patterns):
            break
        m = re.match(r"^\*\*([^*]+?):\*\*\s*(.*)$", s)
        if m:
            raw_k = m.group(1).strip()
            text = m.group(2).strip()
            disp, clean, _ = _display_name(raw_k)
            descriptions[clean.lower()] = text
            descriptions[disp.lower()] = text
    return descriptions


def _parse_lords_of_men_armor(
    text: str,
    source_stem: str,
    de_armor_keys: set[str],
) -> list[ArmorEntry]:
    """Extract new Body Armors, Surcoats/Greaves, and Helmets from Lords of Men."""
    lines = text.splitlines()
    entries: list[ArmorEntry] = []

    glossary = _parse_bold_descriptions(lines, r"^### Glossary of Armor Terms$")

    # Prose material bullets
    mat_prose: dict[str, str] = {}
    for idx, ln in enumerate(lines):
        s = ln.strip()
        if s.startswith("- Boiled leather "):
            mat_prose["boiled leather"] = s[2:].strip()
        elif s.startswith("- Plate armor "):
            mat_prose["plate"] = s[2:].strip()
        elif s.startswith("- Plate and mail "):
            mat_prose["plate and mail"] = s[2:].strip()

    # 1. Body Armors (two header rows: garment group + Prot/Load subheader)
    body_rows, _, _ = _find_table_after_heading(
        lines, r"^#### Body Armors$", skip_header_rows=2
    )
    for line_num, cells in body_rows:
        if len(cells) < 9:
            continue
        raw_name = cells[0].strip()
        key = raw_name.lower()
        if key in de_armor_keys or key in DE_ARMOR_ALIASES:
            continue
        c_prot, _ = _parse_num(cells[1])
        c_load, _ = _parse_num(cells[2])
        hn_prot, _ = _parse_num(cells[3])
        hn_load, _ = _parse_num(cells[4])
        hk_prot, _ = _parse_num(cells[5])
        hk_load, _ = _parse_num(cells[6])
        f_prot, _ = _parse_num(cells[7])
        f_load, _ = _parse_num(cells[8])

        prose = mat_prose.get(key, "")
        tier_table = (
            "\n\n| Outfitting | Prot | Load |\n"
            "| :--- | :---: | :---: |\n"
            f"| Cuirass/Jerkin | {cells[1]} | {cells[2]} |\n"
            f"| Haubergeon | {cells[3]} | {cells[4]} |\n"
            f"| Hauberk | {cells[5]} | {cells[6]} |\n"
            f"| Full | {cells[7]} | {cells[8]} |\n\n"
            "*Greaves are already included in the full armor listed; do not add them again.*"
        )
        body = rewrite_local_links((prose + tier_table).strip(), source_stem=source_stem)
        entries.append(
            ArmorEntry(
                name=raw_name,
                raw_name=raw_name,
                armor_type="Body Armor",
                partial_prot=c_prot,
                partial_load=c_load,
                full_prot=f_prot,
                full_load=f_load,
                cost=BODY_ARMOR_COST_BY_NAME.get(key),
                source="Lords of Men",
                body=body,
                source_line=line_num,
            )
        )
        # Ensure we don't accidentally drop intermediate tier stats
        _ = (hn_prot, hn_load, hk_prot, hk_load)

    # 2. Surcoats and Greaves
    sg_rows, sg_notes, _ = _find_table_after_heading(lines, r"^#### Surcoats and Greaves$")
    for line_num, cells in sg_rows:
        if len(cells) < 4:
            continue
        disp, clean, stars = _display_name(cells[0])
        prot, _ = _parse_num(cells[1])
        load, _ = _parse_num(cells[2])
        cost = _norm_cost(cells[3])

        parts: list[str] = []
        gloss_key = clean.lower()
        if gloss_key == "boiled-leather greaves":
            parts.append("Boiled-leather armor for the lower legs.")
        elif gloss_key == "plate-and-mail jambes":
            parts.append("Plate-and-mail armor covering the legs.")
        elif gloss_key in glossary:
            parts.append(glossary[gloss_key])
        elif "greaves" in gloss_key and "greaves" in glossary:
            parts.append(glossary["greaves"])
        elif "jambes" in gloss_key and "jambes" in glossary:
            parts.append(glossary["jambes"])
        if stars and stars in sg_notes:
            parts.append(f"*{sg_notes[stars]}*")
        body = rewrite_local_links("\n\n".join(parts), source_stem=source_stem)
        entries.append(
            ArmorEntry(
                name=disp,
                raw_name=clean,
                armor_type="Surcoat/Greaves",
                partial_prot=prot,
                partial_load=load,
                cost=cost,
                source="Lords of Men",
                body=body,
                source_line=line_num,
            )
        )

    # 3. Helmets
    helm_rows, _, _ = _find_table_after_heading(lines, r"^#### Helmets$")
    for line_num, cells in helm_rows:
        if len(cells) < 5:
            continue
        disp, clean, _ = _display_name(cells[0])
        prot, _ = _parse_num(cells[1])
        load, _ = _parse_num(cells[2])
        per_pen, _ = _parse_int(cells[3])
        raw_cost = cells[4].strip()
        cost = _norm_cost(raw_cost)

        parts = []
        if clean.lower() == "coif/camail":
            coif_d = glossary.get("coif", "")
            camail_d = glossary.get("camail", "")
            if coif_d:
                parts.append(f"**Coif:** {coif_d}")
            if camail_d:
                parts.append(f"**Camail:** {camail_d}")
        elif clean.lower() in glossary:
            parts.append(glossary[clean.lower()])
        elif disp.lower() in glossary:
            parts.append(glossary[disp.lower()])

        paren_note = re.search(r"\(([^)]+)\)", raw_cost)
        if paren_note:
            parts.append(f"*Availability note: {paren_note.group(1)}.*")

        body = rewrite_local_links("\n\n".join(parts), source_stem=source_stem)
        entries.append(
            ArmorEntry(
                name=disp,
                raw_name=clean,
                armor_type="Helmet",
                partial_prot=prot,
                partial_load=load,
                perception_penalty=per_pen,
                cost=cost,
                source="Lords of Men",
                body=body,
                source_line=line_num,
            )
        )

    return entries


def _parse_lords_of_men_weapons(
    text: str,
    source_stem: str,
    de_melee_keys: set[str],
    de_missile_keys: set[str],
) -> tuple[list[MeleeWeaponEntry], list[MissileWeaponEntry]]:
    """Extract new Melee (incl. Bastard Sword & Infantry Shield) and Missile weapons from LoM."""
    lines = text.splitlines()
    melee_desc = _parse_bold_descriptions(lines, r"^### Melee Weapon Descriptions$")
    missile_desc = _parse_bold_descriptions(lines, r"^### Missile Weapon Descriptions$")

    # Melee table
    melee_entries: list[MeleeWeaponEntry] = []
    m_rows, m_notes, _ = _find_table_after_heading(lines, r"^### Melee Weapon Table$")
    for line_num, cells in m_rows:
        if len(cells) < 12:
            continue
        disp, clean, stars = _display_name(cells[0])
        if clean.lower() in DE_MELEE_ALIASES or disp.lower() in de_melee_keys:
            continue
        ability = _norm_ability(cells[1])
        init, _ = _parse_int(cells[2])
        atk, _ = _parse_int(cells[3])
        dfn, _ = _parse_int(cells[4])
        dam, _ = _parse_int(cells[5])
        strength, _ = _parse_int(cells[6])
        load, _ = _parse_int(cells[7])
        cost = _norm_cost(cells[8])
        avail = cells[9].strip() or None
        dmg_types = _parse_damage_types(cells[10])
        dmg_levels, _ = _parse_int(cells[11])
        footnote = rewrite_local_links(m_notes.get(stars, "") if stars else "", source_stem)
        desc = melee_desc.get(disp.lower()) or melee_desc.get(clean.lower()) or ""
        if not desc and disp == "Short Dueling Stick":
            desc = (
                "A short shepherd's crosier used as a dueling weapon by the Guan people "
                "(see [*Ancient Magic*, page 95](<Ars Magica 5e - Magic - Ancient Magic.md#page-95>))."
            )
        elif not desc and disp == "Trident":
            desc = (
                "A three-pronged spear wielded in ancient combat (such as by Roman retiarius "
                "gladiators alongside a net; see "
                "[*Guardians of the Forest*, page 134]"
                "(<Ars Magica 5e - Guardians of the Forests - The Rhine Tribunal.md#page-134>))."
            )
        melee_entries.append(
            MeleeWeaponEntry(
                name=disp,
                raw_name=clean,
                ability=ability,
                init=init,
                atk=atk,
                dfn=dfn,
                dam=dam,
                strength=strength,
                load=load,
                cost=cost,
                footnote=footnote,
                availability=avail,
                damage_types=dmg_types,
                damage_levels=dmg_levels,
                source="Lords of Men",
                body=rewrite_local_links(desc, source_stem=source_stem),
                source_line=line_num,
            )
        )

    # Prose-only Bastard Sword in Melee Weapon Descriptions
    bastard_desc = melee_desc.get("bastard sword") or melee_desc.get("sword, bastard")
    if bastard_desc and "bastard sword" not in de_melee_keys:
        bastard_line = next(
            (i + 1 for i, ln in enumerate(lines) if "**Sword, Bastard:**" in ln),
            0,
        )
        melee_entries.append(
            MeleeWeaponEntry(
                name="Bastard Sword",
                raw_name="Sword, Bastard",
                ability="Single Weapon",
                init=2,
                atk=4,
                dfn=1,
                dam=6,
                strength=1,
                load=2,
                cost="Expensive",
                availability="Late",
                damage_types=["Slashing", "Piercing"],
                damage_levels=2,
                footnote="Stats shown for one-handed use. Two-handed, treat as Great Sword.",
                source="Lords of Men",
                body=rewrite_local_links(bastard_desc, source_stem=source_stem),
                source_line=bastard_line,
            )
        )

    # Missile table
    missile_entries: list[MissileWeaponEntry] = []
    r_rows, r_notes, _ = _find_table_after_heading(lines, r"^### Missile Weapon Table$")
    for line_num, cells in r_rows:
        if len(cells) < 13:
            continue
        disp, clean, _ = _display_name(cells[0])
        if clean.lower() in DE_MISSILE_ALIASES or disp.lower() in de_missile_keys:
            continue
        ability = _norm_ability(cells[1])
        init, _ = _parse_int(cells[2])
        atk, _ = _parse_int(cells[3])
        dfn, _ = _parse_int(cells[4])
        dam, dam_stars = _parse_int(cells[5])
        rng, _ = _parse_int(cells[6])
        strength, _ = _parse_int(cells[7])
        load, _ = _parse_int(cells[8])
        cost = _norm_cost(cells[9])
        avail = cells[10].strip() or None
        dmg_types = _parse_damage_types(cells[11])
        dmg_levels, _ = _parse_int(cells[12])
        notes_col = cells[13].strip() if len(cells) > 13 else ""

        footnote_parts: list[str] = []
        if dam_stars:
            footnote_parts.append(
                "Strength does not add to Damage; use the listed Damage value directly."
            )
        if "replaces" in notes_col.lower():
            footnote_parts.append(f"Supersedes earlier rules ({notes_col}).")
        footnote = rewrite_local_links(" ".join(footnote_parts), source_stem=source_stem)

        two_handed = ability in ("Bows", "Crossbow")
        desc = (
            missile_desc.get(disp.lower())
            or missile_desc.get(clean.lower())
            or melee_desc.get(disp.lower())
            or melee_desc.get(clean.lower())
            or ""
        )
        missile_entries.append(
            MissileWeaponEntry(
                name=disp,
                raw_name=clean,
                ability=ability,
                init=init,
                atk=atk,
                dfn=dfn,
                dam=dam,
                range=rng,
                strength=strength,
                load=load,
                cost=cost,
                two_handed=two_handed,
                footnote=footnote,
                availability=avail,
                damage_types=dmg_types,
                damage_levels=dmg_levels,
                source="Lords of Men",
                body=rewrite_local_links(desc, source_stem=source_stem),
                source_line=line_num,
            )
        )
        _ = r_notes

    return melee_entries, missile_entries


def _parse_ancient_magic(
    text: str,
    source_stem: str,
    existing_melee: dict[str, MeleeWeaponEntry],
    existing_missile: dict[str, MissileWeaponEntry],
) -> tuple[list[MeleeWeaponEntry], list[MissileWeaponEntry]]:
    """Extract Mongolian specialized arrows and Guan weapons from Ancient Magic.

    Where an item already exists from Lords of Men (Composite Bow, Horse Bow,
    Sharpened Rock, Short Dueling Stick), Lords of Men wins and any stat
    discrepancy is appended to the existing entry's body.
    """
    lines = text.splitlines()
    melee_out: list[MeleeWeaponEntry] = []
    missile_out: list[MissileWeaponEntry] = []

    # 1. Mongolian Bows & Specialized Arrows
    bow_rows, _, _ = _find_table_after_heading(lines, r"^### Mongolian Bows$")
    for line_num, cells in bow_rows:
        if len(cells) < 10:
            continue
        disp, clean, _ = _display_name(cells[0])
        key = disp.lower()
        init, _ = _parse_int(cells[2])
        atk, _ = _parse_int(cells[3])
        dfn, _ = _parse_int(cells[4])
        dam, dam_stars = _parse_int(cells[5])
        rng, _ = _parse_int(cells[6])
        strength, _ = _parse_int(cells[7])
        load, _ = _parse_int(cells[8])
        cost = _norm_cost(cells[9])

        if key in existing_missile:
            target = existing_missile[key]
            if strength is not None and target.strength != strength:
                note = (
                    f"\n\n*Cross-book note: [[sources/{source_stem}#page-17|*Ancient Magic*, "
                    f"page 17]] lists Strength {strength:+d} rather than "
                    f"{target.strength:+d}.*"
                )
                if "Cross-book note:" not in target.body:
                    target.body = (target.body.rstrip() + note).strip()
            continue

        if "arrow" in key:
            fn_parts = ["Modifier added to the bow's statistics to determine final values."]
            if dam_stars >= 3:
                fn_parts.append("Deals non-lethal damage.")
            desc_map = {
                "normal arrow": "Standard Mongol arrow used as the baseline ammunition modifier.",
                "armor-piercing arrow": (
                    "Specialized Mongol arrow engineered to pierce heavy armor."
                ),
                "blunt arrow": (
                    "Blunt Mongol stun-arrow that inflicts non-lethal crushing damage."
                ),
                "flaming arrow": "Incendiary Mongol arrow tipped with burning material.",
                "signal arrow": "Whistling Mongol arrow used for long-range signaling.",
            }
            missile_out.append(
                MissileWeaponEntry(
                    name=disp,
                    raw_name=clean,
                    ability=_norm_ability(cells[1]),
                    init=init,
                    atk=atk,
                    dfn=dfn,
                    dam=dam,
                    range=rng,
                    strength=strength,
                    load=load,
                    cost=cost,
                    is_ammunition=True,
                    footnote=" ".join(fn_parts),
                    source="Magic - Ancient Magic",
                    body=desc_map.get(key, "Specialized Mongol arrow modifier."),
                    source_line=line_num,
                )
            )

    # 2. Guan Melee Weapons
    gm_rows, _, _ = _find_table_after_heading(lines, r"^#### Guan Melee Weapons$")
    guan_stone_note = (
        "Stone or volcanic glass weapons suffer –2 Damage (minimum +1) "
        "compared to metal equivalents."
    )
    guan_desc_map = {
        "stone-bladed battle axe": (
            f"Stone-bladed battle axe used by the men of Canaria. {guan_stone_note}"
        ),
        "stone-studded mace": (
            f"Guan club studded with obsidian, shells, or pebbles. {guan_stone_note}"
        ),
        "short dueling stick": (
            "Guan shepherd's crosier reaching from the owner's waist to the ground, "
            "used as a dueling weapon."
        ),
        "medium dueling stick": (
            "Guan shepherd's crosier similar in length to a European staff, "
            "used as a dueling weapon."
        ),
        "long dueling stick": (
            "Guan shepherd's crosier taller than its owner. Used as a thrusting weapon "
            "like a pole arm, it also allows fit, skilled shepherds to vault across "
            "mountainous terrain using Athletics."
        ),
        "stone threshing flail": (
            f"Guan threshing flail made with a stone head on leather thongs. {guan_stone_note}"
        ),
        "tabona": (
            f"Guan knife fashioned from obsidian (volcanic glass). {guan_stone_note}"
        ),
        "stone-headed javelin": (
            f"Guan thrown javelin tipped with stone or volcanic glass. {guan_stone_note}"
        ),
    }
    for line_num, cells in gm_rows:
        if len(cells) < 9:
            continue
        disp, clean, _ = _display_name(cells[0])
        key = disp.lower()
        if key in existing_melee:
            # Enrich Lords of Men's Short Dueling Stick with Guan length detail
            if key == "short dueling stick":
                target = existing_melee[key]
                extra = " It reaches from the owner's waist to the ground."
                if "waist" not in target.body.lower():
                    target.body = (target.body.rstrip() + extra).strip()
            continue
        init, _ = _parse_int(cells[2])
        atk, _ = _parse_int(cells[3])
        dfn, _ = _parse_int(cells[4])
        dam, _ = _parse_int(cells[5])
        strength, _ = _parse_int(cells[6])
        load, _ = _parse_int(cells[7])
        cost = _norm_cost(cells[8])
        melee_out.append(
            MeleeWeaponEntry(
                name=disp,
                raw_name=clean,
                ability=_norm_ability(cells[1]),
                init=init,
                atk=atk,
                dfn=dfn,
                dam=dam,
                strength=strength,
                load=load,
                cost=cost,
                source="Magic - Ancient Magic",
                body=guan_desc_map.get(key, guan_stone_note),
                source_line=line_num,
            )
        )

    # 3. Guan Missile Weapons
    gr_rows, _, _ = _find_table_after_heading(lines, r"^#### Guan Missile Weapons$")
    for line_num, cells in gr_rows:
        if len(cells) < 10:
            continue
        disp, clean, _ = _display_name(cells[0])
        key = disp.lower()
        init, _ = _parse_int(cells[2])
        atk, _ = _parse_int(cells[3])
        dfn, _ = _parse_int(cells[4])
        dam, _ = _parse_int(cells[5])
        rng, _ = _parse_int(cells[6])
        strength, _ = _parse_int(cells[7])
        load, _ = _parse_int(cells[8])
        cost = _norm_cost(cells[9])
        if key in existing_missile:
            target = existing_missile[key]
            if target.atk != atk or target.dfn != dfn:
                note = (
                    f"\n\n*Cross-book note: [[sources/{source_stem}#page-95|*Ancient Magic*, "
                    f"page 95]] lists Atk {atk:+d}, Dfn {dfn:+d} rather than "
                    f"Atk {target.atk:+d}, Dfn {target.dfn:+d}.*"
                )
                if "Cross-book note:" not in target.body:
                    target.body = (target.body.rstrip() + note).strip()
            continue
        missile_out.append(
            MissileWeaponEntry(
                name=disp,
                raw_name=clean,
                ability=_norm_ability(cells[1]),
                init=init,
                atk=atk,
                dfn=dfn,
                dam=dam,
                range=rng,
                strength=strength,
                load=load,
                cost=cost,
                source="Magic - Ancient Magic",
                body=guan_desc_map.get(key, guan_stone_note),
                source_line=line_num,
            )
        )

    return melee_out, missile_out


def _parse_rival_magic(
    text: str,
    source_stem: str,
) -> tuple[list[ArmorEntry], list[MeleeWeaponEntry], list[MissileWeaponEntry], list[NaturalWeaponEntry]]:
    """Extract Amazon armor/weapons and Etin-Mod Claws from Rival Magic."""
    lines = text.splitlines()
    armor_out: list[ArmorEntry] = []
    melee_out: list[MeleeWeaponEntry] = []
    missile_out: list[MissileWeaponEntry] = []
    natural_out: list[NaturalWeaponEntry] = []

    # 1. Amazon Armor table (first table after heading)
    a_rows, _, tbl_end = _find_table_after_heading(lines, r"^### Amazon Armor & Weapons$")
    for line_num, cells in a_rows:
        if len(cells) < 4:
            continue
        raw_name = cells[0].strip()
        prot, _ = _parse_num(cells[1])
        load, _ = _parse_num(cells[2])
        cost = _norm_cost(cells[3])
        armor_out.append(
            ArmorEntry(
                name=raw_name,
                raw_name=raw_name,
                armor_type="Body Armor",
                full_prot=prot,
                full_load=load,
                cost=cost,
                source="Magic - Rival Magic",
                body=(
                    "Cotton hauberk laced with metal rings worn by Amazon warriors. "
                    "Statistically equivalent to full Metal Reinforced Leather."
                ),
                source_line=line_num,
            )
        )

    # 2. Amazon Weapons table (second table right after the armor table)
    raw_wpn_rows: list[tuple[int, list[str]]] = []
    in_table = False
    for idx in range(tbl_end, min(len(lines), tbl_end + 25)):
        s = _strip_quote(lines[idx])
        if s.startswith("|") and s.endswith("|"):
            in_table = True
            cells = [c.strip() for c in s.split("|")[1:-1]]
            raw_wpn_rows.append((idx + 1, cells))
        elif in_table:
            break

    desc_map = {
        "labrys": (
            "Traditional Amazon double-edged battle axe used by cavalry and infantry. "
            "Statistically equivalent to an Axe."
        ),
        "sagaris": (
            "Traditional Amazon single-edged battle axe used by infantry. "
            "Statistically equivalent to a Pole Axe."
        ),
        "pelta": (
            "Crescent-shaped shield carried by Amazon warriors on the left arm. "
            "Statistically equivalent to a Round Shield."
        ),
        "scythian bow": (
            "Preferred missile weapon of Amazon cavalry. Statistically equivalent to a "
            "Definitive Edition Short Bow (Load 2; *Lords of Men* lists Bow/Short Bow as Load 1)."
        ),
    }

    header_skipped = False
    for line_num, cells in raw_wpn_rows:
        if _is_separator_row(cells):
            continue
        if not header_skipped:
            header_skipped = True
            continue
        if len(cells) < 10:
            continue
        disp, clean, _ = _display_name(cells[0])
        ability = _norm_ability(cells[1])
        init, _ = _parse_int(cells[2])
        atk, _ = _parse_int(cells[3])
        dfn, _ = _parse_int(cells[4])
        dam, _ = _parse_int(cells[5])
        rng, _ = _parse_int(cells[6])
        strength, _ = _parse_int(cells[7])
        load, _ = _parse_int(cells[8])
        cost = _norm_cost(cells[9])
        body = desc_map.get(disp.lower(), "")

        if rng is not None:
            missile_out.append(
                MissileWeaponEntry(
                    name=disp,
                    raw_name=clean,
                    ability=ability,
                    init=init,
                    atk=atk,
                    dfn=dfn,
                    dam=dam,
                    range=rng,
                    strength=strength,
                    load=load,
                    cost=cost,
                    two_handed=ability == "Bows",
                    source="Magic - Rival Magic",
                    body=body,
                    source_line=line_num,
                )
            )
        else:
            melee_out.append(
                MeleeWeaponEntry(
                    name=disp,
                    raw_name=clean,
                    ability=ability,
                    init=init,
                    atk=atk,
                    dfn=dfn,
                    dam=dam,
                    strength=strength,
                    load=load,
                    cost=cost,
                    source="Magic - Rival Magic",
                    body=body,
                    source_line=line_num,
                )
            )

    # 3. Etin-Mod Claws (distinct from DE Claws and Large Claws)
    for idx, ln in enumerate(lines):
        s = _strip_quote(ln)
        if s.startswith("**Claws:**") and "huge talons" in s.lower():
            m = re.search(
                r"Init\s+([+\-\u2013\u2014]?\d+),\s*Atk\s+([+\-\u2013\u2014]?\d+),"
                r"\s*Dfn\s+([+\-\u2013\u2014]?\d+),\s*Dam\s+([+\-\u2013\u2014]?\d+)",
                s,
            )
            if m:
                natural_out.append(
                    NaturalWeaponEntry(
                        name="Etin-Mod Claws",
                        raw_name="",
                        ability="Brawl",
                        init=_parse_int(m.group(1))[0],
                        atk=_parse_int(m.group(2))[0],
                        dfn=_parse_int(m.group(3))[0],
                        dam=_parse_int(m.group(4))[0],
                        source="Magic - Rival Magic",
                        body=rewrite_local_links(
                            s[len("**Claws:**") :].strip()
                            + " (Differs from Definitive Edition Large Claws by –1 Atk.)",
                            source_stem=source_stem,
                        ),
                        source_line=idx + 1,
                    )
                )
            break

    return armor_out, melee_out, missile_out, natural_out


def _parse_lasso(text: str, source_stem: str) -> MissileWeaponEntry | None:
    """Extract prose-defined Lasso missile weapon from Hermetic Projects."""
    for idx, ln in enumerate(text.splitlines()):
        if "A lasso has the following stats:" in ln:
            m = re.search(
                r"Ability:\s*([^,]+),\s*Init\s*([^\s,]+),\s*Atk\s*([^\s,]+),"
                r"\s*Def\s*([^\s,]+),\s*Dam\s*([^\s,]+),\s*Range\s*([^\s,]+),"
                r"\s*Str\s*([^\s,]+),\s*Load\s*([^\s,]+),\s*Cost\s*([^\s.]+)",
                ln,
                re.IGNORECASE,
            )
            if not m:
                return None
            return MissileWeaponEntry(
                name="Lasso",
                raw_name="Lasso",
                ability=_norm_ability(m.group(1)),
                init=_parse_int(m.group(2))[0],
                atk=_parse_int(m.group(3))[0],
                dfn=_parse_int(m.group(4))[0],
                dam=_parse_int(m.group(5))[0],
                range=_parse_int(m.group(6))[0],
                strength=_parse_int(m.group(7))[0],
                load=_parse_int(m.group(8))[0],
                cost=_norm_cost(m.group(9)),
                source="Magic - Hermetic Projects",
                body=rewrite_local_links(ln.strip(), source_stem=source_stem),
                source_line=idx + 1,
            )
    return None


def _parse_greek_fire_siphon(text: str, source_stem: str) -> MissileWeaponEntry | None:
    """Extract prose-defined Greek Fire Hand-Held Siphon from The Sundered Eagle."""
    for idx, ln in enumerate(text.splitlines()):
        if "siphon is a missile weapon with the following weapon statistics:" in ln:
            m = re.search(
                r"Init\s*([^\s,]+),\s*Attack\s*([^\s,]+),\s*Defense\s*([^\s,]+),"
                r"\s*Damage\s*([^\s,]+),\s*Range\s*(\d+)\s*paces,"
                r"\s*Minimum Strength\s*([^\s,]+),\s*Load\s*([^\s,]+),\s*Cost\s*([^\s.]+)",
                ln,
                re.IGNORECASE,
            )
            if not m:
                return None
            return MissileWeaponEntry(
                name="Greek Fire Hand-Held Siphon",
                raw_name="Hand-held siphon",
                ability="Profession: Naffatun",
                init=_parse_int(m.group(1))[0],
                atk=_parse_int(m.group(2))[0],
                dfn=_parse_int(m.group(3))[0],
                dam=_parse_int(m.group(4))[0],
                range=_parse_int(m.group(5))[0],
                strength=_parse_int(m.group(6))[0],
                load=_parse_int(m.group(7))[0],
                cost=_norm_cost(m.group(8)),
                footnote=(
                    "Shields add their Defense bonus to Soak instead of Defense. "
                    "Each dose of Greek Fire provides 10 sprays."
                ),
                source="The Sundered Eagle",
                body=rewrite_local_links(ln.strip(), source_stem=source_stem),
                source_line=idx + 1,
            )
    return None


def _parse_barding_entries(supplements_dir: Path) -> list[ArmorEntry]:
    """Extract animal-only barding entries from Magi of Hermes and Realms of Power: Faerie."""
    entries: list[ArmorEntry] = []

    moh_path = supplements_dir / MAGI_OF_HERMES_FILE
    if moh_path.exists():
        lines = moh_path.read_text(encoding="utf-8").splitlines()
        for idx, ln in enumerate(lines):
            if "metal scale barding" in ln.lower():
                m = re.search(r"Protection of\s*(\d+)", ln, re.IGNORECASE)
                prot = int(m.group(1)) if m else 7
                entries.append(
                    ArmorEntry(
                        name="Metal Scale Barding",
                        raw_name="Metal scale barding",
                        armor_type="Barding",
                        full_prot=prot,
                        animal_only=True,
                        source="Magi of Hermes",
                        body=(
                            "Full metal scale horse armor with leather straps, woolen padding, "
                            "and gambeson, granting Protection +7 (Load and Cost not specified). "
                            "Seen in *Gird the Steed for War* "
                            f"([[sources/{moh_path.stem}#gird-the-steed-for-war|*Magi of Hermes*]])."
                        ),
                        source_line=idx + 1,
                    )
                )
                break

    rf_path = supplements_dir / ROP_FAERIE_FILE
    if rf_path.exists():
        lines = rf_path.read_text(encoding="utf-8").splitlines()
        for idx, ln in enumerate(lines):
            if "partial barding" in ln.lower():
                entries.append(
                    ArmorEntry(
                        name="Leather Barding",
                        raw_name="Leather partial barding",
                        armor_type="Barding",
                        partial_prot=3,
                        animal_only=True,
                        source="Realms of Power - Faerie",
                        body=(
                            "Leather covers worn as partial barding by the horse-sized "
                            "[[Wolf-Mount|Wolf Mount]] (Load and Cost not specified). "
                            "Protection +3 is derived from Soak +7 minus Stamina +3 and thick fur +1 "
                            f"([[sources/{rf_path.stem}#wolf-mount|*Realms of Power: Faerie*]])."
                        ),
                        source_line=idx + 1,
                    )
                )
                break

    return entries


def _parse_supplement_natural_weapons(
    supplements_dir: Path,
    existing_names: set[str],
) -> list[NaturalWeaponEntry]:
    """Extract new and stat-variant natural weapons from 5e supplements."""
    entries: list[NaturalWeaponEntry] = []

    def _add(entry: NaturalWeaponEntry) -> None:
        if entry.name.lower() not in existing_names:
            existing_names.add(entry.name.lower())
            entries.append(entry)

    def _first_match(path: Path, pattern: str) -> tuple[re.Match[str], int] | None:
        if not path.exists():
            return None
        rx = re.compile(pattern, re.IGNORECASE)
        for idx, ln in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            m = rx.search(ln)
            if m:
                return m, idx
        return None

    stat_quad = (
        r"Init\s+([+\-\u2013\u2014]?\d+),?\s*(?:Atk|Attack)\s+([+\-\u2013\u2014]?\d+),?"
        r"\s*(?:Dfn|Def|Defense)\s+([+\-\u2013\u2014]?\d+),?\s*(?:Dam|Damage)\s+([+\-\u2013\u2014]?\d+)"
    )

    # 1. Between Sand & Sea: Scorpion Pincers & Tail Sting
    bss_path = supplements_dir / BETWEEN_SAND_SEA_FILE
    m_bss = _first_match(
        bss_path,
        rf"^Natural Weapons:.*scorpion’s pincers are\s+{stat_quad}"
        rf"\s+and for its tail sting\s+{stat_quad}",
    )
    if m_bss:
        m, ln = m_bss
        _add(
            NaturalWeaponEntry(
                name="Scorpion Pincers",
                raw_name="Pincers",
                ability="Brawl",
                init=_parse_int(m.group(1))[0],
                atk=_parse_int(m.group(2))[0],
                dfn=_parse_int(m.group(3))[0],
                dam=_parse_int(m.group(4))[0],
                source="Between Sand & Sea",
                body=(
                    "Pincer attack of a monstrous scorpion or the Deathstalker Scorpion of Virtue "
                    f"([[sources/{bss_path.stem}#scorpion-monstrous-scorpio|*Between Sand & Sea*]])."
                ),
                source_line=ln,
            )
        )
        _add(
            NaturalWeaponEntry(
                name="Scorpion Tail Sting",
                raw_name="Tail sting",
                ability="Brawl",
                init=_parse_int(m.group(5))[0],
                atk=_parse_int(m.group(6))[0],
                dfn=_parse_int(m.group(7))[0],
                dam=_parse_int(m.group(8))[0],
                source="Between Sand & Sea",
                body=(
                    "Venomous tail-sting attack of a monstrous scorpion or the Deathstalker "
                    f"Scorpion of Virtue ([[sources/{bss_path.stem}#scorpion-monstrous-scorpio"
                    "|*Between Sand & Sea*]])."
                ),
                source_line=ln,
            )
        )

    # 2. Lands of the Nile: Elephant Stomp & Tusks, Monkey's Bite, African Ostrich Kick
    ln_path = supplements_dir / LANDS_OF_NILE_FILE
    m_ele = _first_match(
        ln_path,
        rf"^Natural Weapons:.*Stomp:\s*{stat_quad}\.\s*Tusks:\s*{stat_quad}",
    )
    if m_ele:
        m, ln = m_ele
        _add(
            NaturalWeaponEntry(
                name="Elephant Stomp",
                raw_name="Stomp",
                ability="Brawl",
                init=_parse_int(m.group(1))[0],
                atk=_parse_int(m.group(2))[0],
                dfn=_parse_int(m.group(3))[0],
                dam=_parse_int(m.group(4))[0],
                source="Lands of the Nile",
                body=(
                    "Stomping attack used by elephants and hippopotamuses "
                    f"([[sources/{ln_path.stem}#elephant-elephantus|*Lands of the Nile*]]). "
                    "Note: *The Cradle & the Crescent* (Khwarazm elephant) lists Atk 0 rather than +3."
                ),
                source_line=ln,
            )
        )
        _add(
            NaturalWeaponEntry(
                name="Elephant Tusks",
                raw_name="",
                ability="Brawl",
                init=_parse_int(m.group(5))[0],
                atk=_parse_int(m.group(6))[0],
                dfn=_parse_int(m.group(7))[0],
                dam=_parse_int(m.group(8))[0],
                source="Lands of the Nile",
                body=(
                    "Elephant tusk attack with +2 Atk, +2 Dfn, –2 Dam relative to Definitive "
                    f"Edition Tusks ([[sources/{ln_path.stem}#elephant-elephantus|*Lands of the Nile*]])."
                ),
                source_line=ln,
            )
        )

    m_monk = _first_match(ln_path, rf"^Natural Weapons:.*monkey’s bite are\s+{stat_quad}")
    if m_monk:
        m, ln = m_monk
        _add(
            NaturalWeaponEntry(
                name="Monkey's Bite",
                raw_name="Monkey's bite",
                ability="Brawl",
                init=_parse_int(m.group(1))[0],
                atk=_parse_int(m.group(2))[0],
                dfn=_parse_int(m.group(3))[0],
                dam=_parse_int(m.group(4))[0],
                source="Lands of the Nile",
                body=(
                    "Biting attack used by baboons and monkeys (+1 Init, +1 Dfn vs. Definitive "
                    f"Edition Teeth; [[sources/{ln_path.stem}#baboon-hamadryas|*Lands of the Nile*]])."
                ),
                source_line=ln,
            )
        )

    m_ost = _first_match(ln_path, rf"^Natural Weapons:.*ostrich’s kick are\s+{stat_quad}")
    if m_ost:
        m, ln = m_ost
        _add(
            NaturalWeaponEntry(
                name="African Ostrich Kick",
                raw_name="Ostrich kick",
                ability="Brawl",
                init=_parse_int(m.group(1))[0],
                atk=_parse_int(m.group(2))[0],
                dfn=_parse_int(m.group(3))[0],
                dam=_parse_int(m.group(4))[0],
                source="Lands of the Nile",
                body=(
                    "Kicking attack of an African ostrich (–2 Dfn, –1 Dam vs. Definitive Edition "
                    f"Hooves; [[sources/{ln_path.stem}#ostrich-african-struthio|*Lands of the Nile*]]). "
                    "Note: *Between Sand & Sea* uses standard Hooves stats (+2/+2/+2/+1)."
                ),
                source_line=ln,
            )
        )

    # 3. Covenants: Raven's Beak & Raven's Claws
    cov_path = supplements_dir / COVENANTS_FILE
    m_rav = _first_match(
        cov_path,
        rf"^Natural Weapons:.*raven’s beak are\s+{stat_quad};"
        rf"\s*statistics for its claws are\s+{stat_quad}",
    )
    if m_rav:
        m, ln = m_rav
        _add(
            NaturalWeaponEntry(
                name="Raven's Beak",
                raw_name="Raven's beak",
                ability="Brawl",
                init=_parse_int(m.group(1))[0],
                atk=_parse_int(m.group(2))[0],
                dfn=_parse_int(m.group(3))[0],
                dam=_parse_int(m.group(4))[0],
                source="Covenants",
                body=(
                    "Beak attack for a raven form (+1 Dfn, +1 Dam vs. Definitive Edition Teeth; "
                    f"[[sources/{cov_path.stem}#raven-form|*Covenants*]])."
                ),
                source_line=ln,
            )
        )
        _add(
            NaturalWeaponEntry(
                name="Raven's Claws",
                raw_name="Raven's claws",
                ability="Brawl",
                init=_parse_int(m.group(5))[0],
                atk=_parse_int(m.group(6))[0],
                dfn=_parse_int(m.group(7))[0],
                dam=_parse_int(m.group(8))[0],
                source="Covenants",
                body=(
                    "Claw attack for a raven form (–2 Dfn, –2 Dam vs. Definitive Edition Claws; "
                    f"[[sources/{cov_path.stem}#raven-form|*Covenants*]])."
                ),
                source_line=ln,
            )
        )

    # 4. Faith & Flame: Alicorn
    ff_path = supplements_dir / FAITH_FLAME_FILE
    m_ali = _first_match(ff_path, rf"^Natural Weapons:.*Alicorn:\s*{stat_quad}")
    if m_ali:
        m, ln = m_ali
        _add(
            NaturalWeaponEntry(
                name="Alicorn",
                raw_name="Alicorn",
                ability="Brawl",
                init=_parse_int(m.group(1))[0],
                atk=_parse_int(m.group(2))[0],
                dfn=_parse_int(m.group(3))[0],
                dam=_parse_int(m.group(4))[0],
                source="Faith & Flame",
                body=(
                    "Unicorn horn attack. Statistically equivalent to Definitive Edition "
                    f"Large Horns/Antlers ([[sources/{ff_path.stem}#unicorn|*Faith & Flame*]])."
                ),
                source_line=ln,
            )
        )

    # 5. Realms of Power - Magic: Tree Branches
    ropm_path = supplements_dir / ROP_MAGIC_FILE
    m_tree = _first_match(ropm_path, rf"^Natural Weapons:.*tree’s branch are\s+{stat_quad}")
    if m_tree:
        m, ln = m_tree
        _add(
            NaturalWeaponEntry(
                name="Tree Branches",
                raw_name="Tree branch",
                ability="Brawl",
                init=_parse_int(m.group(1))[0],
                atk=_parse_int(m.group(2))[0],
                dfn=_parse_int(m.group(3))[0],
                dam=_parse_int(m.group(4))[0],
                source="Realms of Power - Magic",
                body=(
                    "Sweeping branch attack used by animated and awakened trees, reproducing "
                    "the combat statistics from *Lord of the Trees* "
                    f"([[sources/{ropm_path.stem}#character-guide-an-animated-tree"
                    "|*Realms of Power: Magic*]])."
                ),
                source_line=ln,
            )
        )

    return entries


def extract_supplement_weapon_abilities(
    supplements_dir: Path | str,
    *,
    de_abilities: list[AbilityEntry] | None = None,
) -> list[AbilityEntry]:
    """Extract supplement weapon Abilities (Crossbow, Profession: Naffatun).

    Skips any ability already present in ``de_abilities``.
    """
    supp_dir = Path(supplements_dir)
    if not supp_dir.exists():
        return []

    existing = {a.name.lower() for a in (de_abilities or [])}
    out: list[AbilityEntry] = []

    # 1. Crossbow (Lords of Men)
    lom_path = supp_dir / LORDS_OF_MEN_FILE
    if lom_path.exists() and "crossbow" not in existing:
        lines = lom_path.read_text(encoding="utf-8").splitlines()
        start_idx: int | None = None
        for idx, ln in enumerate(lines):
            if ln.strip() == "### Using Crossbows":
                start_idx = idx
                break
        if start_idx is not None:
            body_lines: list[str] = []
            for ln in lines[start_idx + 1 :]:
                s = ln.strip()
                if s.startswith("#"):
                    break
                if s.startswith(("<!--", "<a id=")):
                    continue
                body_lines.append(s)
            body_text = "\n\n".join(p for p in body_lines if p)
            body_text = rewrite_local_links(body_text, source_stem=lom_path.stem)
            body_text += "\n\n*Specialties:* any one weapon. (Martial)"
            out.append(
                AbilityEntry(
                    name="Crossbow",
                    ability_type="Martial",
                    specialties=["any one weapon"],
                    untrained=True,
                    source="Lords of Men",
                    body=body_text,
                    source_line=start_idx + 1,
                )
            )
            existing.add("crossbow")

    # 2. Profession: Naffatun (The Sundered Eagle)
    se_path = supp_dir / SUNDERED_EAGLE_FILE
    if se_path.exists() and "profession: naffatun" not in existing:
        lines = se_path.read_text(encoding="utf-8").splitlines()
        body_parts: list[str] = []
        src_line = 0
        for idx, ln in enumerate(lines):
            s = ln.strip()
            if "naffatun" not in s.lower():
                continue
            if not src_line:
                src_line = idx + 1
            if "Profession: Naffatun" in s:
                body_parts.append(s)
            else:
                # Extract only the sentence(s) describing hand-held siphons / naffatun & wind use
                sentences = re.split(r"(?<=[.!?])\s+", s)
                selected: list[str] = []
                for i, sent in enumerate(sentences):
                    if "naffatun" in sent.lower():
                        selected.append(sent)
                        if i + 1 < len(sentences) and "wind" in sentences[i + 1].lower():
                            selected.append(sentences[i + 1])
                body_parts.append(" ".join(selected) if selected else s)
        if body_parts:
            body_text = rewrite_local_links(
                "\n\n".join(body_parts), source_stem=se_path.stem
            )
            out.append(
                AbilityEntry(
                    name="Profession: Naffatun",
                    ability_type="General",
                    specialties=[],
                    untrained=True,
                    source="The Sundered Eagle",
                    body=body_text,
                    source_line=src_line,
                )
            )
            existing.add("profession: naffatun")

    return out


def extract_supplement_equipment(
    supplements_dir: Path | str,
    *,
    de_armor: list[ArmorEntry] | None = None,
    de_melee: list[MeleeWeaponEntry] | None = None,
    de_missile: list[MissileWeaponEntry] | None = None,
    de_natural: list[NaturalWeaponEntry] | None = None,
) -> tuple[
    list[ArmorEntry],
    list[MeleeWeaponEntry],
    list[MissileWeaponEntry],
    list[NaturalWeaponEntry],
]:
    """Extract statted weapons, armor, armor components, barding, arrows, and natural weapons.

    Precedence order: Definitive Edition > Lords of Men > earlier supplements.
    Returns ``(armor_entries, melee_entries, missile_entries, natural_weapon_entries)``.
    """
    supp_dir = Path(supplements_dir)
    if not supp_dir.exists():
        return [], [], [], []

    de_armor_keys = {a.name.lower() for a in (de_armor or [])}
    de_melee_keys = {w.name.lower() for w in (de_melee or [])}
    de_missile_keys = {w.name.lower() for w in (de_missile or [])}
    existing_nat_keys = {n.name.lower() for n in (de_natural or [])}

    armor_out: list[ArmorEntry] = []
    melee_out: list[MeleeWeaponEntry] = []
    missile_out: list[MissileWeaponEntry] = []
    natural_out: list[NaturalWeaponEntry] = []

    melee_by_key: dict[str, MeleeWeaponEntry] = {}
    missile_by_key: dict[str, MissileWeaponEntry] = {}

    # 1. Lords of Men (highest supplement precedence)
    lom_path = supp_dir / LORDS_OF_MEN_FILE
    if lom_path.exists():
        lom_text = lom_path.read_text(encoding="utf-8")
        armor_out.extend(_parse_lords_of_men_armor(lom_text, lom_path.stem, de_armor_keys))
        lom_melee, lom_missile = _parse_lords_of_men_weapons(
            lom_text, lom_path.stem, de_melee_keys, de_missile_keys
        )
        for w in lom_melee:
            melee_out.append(w)
            melee_by_key[w.name.lower()] = w
        for w in lom_missile:
            missile_out.append(w)
            missile_by_key[w.name.lower()] = w

    # 2. Ancient Magic (arrows, Guan weapons; notes discrepancies vs Lords of Men)
    am_path = supp_dir / ANCIENT_MAGIC_FILE
    if am_path.exists():
        am_text = am_path.read_text(encoding="utf-8")
        am_melee, am_missile = _parse_ancient_magic(
            am_text, am_path.stem, melee_by_key, missile_by_key
        )
        for w in am_melee:
            if w.name.lower() not in de_melee_keys and w.name.lower() not in melee_by_key:
                melee_out.append(w)
                melee_by_key[w.name.lower()] = w
        for w in am_missile:
            if w.name.lower() not in de_missile_keys and w.name.lower() not in missile_by_key:
                missile_out.append(w)
                missile_by_key[w.name.lower()] = w

    # 3. Rival Magic (Amazon armor/weapons & Etin-Mod Claws)
    rm_path = supp_dir / RIVAL_MAGIC_FILE
    if rm_path.exists():
        rm_text = rm_path.read_text(encoding="utf-8")
        rm_armor, rm_melee, rm_missile, rm_nat = _parse_rival_magic(rm_text, rm_path.stem)
        existing_armor_keys = de_armor_keys | {a.name.lower() for a in armor_out}
        for a in rm_armor:
            if a.name.lower() not in existing_armor_keys:
                armor_out.append(a)
        for w in rm_melee:
            if w.name.lower() not in de_melee_keys and w.name.lower() not in melee_by_key:
                melee_out.append(w)
                melee_by_key[w.name.lower()] = w
        for w in rm_missile:
            if w.name.lower() not in de_missile_keys and w.name.lower() not in missile_by_key:
                missile_out.append(w)
                missile_by_key[w.name.lower()] = w
        for n in rm_nat:
            if n.name.lower() not in existing_nat_keys:
                existing_nat_keys.add(n.name.lower())
                natural_out.append(n)

    # 4. Hermetic Projects (Lasso)
    hp_path = supp_dir / HERMETIC_PROJECTS_FILE
    if hp_path.exists():
        lasso = _parse_lasso(hp_path.read_text(encoding="utf-8"), hp_path.stem)
        if lasso and lasso.name.lower() not in de_missile_keys and lasso.name.lower() not in missile_by_key:
            missile_out.append(lasso)
            missile_by_key[lasso.name.lower()] = lasso

    # 5. The Sundered Eagle (Greek Fire Hand-Held Siphon)
    se_path = supp_dir / SUNDERED_EAGLE_FILE
    if se_path.exists():
        siphon = _parse_greek_fire_siphon(se_path.read_text(encoding="utf-8"), se_path.stem)
        if siphon and siphon.name.lower() not in de_missile_keys and siphon.name.lower() not in missile_by_key:
            missile_out.append(siphon)
            missile_by_key[siphon.name.lower()] = siphon

    # 6. Animal-Only Barding (Magi of Hermes & Realms of Power - Faerie)
    existing_armor_keys = de_armor_keys | {a.name.lower() for a in armor_out}
    for barding in _parse_barding_entries(supp_dir):
        if barding.name.lower() not in existing_armor_keys:
            armor_out.append(barding)
            existing_armor_keys.add(barding.name.lower())

    # 7. Supplement Natural Weapons
    natural_out.extend(_parse_supplement_natural_weapons(supp_dir, existing_nat_keys))

    return armor_out, melee_out, missile_out, natural_out


__all__ = [
    "DE_ARMOR_ALIASES",
    "DE_MELEE_ALIASES",
    "DE_MISSILE_ALIASES",
    "SUPPLEMENT_NAME_OVERRIDES",
    "extract_supplement_equipment",
    "extract_supplement_weapon_abilities",
]

# SPDX-License-Identifier: MIT
"""Extractor and formatter for Ars Magica Chapter 13: Bestiary."""

import re
from pathlib import Path

from obsidian_ars_magica.bases import (
    generate_bestiary_base,
    generate_natural_weapons_base,
)
from obsidian_ars_magica.equipment import (
    format_armor_markdown,
    format_melee_weapon_markdown,
    format_signed_stat,
    parse_stat_int,
)
from obsidian_ars_magica.formatters import (
    dump_frontmatter,
    rewrite_local_links,
    sanitize_filename,
)
from obsidian_ars_magica.models import (
    FORMS,
    ArmorEntry,
    CreatureEntry,
    MeleeWeaponEntry,
    NaturalWeaponEntry,
)

REALM_HEADING_MAP: dict[str, str] = {
    "mundane beasts": "Mundane",
    "creatures of magic": "Magic",
    "creatures of faerie": "Faerie",
    "infernal creatures": "Infernal",
    "creatures of the divine": "Divine",
}

GROUP_HEADING_MAP: dict[str, str] = {
    "daimons": "Daimon",
    "earth elementals": "Elemental",
    "water elementals": "Elemental",
    "air elementals": "Elemental",
    "fire elementals": "Elemental",
    "revenants, the walking dead": "Revenant",
    "corrupt beasts": "Corrupt Beast",
}

# Explicit display title normalizations where heading casing/inversion differs from natural form
CREATURE_NAME_OVERRIDES: dict[str, tuple[str, list[str]]] = {
    "boar, wild": ("Wild Boar", ["Boar, Wild"]),
    "horse, courser": ("Courser Horse", ["Horse, Courser", "Courser"]),
    "horse, destrier": ("Destrier Horse", ["Horse, Destrier", "Destrier"]),
    "revenant, corpse-like form": ("Corpse-Like Revenant", ["Revenant, Corpse-Like Form"]),
    "revenant, skeletal form": ("Skeletal Revenant", ["Revenant, Skeletal Form"]),
    "dietrich von bern": ("Dietrich von Bern", []),
    "two-headed hound": ("Two-Headed Hound", []),
    "jumayl, a jinni guide": ("Jumayl, a Jinni Guide", []),
    "a typical giant": ("Typical Giant", ["Giant"]),
}

NATURAL_WEAPON_ALIASES: dict[str, list[str]] = {
    "Teeth": ["Bite", "Fangs", "Beak"],
    "Claws": ["Claw", "Talons", "Bony Claws"],
    "Large Horns/Antlers": ["Large Horns", "Antlers"],
    "Hooves": ["Hoof"],
}

NATURAL_WEAPON_DESCRIPTIONS: dict[str, str] = {
    "Grapple": "Natural grappling attack using the Brawl Ability. Strength, Load, and Cost are not applicable.",
    "Teeth": "Natural biting attack (including fangs, beaks, and standard animal jaws) using the Brawl Ability.",
    "Large Teeth": "Natural biting attack for beasts with the Large Teeth Quality, using the Brawl Ability.",
    "Tusks": "Natural goring attack using prominent tusks and the Brawl Ability.",
    "Claws": "Natural slashing attack (including talons and sharp claws) using the Brawl Ability.",
    "Large Claws": "Natural slashing attack for beasts with the Large Claws Quality, using the Brawl Ability.",
    "Horns": "Natural goring or ramming attack with horns, using the Brawl Ability.",
    "Large Horns/Antlers": "Natural goring attack for beasts with antlers or the Large Horns/Antlers Quality, using the Brawl Ability.",
    "Hooves": "Natural kicking or trampling attack with hooves, using the Brawl Ability.",
}

STAT_BLOCK_LABELS: tuple[str, ...] = (
    "Magic Might",
    "Faerie Might",
    "Infernal Might",
    "Divine Might",
    "Characteristics",
    "Size",
    "Age",
    "Decrepitude",
    "Warping Score",
    "Confidence Score",
    "Confidence",
    "Ferocity Score",
    "Virtues and Flaws",
    "Qualities",
    "Personality Traits",
    "Reputations",
    "Reputation",
    "Combat",
    "Soak",
    "Fatigue Levels",
    "Fatigue levels",
    "Wound Penalties",
    "Abilities",
    "Pretenses",
    "Powers",
    "Weakness",
    "Weaknesses",
    "Natural Weapons",
    "Equipment",
    "Encumbrance",
    "Vis",
    "Appearance",
    "Notes",
    "Note",
)

STAT_LABEL_RE = re.compile(
    r"^(" + "|".join(re.escape(lbl) for lbl in STAT_BLOCK_LABELS) + r"):(.*)$"
)

# Armor matching patterns (longest match first)
ARMOR_LINK_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bmetal reinforced leather\b", re.IGNORECASE), "Metal Reinforced Leather"),
    (re.compile(r"\bpartial fur armor\b", re.IGNORECASE), "Quilted/Fur"),
    (re.compile(r"\bquilted/fur\b", re.IGNORECASE), "Quilted/Fur"),
    (re.compile(r"\bfull chain mail\b", re.IGNORECASE), "Chain Mail"),
    (re.compile(r"\bchain mail\b", re.IGNORECASE), "Chain Mail"),
    (re.compile(r"\bheavy leather\b", re.IGNORECASE), "Heavy Leather"),
    (re.compile(r"\bleather scale\b", re.IGNORECASE), "Leather Scale"),
    (re.compile(r"\bmetal scale\b", re.IGNORECASE), "Metal Scale"),
    (re.compile(r"\bsilver cuirass\b", re.IGNORECASE), "Silver Cuirass"),
]

# Standard equipment weapon patterns for Equipment: lines (longest match first)
EQUIPMENT_WEAPON_LINK_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bflaming greatsword\b", re.IGNORECASE), "Great Sword"),
    (re.compile(r"\bgreatsword\b|\bgreat sword\b", re.IGNORECASE), "Great Sword"),
    (re.compile(r"\blong sword\b", re.IGNORECASE), "Long Sword"),
    (re.compile(r"\bshort sword\b", re.IGNORECASE), "Short Sword"),
    (re.compile(r"\blong spear\b", re.IGNORECASE), "Long Spear"),
    (re.compile(r"\bshort spear\b", re.IGNORECASE), "Short Spear"),
    (re.compile(r"\bheater shield\b|\bheater\b", re.IGNORECASE), "Heater Shield"),
    (re.compile(r"\bround shield\b", re.IGNORECASE), "Round Shield"),
    (re.compile(r"\bbuckler shield\b|\bbuckler\b", re.IGNORECASE), "Buckler Shield"),
    (re.compile(r"\bwarhammer\b", re.IGNORECASE), "Warhammer"),
    (re.compile(r"\bcudgel\b", re.IGNORECASE), "Cudgel"),
    (re.compile(r"\bbludgeon\b", re.IGNORECASE), "Bludgeon"),
    (re.compile(r"\bgauntlet\b", re.IGNORECASE), "Gauntlet"),
    (re.compile(r"\blance\b", re.IGNORECASE), "Lance"),
    (re.compile(r"\bmace\b", re.IGNORECASE), "Mace"),
    (re.compile(r"\baxe\b", re.IGNORECASE), "Axe"),
    (re.compile(r"\bclub\b", re.IGNORECASE), "Club"),
    (re.compile(r"\bswitch\b", re.IGNORECASE), "Switch"),
    (re.compile(r"\bscythe\b", re.IGNORECASE), "Farm Implement"),
]

VALID_FORMS_LOWER: set[str] = {f.lower() for f in FORMS}


def _make_wikilink(target_name: str, display_text: str | None = None) -> str:
    """Build an Obsidian wikilink targeting a note's sanitized stem."""
    stem = sanitize_filename(target_name).removesuffix(".md")
    label = display_text if display_text is not None else target_name
    if stem == label:
        return f"[[{stem}]]"
    return f"[[{stem}|{label}]]"


def normalize_creature_name(raw_heading: str) -> tuple[str, str | None, list[str]]:
    """Normalize a Chapter 13 creature heading into a natural display title.

    Strips trailing Latin species names (returning them separately), un-inverts
    compound noun headings (e.g. 'Boar, Wild (Aper)' -> 'Wild Boar'), removes
    leading articles ('An Earth Elemental' -> 'Earth Elemental'), and fixes
    heading capitalization inconsistencies.

    Returns:
        Tuple of (display_name, latin_name, extra_aliases).
    """
    cleaned = raw_heading.strip()
    extra_aliases: list[str] = []
    latin_name: str | None = None

    # Extract trailing parenthetical Latin species name (single capitalized Latin word)
    latin_match = re.match(r"^(.*?)\s+\(([A-Z][a-z]+)\)$", cleaned)
    if latin_match:
        base = latin_match.group(1).strip()
        latin_name = latin_match.group(2).strip()
    else:
        base = cleaned

    override = CREATURE_NAME_OVERRIDES.get(base.lower())
    if override is not None:
        display_name, override_aliases = override
        extra_aliases.extend(override_aliases)
    else:
        # Strip leading articles 'A ', 'An ', 'The '
        art_match = re.match(r"^(?:An|A|The)\s+(.+)$", base)
        display_name = art_match.group(1).strip() if art_match else base

    # For "Name, Epithet" creatures, add the short name before the comma as an alias
    if "," in display_name:
        short_name = display_name.split(",", 1)[0].strip()
        if short_name and short_name not in extra_aliases:
            extra_aliases.append(short_name)

    return display_name, latin_name, extra_aliases


def _normalize_dashes(value: str) -> str:
    """Replace Unicode en-dash, em-dash, and minus sign with ASCII hyphen-minus."""
    return value.replace("\u2013", "-").replace("\u2014", "-").replace("\u2212", "-")


def _parse_might_line(raw_value: str) -> tuple[int | None, str | None]:
    """Parse Might score and optional Hermetic Form from a Might field value."""
    text = raw_value.strip()
    score_match = re.match(r"^(\d+)", text)
    might_score = int(score_match.group(1)) if score_match else None

    might_form: str | None = None
    paren_match = re.search(r"\(([^)]+)\)", text)
    if paren_match:
        candidate = paren_match.group(1).strip()
        parts = [
            p.strip()
            for p in re.split(r"\s+(?:and|or)\s+", candidate, flags=re.IGNORECASE)
            if p.strip()
        ]
        if parts and all(p.lower() in VALID_FORMS_LOWER for p in parts):
            might_form = candidate

    return might_score, might_form


def _parse_size_value(raw_value: str) -> int | str | None:
    """Parse a creature Size field into int, descriptive string, or None."""
    cleaned = _normalize_dashes(raw_value.strip()).rstrip(".")
    if not cleaned or cleaned.lower().startswith("n/a"):
        return None
    # Exact integer or integer followed by parenthetical note (e.g. '0 (but non-physical)')
    int_match = re.match(r"^([+-]?\d+)(?:\s*\([^)]*\))?$", cleaned)
    if int_match:
        return int(int_match.group(1))
    return cleaned


def _parse_soak_value(raw_value: str) -> int | str | None:
    """Parse a creature Soak field into primary int, 'varies', or None."""
    cleaned = _normalize_dashes(raw_value.strip())
    lower = cleaned.lower()
    if not cleaned or lower.startswith(("n/a", "not applicable")):
        return None
    if lower.startswith("varies"):
        return "varies"
    int_match = re.match(r"^([+-]?\d+)", cleaned)
    if int_match:
        return int(int_match.group(1))
    return cleaned


def _parse_sample_powers_insert(lines: list[str]) -> dict[str, tuple[str, list[str]]]:
    """Parse power entries from an Elemental Sample Powers blockquote.

    Returns:
        Mapping from lowercase power name to (header_line, detail_lines).
    """
    unquoted: list[str] = []
    in_insert = False
    for line in lines:
        stripped = line.strip()
        if re.match(r"^>\s*####\s+.*Sample Powers", stripped, re.IGNORECASE):
            in_insert = True
            continue
        if in_insert:
            if stripped.startswith(">"):
                unquoted.append(re.sub(r"^>\s?", "", stripped))
            elif not stripped:
                continue
            else:
                break

    powers: dict[str, tuple[str, list[str]]] = {}
    current_key: str | None = None
    current_header = ""
    current_details: list[str] = []

    def _flush() -> None:
        if current_key and current_details:
            powers[current_key] = (current_header, list(current_details))

    for line in unquoted:
        stripped = line.strip()
        if not stripped:
            _flush()
            current_key = None
            current_header = ""
            current_details = []
            continue

        # Power heading line like "*Crush*, 0 points, Init equal to (Qik–2), Terram<br>"
        p_match = re.match(r"^\*([^*]+?)\*,\s*(.*)$", stripped)
        if p_match:
            _flush()
            power_name = p_match.group(1).strip()
            current_key = power_name.lower()
            current_header = stripped
            current_details = []
        elif current_key is not None:
            current_details.append(stripped)

    _flush()
    return powers


def _inject_elemental_sample_powers(
    body_lines: list[str],
    sample_powers: dict[str, tuple[str, list[str]]],
) -> list[str]:
    """Replace 'see insert for details' placeholders and append remaining sample powers."""
    if not sample_powers:
        return body_lines

    result: list[str] = []
    used_keys: set[str] = set()
    last_power_key: str | None = None

    for line in body_lines:
        stripped = line.strip()
        p_match = re.match(r"^\*([^*]+?)\*[,:]", stripped)
        if p_match:
            last_power_key = p_match.group(1).strip().lower()
            result.append(line)
            continue

        if (
            last_power_key is not None
            and last_power_key in sample_powers
            and re.match(r"^see insert\b.*for details\.?$", stripped, re.IGNORECASE)
        ):
            _, detail_lines = sample_powers[last_power_key]
            result.extend(detail_lines)
            used_keys.add(last_power_key)
            last_power_key = None
            continue

        if stripped:
            last_power_key = None
        result.append(line)

    remaining = [
        (header, details)
        for key, (header, details) in sample_powers.items()
        if key not in used_keys
    ]
    if remaining:
        if result and result[-1].strip():
            result.append("")
        result.append("## Additional Sample Powers")
        for header, details in remaining:
            result.append("")
            result.append(header)
            result.extend(details)

    return result


def _apply_link_patterns(
    text: str,
    patterns: list[tuple[re.Pattern[str], str]],
    linked_targets: list[str],
) -> str:
    """Replace non-overlapping matches with Obsidian wikilinks in left-to-right text order."""
    if not patterns:
        return text

    combined = re.compile(
        "|".join(f"(?P<g{i}>{pat.pattern})" for i, (pat, _) in enumerate(patterns)),
        re.IGNORECASE,
    )
    targets = [target_name for _, target_name in patterns]

    # Split on existing wikilinks so we never nest links inside [[...]]
    tokens = re.split(r"(\[\[[^\]]+\]\])", text)
    out_tokens: list[str] = []
    for token in tokens:
        if token.startswith("[[") and token.endswith("]]"):
            out_tokens.append(token)
            continue

        def _repl(match: re.Match[str]) -> str:
            group_name = match.lastgroup
            assert group_name is not None
            idx = int(group_name[1:])
            target = targets[idx]
            linked_targets.append(target)
            return _make_wikilink(target, match.group(0))

        out_tokens.append(combined.sub(_repl, token))

    return "".join(out_tokens)


def _build_combat_weapon_patterns(
    *,
    has_large_claws: bool,
    has_large_teeth: bool,
    has_large_horns: bool,
    kick_is_hooves: bool = False,
) -> list[tuple[re.Pattern[str], str]]:
    """Build ordered (pattern, canonical_target_name) list for Combat / Natural Weapons lines."""
    claw_target = "Large Claws" if has_large_claws else "Claws"
    teeth_target = "Large Teeth" if has_large_teeth else "Teeth"
    horn_target = "Large Horns/Antlers" if has_large_horns else "Horns"
    kick_target = "Hooves" if kick_is_hooves else "Kick"

    return [
        (re.compile(r"\bflaming greatsword\b", re.IGNORECASE), "Great Sword"),
        (re.compile(r"\bgreatsword\b|\bgreat sword\b", re.IGNORECASE), "Great Sword"),
        (re.compile(r"\blong sword\b", re.IGNORECASE), "Long Sword"),
        (re.compile(r"\bshort sword\b", re.IGNORECASE), "Short Sword"),
        (re.compile(r"\blong spear\b", re.IGNORECASE), "Long Spear"),
        (re.compile(r"\bshort spear\b", re.IGNORECASE), "Short Spear"),
        (re.compile(r"\bheater shield\b|\bheater\b", re.IGNORECASE), "Heater Shield"),
        (re.compile(r"\bround shield\b", re.IGNORECASE), "Round Shield"),
        (re.compile(r"\bbuckler shield\b|\bbuckler\b", re.IGNORECASE), "Buckler Shield"),
        (re.compile(r"\bflaming fist\b", re.IGNORECASE), "Fist"),
        (re.compile(r"\bthrown rock\b", re.IGNORECASE), "Stone"),
        (re.compile(r"\blashing tail\b", re.IGNORECASE), "Lashing Tail"),
        (re.compile(r"\bbony claws?\b", re.IGNORECASE), "Claws"),
        (re.compile(r"\blarge claws?\b", re.IGNORECASE), "Large Claws"),
        (re.compile(r"\blarge teeth\b", re.IGNORECASE), "Large Teeth"),
        (re.compile(r"\blarge horns?\b", re.IGNORECASE), "Large Horns/Antlers"),
        (re.compile(r"\bantlers?\b", re.IGNORECASE), "Large Horns/Antlers"),
        (re.compile(r"\bwarhammer\b", re.IGNORECASE), "Warhammer"),
        (re.compile(r"\bcudgel\b", re.IGNORECASE), "Cudgel"),
        (re.compile(r"\bbludgeon\b", re.IGNORECASE), "Bludgeon"),
        (re.compile(r"\bgauntlet\b", re.IGNORECASE), "Gauntlet"),
        (re.compile(r"\blance\b", re.IGNORECASE), "Lance"),
        (re.compile(r"\bmace\b", re.IGNORECASE), "Mace"),
        (re.compile(r"\baxe\b", re.IGNORECASE), "Axe"),
        (re.compile(r"\bclub\b", re.IGNORECASE), "Club"),
        (re.compile(r"\bscythe\b", re.IGNORECASE), "Farm Implement"),
        (re.compile(r"\bswitch\b", re.IGNORECASE), "Switch"),
        (re.compile(r"\bdodge\b", re.IGNORECASE), "Dodge"),
        (re.compile(r"\bfist\b", re.IGNORECASE), "Fist"),
        (re.compile(r"\bkick\b", re.IGNORECASE), kick_target),
        (re.compile(r"\bstone\b", re.IGNORECASE), "Stone"),
        (re.compile(r"\bgrapple\b", re.IGNORECASE), "Grapple"),
        (re.compile(r"\btusks?\b", re.IGNORECASE), "Tusks"),
        (re.compile(r"\bhooves\b|\bhoof\b", re.IGNORECASE), "Hooves"),
        (re.compile(r"\bclaws?\b|\btalons?\b", re.IGNORECASE), claw_target),
        (re.compile(r"\bteeth\b|\bbite\b|\bfangs?\b|\bbeak\b", re.IGNORECASE), teeth_target),
        (re.compile(r"\bhorns?\b", re.IGNORECASE), horn_target),
    ]


def _link_combat_bullet(
    line: str,
    patterns: list[tuple[re.Pattern[str], str]],
    linked_targets: list[str],
) -> str:
    """Link equipment/weapon names in the attack label of a Combat bullet line."""
    # Remove trailing <br> for clean Obsidian list rendering
    cleaned = re.sub(r"<\s*br\s*/?\s*>\s*$", "", line).rstrip()
    m = re.match(r"^(\s*-\s+)(.*)$", cleaned)
    if not m:
        return cleaned
    prefix, rest = m.group(1), m.group(2)

    # Split attack label from stat values (at first ':' or before 'Init')
    if ":" in rest:
        colon_idx = rest.index(":")
        init_match = re.search(r"\bInit\b", rest)
        if init_match and init_match.start() < colon_idx:
            label_part = rest[: init_match.start()]
            stats_part = rest[init_match.start() :]
        else:
            label_part = rest[:colon_idx]
            stats_part = rest[colon_idx:]
    else:
        label_part = rest
        stats_part = ""

    # Skip creature powers listed in Combat (e.g. "Jupiter's Touch Power", "Burn Power", "Noxious Vomit")
    if re.search(r"\bpower\b", label_part, re.IGNORECASE):
        return cleaned

    linked_label = _apply_link_patterns(label_part, patterns, linked_targets)
    return f"{prefix}{linked_label}{stats_part}"


def _format_and_link_body(
    raw_lines: list[str],
    *,
    is_horse: bool = False,
) -> tuple[str, list[str]]:
    """Clean, bold stat-block labels, and inject equipment wikilinks across a creature body.

    Returns:
        Tuple of (formatted_body_text, deduplicated_canonical_equipment_links).
    """
    # Clean page anchors and trailing horizontal rules
    cleaned_lines: list[str] = []
    for line in raw_lines:
        stripped = line.strip()
        if stripped.startswith("<!--"):
            continue
        cleaned_lines.append(line)

    while cleaned_lines and cleaned_lines[-1].strip() in ("", "---"):
        cleaned_lines.pop()

    # Detect natural weapon size upgrades from Qualities and Natural Weapons sections
    nat_and_qual_lines: list[str] = []
    in_nat = False
    for line in cleaned_lines:
        st = line.strip()
        if st.startswith("Qualities:"):
            nat_and_qual_lines.append(st)
            in_nat = False
        elif st.startswith("Natural Weapons:"):
            in_nat = True
        elif in_nat:
            if st.startswith("-"):
                nat_and_qual_lines.append(st)
            elif st:
                in_nat = False

    nat_qual_text = " ".join(nat_and_qual_lines)
    has_large_claws = bool(re.search(r"\blarge claws?\b", nat_qual_text, re.IGNORECASE))
    has_large_teeth = bool(re.search(r"\blarge teeth\b", nat_qual_text, re.IGNORECASE))
    has_large_horns = bool(re.search(r"\blarge horns?\b|\bantlers?\b", nat_qual_text, re.IGNORECASE))

    combat_patterns = _build_combat_weapon_patterns(
        has_large_claws=has_large_claws,
        has_large_teeth=has_large_teeth,
        has_large_horns=has_large_horns,
        kick_is_hooves=False,
    )
    nat_weapon_patterns = _build_combat_weapon_patterns(
        has_large_claws=has_large_claws,
        has_large_teeth=has_large_teeth,
        has_large_horns=has_large_horns,
        kick_is_hooves=is_horse,
    )
    equipment_line_patterns = [*ARMOR_LINK_PATTERNS, *EQUIPMENT_WEAPON_LINK_PATTERNS]

    linked_targets: list[str] = []
    out_lines: list[str] = []
    state = "normal"  # "normal" | "combat" | "natural_weapons" | "after_soak"

    for line in cleaned_lines:
        stripped = line.strip()

        if not stripped:
            out_lines.append("")
            continue

        # Check stat-block field heading
        label_match = STAT_LABEL_RE.match(stripped)
        if label_match:
            label = label_match.group(1)
            rest = label_match.group(2)
            # Normalize inconsistent casing "Fatigue levels" -> "Fatigue Levels"
            display_label = "Fatigue Levels" if label == "Fatigue levels" else label

            if label == "Combat":
                state = "combat"
                out_lines.append(f"**{display_label}:**{rest}")
            elif label == "Natural Weapons":
                state = "natural_weapons"
                out_lines.append(f"**{display_label}:**{rest}")
            elif label == "Equipment":
                state = "normal"
                linked_rest = _apply_link_patterns(rest, equipment_line_patterns, linked_targets)
                out_lines.append(f"**{display_label}:**{linked_rest}")
            elif label == "Soak":
                state = "after_soak"
                linked_rest = _apply_link_patterns(rest, ARMOR_LINK_PATTERNS, linked_targets)
                out_lines.append(f"**{display_label}:**{linked_rest}")
            else:
                state = "normal"
                out_lines.append(f"**{display_label}:**{rest}")
            continue

        if state == "combat":
            if stripped.startswith("-"):
                out_lines.append(_link_combat_bullet(line, combat_patterns, linked_targets))
                continue
            state = "normal"

        elif state == "natural_weapons":
            if stripped.startswith("-"):
                clean_nat = re.sub(r"<\s*br\s*/?\s*>\s*$", "", line).rstrip()
                # Link only the descriptive/name part before Init/Atk stats
                init_m = re.search(r"\bInit\b", clean_nat)
                if init_m:
                    head = clean_nat[: init_m.start()]
                    tail = clean_nat[init_m.start() :]
                    linked_head = _apply_link_patterns(head, nat_weapon_patterns, linked_targets)
                    out_lines.append(f"{linked_head}{tail}")
                else:
                    out_lines.append(
                        _apply_link_patterns(clean_nat, nat_weapon_patterns, linked_targets)
                    )
                continue
            state = "normal"

        elif state == "after_soak":
            if stripped.startswith(r"\*"):
                out_lines.append(_apply_link_patterns(line, ARMOR_LINK_PATTERNS, linked_targets))
                state = "normal"
                continue
            state = "normal"

        out_lines.append(line)

    # Collapse runs of 3+ blank lines to at most 1 blank line
    normalized_lines: list[str] = []
    blank_run = 0
    for line in out_lines:
        if not line.strip():
            blank_run += 1
            if blank_run <= 1:
                normalized_lines.append("")
        else:
            blank_run = 0
            normalized_lines.append(line)

    canonical_equipment = list(dict.fromkeys(_make_wikilink(t) for t in linked_targets))
    return "\n".join(normalized_lines).strip(), canonical_equipment


def _parse_natural_weapons_from_chapter(
    lines: list[str],
    scope_start: int,
    scope_end: int,
    has_lashing_tail: bool,
    source_stem: str | None = None,
) -> list[NaturalWeaponEntry]:
    """Parse natural weapons from the Chapter 13 Natural Weapons Table and Qualities."""
    entries: list[NaturalWeaponEntry] = []

    # 1. Locate Natural Weapons Table (may be inside a '>' blockquote)
    table_idx: int | None = None
    for idx in range(scope_start, scope_end):
        unquoted = re.sub(r"^>\s*", "", lines[idx].strip())
        if unquoted == "### Natural Weapons Table":
            table_idx = idx
            break

    if table_idx is not None:
        in_table = False
        row_idx = 0
        for idx in range(table_idx + 1, scope_end):
            unquoted = re.sub(r"^>\s*", "", lines[idx].strip())
            if unquoted.startswith("|") and unquoted.endswith("|"):
                in_table = True
                cells = [c.strip() for c in unquoted.split("|")[1:-1]]
                row_idx += 1
                # Skip header row and separator row
                if row_idx == 1 or all(bool(c) and all(ch in "-: " for ch in c) for c in cells):
                    continue
                if len(cells) < 5:
                    continue
                raw_name = cells[0].strip()
                # Dodge already exists in Chapter 11 Melee Weapons
                if raw_name.lower() == "dodge":
                    continue
                display_name = "Claws" if raw_name == "Claw" else raw_name
                entries.append(
                    NaturalWeaponEntry(
                        name=display_name,
                        raw_name=raw_name,
                        ability="Brawl",
                        init=parse_stat_int(cells[1]),
                        atk=parse_stat_int(cells[2]),
                        dfn=parse_stat_int(cells[3]),
                        dam=parse_stat_int(cells[4]),
                        extra_aliases=list(NATURAL_WEAPON_ALIASES.get(display_name, [])),
                        body=NATURAL_WEAPON_DESCRIPTIONS.get(
                            display_name,
                            "Natural weapon using the Brawl Ability. Strength, Load, and Cost are not applicable.",
                        ),
                        source_line=idx + 1,
                    )
                )
            elif in_table:
                break

    # 2. Parse Constriction natural weapon from Qualities section
    for idx in range(scope_start, scope_end):
        stripped = lines[idx].strip()
        if stripped.startswith("**Constriction:**"):
            desc = stripped[len("**Constriction:**") :].strip()
            stat_m = re.search(
                r"Init\s+([^\s,]+),\s*Atk\s+([^\s,]+),\s*Dfn\s+([^\s,]+),\s*Dam\s+([^\s,.]+)",
                desc,
                re.IGNORECASE,
            )
            if stat_m:
                entries.append(
                    NaturalWeaponEntry(
                        name="Constriction",
                        raw_name="Constriction",
                        ability="Brawl",
                        init=parse_stat_int(stat_m.group(1)),
                        atk=parse_stat_int(stat_m.group(2)),
                        dfn=parse_stat_int(stat_m.group(3)),
                        dam=parse_stat_int(stat_m.group(4)),
                        body=rewrite_local_links(desc, source_stem=source_stem),
                        source_line=idx + 1,
                    )
                )
            break

    # 3. Add Lashing Tail if referenced by any parsed creature (Pukis, Dragon of the Hearth)
    if has_lashing_tail:
        entries.append(
            NaturalWeaponEntry(
                name="Lashing Tail",
                raw_name="Lashing tail",
                ability="Brawl",
                init=None,
                atk=None,
                dfn=None,
                dam=None,
                body=(
                    "Natural tail-lash attack used by "
                    "[[Pukis-Dragon-of-the-Hearth|Pukis, Dragon of the Hearth]]. "
                    "Generic base weapon statistics are not listed in the Natural Weapons Table."
                ),
            )
        )

    return entries


def _extract_bestiary_extra_equipment(
    creatures: list[CreatureEntry],
) -> tuple[list[ArmorEntry], list[MeleeWeaponEntry]]:
    """Build ArmorEntry and MeleeWeaponEntry notes for non-Chapter-11 Bestiary equipment."""
    extra_armor: list[ArmorEntry] = []
    extra_melee: list[MeleeWeaponEntry] = []

    referenced_links = {link for c in creatures for link in c.equipment}

    if _make_wikilink("Silver Cuirass") in referenced_links:
        extra_armor.append(
            ArmorEntry(
                name="Silver Cuirass",
                raw_name="Silver Cuirass",
                partial_prot=9,
                partial_load=None,
                full_prot=None,
                full_load=None,
                cost=None,
                body=(
                    "Ancient silver cuirass worn by the Roman Daimon [[Honos]], "
                    "providing +9 Protection (derived from Soak +14 with Stamina +5; "
                    "not listed in the Chapter 11 Armor Table, Load and Cost not specified)."
                ),
            )
        )

    if _make_wikilink("Switch") in referenced_links:
        extra_melee.append(
            MeleeWeaponEntry(
                name="Switch",
                raw_name="Switch",
                ability="Single Weapon",
                init=2,
                atk=2,
                dfn=0,
                dam=5,
                strength=None,
                load=None,
                cost=None,
                footnote=(
                    "Derived from Bordelon, a Personal Tormentor "
                    "(not listed in Chapter 11 Melee Weapon Statistics)."
                ),
                body=(
                    "A switch of willow bound with leather, wielded with the Single Weapon Ability "
                    "by [[Bordelon-a-Personal-Tormentor|Bordelon, a Personal Tormentor]]."
                ),
            )
        )

    return extra_armor, extra_melee


def parse_bestiary(
    text: str,
    source_label: str = "source",
    source_stem: str | None = None,
) -> tuple[
    list[CreatureEntry],
    list[NaturalWeaponEntry],
    list[ArmorEntry],
    list[MeleeWeaponEntry],
]:
    """Parse Chapter 13 Bestiary creatures, natural weapons, and extra equipment.

    Returns:
        Tuple of (creatures, natural_weapons, extra_armor, extra_melee_weapons).
    """
    lines = text.splitlines()

    # Scope strictly to Chapter 13 (before Chapter 14 or Reference Guide)
    scope_start: int | None = None
    scope_end = len(lines)
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("# Chapter 13:") and scope_start is None:
            scope_start = idx
        elif scope_start is not None and idx > scope_start and stripped.startswith("# "):
            scope_end = idx
            break

    if scope_start is None:
        raise ValueError(f"Could not locate '# Chapter 13: Bestiary' section in {source_label}.")

    # Segment Chapter 13 into candidate sections while keeping Story Seed h4 inside its creature
    raw_sections: list[tuple[int, int, str, str, str | None, dict[str, tuple[str, list[str]]]]] = []
    # tuple: (start_idx, end_idx, raw_heading, realm, group, sample_powers)

    cur_realm = "Mundane"
    cur_group: str | None = None
    cur_h3_start: int | None = None
    cur_heading: str | None = None
    cur_start: int = scope_start
    cur_sample_powers: dict[str, tuple[str, list[str]]] = {}

    def _flush(end_i: int) -> None:
        nonlocal cur_heading
        if cur_heading is not None:
            raw_sections.append(
                (cur_start, end_i, cur_heading, cur_realm, cur_group, cur_sample_powers)
            )
            cur_heading = None

    for idx in range(scope_start + 1, scope_end):
        stripped = lines[idx].strip()
        m = re.match(r"^(#{2,4})\s+(.*)$", stripped)
        if not m:
            continue
        lvl = len(m.group(1))
        title = m.group(2).strip()

        # Keep inline Story Seed subheadings attached to the creature they belong to
        if lvl == 4 and title.lower().startswith("story seed"):
            continue

        _flush(idx)

        if lvl == 2:
            cur_realm = REALM_HEADING_MAP.get(title.lower(), cur_realm)
            cur_group = "Beast" if cur_realm == "Mundane" else None
            cur_h3_start = None
            cur_sample_powers = {}
        elif lvl == 3:
            cur_group = (
                "Beast"
                if cur_realm == "Mundane"
                else GROUP_HEADING_MAP.get(title.lower())
            )
            cur_h3_start = idx
            cur_sample_powers = {}
            cur_heading = title
            cur_start = idx
        elif lvl == 4:
            # Parse Elemental Sample Powers insert from the parent h3 section when present
            if cur_group == "Elemental" and cur_h3_start is not None:
                cur_sample_powers = _parse_sample_powers_insert(lines[cur_h3_start:idx])
            cur_heading = title
            cur_start = idx

    _flush(scope_end)

    creatures: list[CreatureEntry] = []
    has_lashing_tail = False

    for start_i, end_i, raw_heading, realm, group, sample_powers in raw_sections:
        block_lines = lines[start_i + 1 : end_i]
        if not any(re.match(r"^Characteristics:", ln.strip()) for ln in block_lines):
            continue

        display_name, latin_name, extra_aliases = normalize_creature_name(raw_heading)

        might: int | None = None
        might_form: str | None = None
        size: int | str | None = None
        soak: int | str | None = None
        raw_soak = ""
        confidence: str | None = None
        vis: str | None = None

        for ln in block_lines:
            st = ln.strip()
            might_m = re.match(r"^(Magic|Faerie|Infernal|Divine)\s+Might:\s*(.*)$", st)
            if might_m:
                realm = might_m.group(1)
                might, might_form = _parse_might_line(might_m.group(2))
            elif st.startswith("Size:") and size is None:
                size = _parse_size_value(st[5:])
            elif st.startswith("Soak:") and not raw_soak:
                raw_soak = st[5:].strip()
                soak = _parse_soak_value(raw_soak)
            elif re.match(r"^Confidence(?:\s+Score)?:", st) and confidence is None:
                confidence = st.split(":", 1)[1].strip()
            elif st.startswith("Vis:") and vis is None:
                vis = st[4:].strip()

        enriched_lines = (
            _inject_elemental_sample_powers(block_lines, sample_powers)
            if sample_powers
            else block_lines
        )

        is_horse = latin_name == "Equus" or "horse" in display_name.lower()
        body_text, equipment_links = _format_and_link_body(enriched_lines, is_horse=is_horse)
        body_text = rewrite_local_links(body_text, source_stem=source_stem)

        if _make_wikilink("Lashing Tail") in equipment_links:
            has_lashing_tail = True

        creatures.append(
            CreatureEntry(
                name=display_name,
                raw_name=raw_heading,
                realm=realm,
                might=might,
                might_form=might_form,
                size=size,
                soak=soak,
                raw_soak=raw_soak,
                confidence=confidence,
                creature_group=group,
                latin_name=latin_name,
                equipment=equipment_links,
                vis=vis,
                extra_aliases=extra_aliases,
                body=body_text,
                source_line=start_i + 1,
            )
        )

    natural_weapons = _parse_natural_weapons_from_chapter(
        lines, scope_start, scope_end, has_lashing_tail=has_lashing_tail, source_stem=source_stem
    )
    extra_armor, extra_melee = _extract_bestiary_extra_equipment(creatures)

    return creatures, natural_weapons, extra_armor, extra_melee


def extract_bestiary(
    file_path: Path | str,
) -> tuple[
    list[CreatureEntry],
    list[NaturalWeaponEntry],
    list[ArmorEntry],
    list[MeleeWeaponEntry],
]:
    """Extract all Bestiary creatures, natural weapons, and extra equipment from core rules."""
    path = Path(file_path)
    content = path.read_text(encoding="utf-8")
    return parse_bestiary(content, source_label=str(file_path), source_stem=path.stem)


def format_natural_weapon_frontmatter(entry: NaturalWeaponEntry) -> str:
    """Format YAML frontmatter for a Natural Weapon note."""
    return dump_frontmatter({
        "name": entry.name,
        "category": entry.category,
        "ability": entry.ability,
        "init": entry.init,
        "atk": entry.atk,
        "dfn": entry.dfn,
        "dam": entry.dam,
        "source": entry.source,
        "aliases": entry.aliases,
        "tags": entry.tags,
    })


def format_natural_weapon_markdown(entry: NaturalWeaponEntry) -> str:
    """Format full markdown document for a Natural Weapon note."""
    fm = format_natural_weapon_frontmatter(entry)
    ability_disp = entry.ability_link or entry.ability

    header = f"> [!metadata] **Natural Weapon** | **Ability:** {ability_disp}"
    if entry.source and entry.source != "Definitive Edition":
        header += f" | **Source:** {entry.source}"

    callout = "\n".join([
        header,
        (
            f"> - **Init:** {format_signed_stat(entry.init)} | "
            f"**Atk:** {format_signed_stat(entry.atk)} | "
            f"**Dfn:** {format_signed_stat(entry.dfn)} | "
            f"**Dam:** {format_signed_stat(entry.dam)}"
        ),
    ])

    body = entry.body.strip()
    if body:
        return f"{fm}\n\n# {entry.name}\n\n{callout}\n\n{body}\n"
    return f"{fm}\n\n# {entry.name}\n\n{callout}\n"


def format_creature_frontmatter(entry: CreatureEntry) -> str:
    """Format YAML frontmatter for a Bestiary creature note."""
    return dump_frontmatter({
        "name": entry.name,
        "category": entry.category,
        "realm": entry.realm,
        "might": entry.might,
        "might_form": entry.might_form,
        "size": entry.size,
        "soak": entry.soak,
        "confidence": entry.confidence,
        "creature_group": entry.creature_group,
        "latin_name": entry.latin_name,
        "equipment": entry.equipment,
        "vis": entry.vis,
        "aliases": entry.aliases,
        "tags": entry.tags,
    })


def format_creature_markdown(entry: CreatureEntry) -> str:
    """Format full markdown document for a Bestiary creature note."""
    fm = format_creature_frontmatter(entry)

    header_parts = [f"**{entry.realm} Creature**" if entry.realm != "Mundane" else "**Mundane Beast**"]
    if entry.might is not None:
        might_str = f"{entry.might} ({entry.might_form})" if entry.might_form else str(entry.might)
        header_parts.append(f"**Might:** {might_str}")
    if entry.creature_group and entry.realm != "Mundane":
        header_parts.append(f"**Group:** {entry.creature_group}")

    stat_parts: list[str] = []
    if entry.size is not None:
        size_disp = (
            format_signed_stat(entry.size) if isinstance(entry.size, int) else str(entry.size)
        )
        stat_parts.append(f"**Size:** {size_disp}")
    if entry.soak is not None:
        soak_disp = (
            format_signed_stat(entry.soak) if isinstance(entry.soak, int) else str(entry.soak)
        )
        stat_parts.append(f"**Soak:** {soak_disp}")
    if entry.confidence is not None:
        stat_parts.append(f"**Confidence:** {entry.confidence}")

    callout_lines = [f"> [!metadata] {' | '.join(header_parts)}"]
    if stat_parts:
        callout_lines.append(f"> - {' | '.join(stat_parts)}")
    if entry.equipment:
        callout_lines.append(f"> - **Equipment:** {', '.join(entry.equipment)}")

    callout = "\n".join(callout_lines)
    body = entry.body.strip()
    if body:
        return f"{fm}\n\n# {entry.name}\n\n{callout}\n\n{body}\n"
    return f"{fm}\n\n# {entry.name}\n\n{callout}\n"


def export_bestiary(
    source_path: Path | str,
    output_dir: Path | str,
) -> dict[str, int]:
    """Parse Chapter 13 Bestiary and export creature notes, natural weapons, extra gear, and Bases."""
    source = Path(source_path)
    target_root = Path(output_dir)

    bestiary_dir = target_root / "bestiary"
    natural_dir = target_root / "equipment" / "natural-weapons"
    armor_dir = target_root / "equipment" / "armor"
    melee_dir = target_root / "equipment" / "melee-weapons"

    bestiary_dir.mkdir(parents=True, exist_ok=True)
    natural_dir.mkdir(parents=True, exist_ok=True)

    creatures, natural_weapons, extra_armor, extra_melee = extract_bestiary(source)

    for creature in creatures:
        (bestiary_dir / creature.filename).write_text(
            format_creature_markdown(creature), encoding="utf-8"
        )

    for weapon in natural_weapons:
        (natural_dir / weapon.filename).write_text(
            format_natural_weapon_markdown(weapon), encoding="utf-8"
        )

    if extra_armor:
        armor_dir.mkdir(parents=True, exist_ok=True)
        for armor in extra_armor:
            (armor_dir / armor.filename).write_text(
                format_armor_markdown(armor), encoding="utf-8"
            )

    if extra_melee:
        melee_dir.mkdir(parents=True, exist_ok=True)
        for weapon in extra_melee:
            (melee_dir / weapon.filename).write_text(
                format_melee_weapon_markdown(weapon), encoding="utf-8"
            )

    (target_root / "bestiary.base").write_text(generate_bestiary_base(), encoding="utf-8")
    (target_root / "natural-weapons.base").write_text(
        generate_natural_weapons_base(), encoding="utf-8"
    )

    return {
        "creatures": len(creatures),
        "natural_weapons": len(natural_weapons),
        "extra_armor": len(extra_armor),
        "extra_melee_weapons": len(extra_melee),
    }


__all__ = [
    "CREATURE_NAME_OVERRIDES",
    "GROUP_HEADING_MAP",
    "NATURAL_WEAPON_ALIASES",
    "REALM_HEADING_MAP",
    "export_bestiary",
    "extract_bestiary",
    "format_creature_frontmatter",
    "format_creature_markdown",
    "format_natural_weapon_frontmatter",
    "format_natural_weapon_markdown",
    "normalize_creature_name",
    "parse_bestiary",
]

# SPDX-License-Identifier: MIT
"""Extractor and formatter for Ars Magica Virtues and Flaws."""

import re
from pathlib import Path
from typing import Any

from obsidian_ars_magica.bases import generate_flaws_base, generate_virtues_base
from obsidian_ars_magica.formatters import dump_frontmatter, rewrite_local_links, yaml_quote
from obsidian_ars_magica.models import VirtueFlawEntry

KNOWN_COSTS = [
    "minor or major",
    "major or minor",
    "free",
    "minor",
    "major",
]

KNOWN_TYPES = [
    "general",
    "hermetic",
    "social status",
    "supernatural",
    "personality",
    "story",
    "mythic companion",
    "special",
]

# Implicit thematic mutual-exclusion groups not explicitly cross-referenced in both bodies.
# Applied whenever all members of a pair exist in the parsed corpus.
IMPLICIT_EXCLUSIVITY_GROUPS: dict[str, tuple[str, ...]] = {
    "Wealth": ("Wealthy", "Poor"),
    "Gift Nature": ("Gentle Gift", "Blatant Gift"),
}

_HTML_COMMENT_OR_ANCHOR_RE = re.compile(r"<!--.*?-->|<a\b[^>]*>.*?</a>", re.DOTALL)
_WIKILINK_RE = re.compile(r"\[\[[^\]|]+\|([^\]]+)\]\]|\[\[([^\]]+)\]\]")
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")

# --- Selection multiplicity patterns ---

_EXPLICIT_ONCE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\bmay not (?:take|purchase|choose|pick|have) this (?:virtue|flaw) more than once\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bthis (?:virtue|flaw) may (?:only )?be taken once\b"
        r"(?!\s+for\s+(?:a\s+given|each|any\s+particular))",
        re.IGNORECASE,
    ),
    re.compile(
        r"\byou may only (?:take|purchase|choose|pick) this (?:virtue|flaw) once\b"
        r"(?!\s+for\s+(?:a\s+given|each|any\s+particular))",
        re.IGNORECASE,
    ),
)

_TWICE_PER_CHAR_RE = re.compile(
    r"\btake this (?:virtue|flaw) twice for (?:the same|a single) characteristic\b"
    r".*\b(?:more than one|different) characteristics?\b",
    re.IGNORECASE,
)

_TWICE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:may|can) (?:take|purchase|choose|pick) this (?:virtue|flaw) twice\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bthis (?:virtue|flaw) may be taken twice\b",
        re.IGNORECASE,
    ),
)

_MULTIPLE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:may|can) (?:also )?(?:take|purchase|choose|pick|have(?:,\s*or\s*acquire,)?|acquire) "
        r"(?:this |the )?(?:virtue|flaw|it) "
        r"(?:more than once|multiple times|several times|repeatedly|again for different)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bthis (?:virtue|flaw) may be taken "
        r"(?:more than once|multiple times|several times|repeatedly|once for each)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bmay take this (?:virtue|flaw) once for any particular\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bmay have more than one area of potent magic\b",
        re.IGNORECASE,
    ),
)

_MULTIPLE_NOTE_RULES: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(r"\bsubsequent instance as a minor flaw\b", re.IGNORECASE),
        "once per Supernatural Virtue; Minor after first",
    ),
    (
        re.compile(r"\bno more than half of the character's total virtues\b", re.IGNORECASE),
        "at most half of total Virtues",
    ),
    (
        re.compile(r"\bonly gain a \+3 bonus even if more than one\b", re.IGNORECASE),
        "bonuses do not stack",
    ),
    (
        re.compile(
            r"\b(?:once for (?:a given|each|any particular) ability|different abilit(?:y|ies))\b",
            re.IGNORECASE,
        ),
        "once per Ability",
    ),
    (
        re.compile(r"\bonce for each form\b", re.IGNORECASE),
        "once per Form",
    ),
    (
        re.compile(r"\b(?:different|multiple) forms\b", re.IGNORECASE),
        "different Forms",
    ),
    (
        re.compile(r"\bdifferent realm\b", re.IGNORECASE),
        "once per Realm",
    ),
    (
        re.compile(r"\bdifferent types? of terrain\b", re.IGNORECASE),
        "different terrain types",
    ),
    (
        re.compile(r"\bdifferent category of spells\b", re.IGNORECASE),
        "different spell categories",
    ),
    (
        re.compile(r"\bdifferent immunity\b", re.IGNORECASE),
        "different immunities",
    ),
    (
        re.compile(r"\bmore than one area of potent magic\b", re.IGNORECASE),
        "different areas",
    ),
    (
        re.compile(r"\bdifferent social group\b", re.IGNORECASE),
        "different social groups",
    ),
    (
        re.compile(r"\bdifferent combinations\b", re.IGNORECASE),
        "different Art combinations",
    ),
    (
        re.compile(r"\bdifferent condition\b", re.IGNORECASE),
        "different conditions",
    ),
    (
        re.compile(
            r"\b(?:once for each power|only applies once to a single power"
            r"|not more than once for a single power)\b",
            re.IGNORECASE,
        ),
        "once per Power",
    ),
    (
        re.compile(r"\bif the character has more than one power\b", re.IGNORECASE),
        "if character has multiple Powers",
    ),
)

_SEE_DELEGATION_RE = re.compile(r"\bSee\s+([A-Z][A-Za-z0-9'()/\- ]+?)(?:,|\.|;|\s*\()", re.MULTILINE)

# --- Incompatibility & exclusivity patterns ---

_NEGATIVE_COMPAT_RE = re.compile(
    r"\b(?:"
    r"(?:is |are )?(?:incompatible|not compatible) with"
    r"|(?:cannot|can't|may not|must not) (?:also )?"
    r"(?:take|have|possess|combine|be taken|be combined|start your character with)"
    r"|not able to benefit from"
    r"|prohibited from being"
    r"|no magi may take"
    r"|not available to magi"
    r"|may not take it at all"
    r")\b",
    re.IGNORECASE,
)

# Clauses that introduce exceptions or alternative suggestions rather than exclusions
_PROHIBITION_CUTOFF_RE = re.compile(
    r"(?:,\s*(?:though|although)\b|,\s*but (?:you may|if\b)|[—–-]\s*see\b)",
    re.IGNORECASE,
)

# Leading prerequisite clause such as "Only characters with X may take this Flaw, and ..."
_PREREQUISITE_PREFIX_RE = re.compile(
    r"^only\s+(?:characters|magi)\s+with\b.*?\bmay\s+take\s+this\s+(?:virtue|flaw)\s*,\s*and\s+",
    re.IGNORECASE,
)

# Parenthetical examples such as "(for example, Deficient Technique or Unstructured Caster)"
_EXAMPLE_PAREN_RE = re.compile(r"\(\s*(?:for example|e\.g\.|such as)\b[^)]*\)", re.IGNORECASE)

_MAGICAL_FOCUS_GROUP_RE = re.compile(
    r"\b(?:(?:only (?:have|take)|(?:have|take) only) one magical focus"
    r"|includes a (?:minor|major) magical focus)\b",
    re.IGNORECASE,
)
_SIZE_GROUP_RE = re.compile(
    r"\b(?:cannot take this (?:virtue|flaw) and .*?\b(?:giant blood|large|small frame|dwarf)\b"
    r"|virtues or flaws that affect your size)\b",
    re.IGNORECASE,
)
_FAERIE_BLOOD_GROUP_RE = re.compile(
    r"\bmay not have both faerie blood and strong faerie blood\b",
    re.IGNORECASE,
)
_SLEEP_GROUP_RE = re.compile(
    r"\b(?:may not also take the sleep disorder flaw|not compatible with the night terrors flaw)\b",
    re.IGNORECASE,
)
_CASTING_FATIGUE_GROUP_RE = re.compile(
    r"\bmay not start your character with both vulnerable casting and withstand casting\b",
    re.IGNORECASE,
)


def _normalize_prose(text: str) -> str:
    """Strip markup/links and normalize typography for reliable sentence parsing."""
    cleaned = _HTML_COMMENT_OR_ANCHOR_RE.sub(" ", text)
    cleaned = _WIKILINK_RE.sub(lambda m: m.group(1) or m.group(2) or "", cleaned)
    cleaned = _MD_LINK_RE.sub(r"\1", cleaned)
    cleaned = cleaned.replace("\u2019", "'").replace("\u2018", "'")
    cleaned = cleaned.replace("\u201c", '"').replace("\u201d", '"')
    cleaned = cleaned.replace("\u2014", "—").replace("\u2013", "–")
    return cleaned


def _split_sentences(text: str) -> list[str]:
    """Split markdown prose into normalized, single-line sentences."""
    normalized = _normalize_prose(text)
    sentences: list[str] = []
    for paragraph in re.split(r"\n\s*\n+", normalized):
        flat = " ".join(paragraph.split())
        if not flat:
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", flat):
            s = sentence.strip()
            if s:
                sentences.append(s)
    return sentences


def parse_qualifiers(raw_line: str) -> dict[str, Any]:
    """Parse the italic qualifier line following a Virtue or Flaw heading.

    Example inputs:
        '*Minor, General*<br>'
        '*Major, Hermetic*<br>'
        '*Minor, General, Tainted*<br>'
        '*Free, Social Status, animals only*<br>'
        '*General, Minor*<br>'
        '*Minor, Social Status, Supernatural*<br>'

    Returns a dict with keys: 'cost', 'types', 'properties', 'raw'.
    """
    clean = re.sub(r"<\s*br\s*/?\s*>", "", raw_line).strip()
    if clean.startswith("*") and clean.endswith("*"):
        clean = clean[1:-1].strip()

    tokens = [tok.strip() for tok in clean.split(",") if tok.strip()]

    cost: str = ""
    types: list[str] = []
    properties: list[str] = []

    for token in tokens:
        low = token.lower()

        # Check if token is a cost
        if not cost and low in KNOWN_COSTS:
            # Capitalize standard format
            if low == "free":
                cost = "Free"
            elif low == "minor":
                cost = "Minor"
            elif low == "major":
                cost = "Major"
            elif low in ("minor or major", "major or minor"):
                cost = "Minor or Major"
            continue

        # Check if token is a known type or compound type expression (e.g. 'General and Hermetic')
        if low in KNOWN_TYPES or any(f" {sep} " in low for sep in ["and", "or"]):
            # Preserve title-cased components
            types.append(token)
        else:
            # Otherwise it's a qualifier property, like 'Tainted' or 'animals only'
            properties.append(token)

    return {
        "cost": cost,
        "types": types,
        "properties": properties,
        "raw": raw_line.strip(),
    }


def _extract_multiple_selection_note(sentence: str) -> str | None:
    """Extract a concise normalized restriction note from a multiplicity sentence."""
    for pattern, note in _MULTIPLE_NOTE_RULES:
        if pattern.search(sentence):
            return note
    return None


def parse_selection_rules(body: str) -> tuple[str, str | None]:
    """Parse Virtue or Flaw rules text to determine selection multiplicity.

    Returns:
        Tuple of ``(selection, selection_note)`` where ``selection`` is one of
        ``"Once"``, ``"Twice"``, or ``"Multiple"``, and ``selection_note`` is an
        optional short explanation of target/stacking restrictions.
    """
    sentences = _split_sentences(body)

    # 1. Explicit "may not take more than once" / "may only be taken once" guard
    for sentence in sentences:
        if any(pat.search(sentence) for pat in _EXPLICIT_ONCE_PATTERNS):
            return "Once", None

    # 2. Twice per same Characteristic + multiple different Characteristics
    for sentence in sentences:
        if _TWICE_PER_CHAR_RE.search(sentence):
            return "Multiple", "up to twice per Characteristic, multiple Characteristics"

    # 3. Capped at Twice
    for sentence in sentences:
        if any(pat.search(sentence) for pat in _TWICE_PATTERNS):
            low = sentence.lower()
            if "two different arts" in low:
                return "Twice", "different Arts"
            if "two different abilities" in low:
                return "Twice", "different Abilities"
            if "two different forms" in low:
                return "Twice", "different Forms"
            return "Twice", None

    # 4. Multiple selections (unlimited or once per distinct target)
    for sentence in sentences:
        if any(pat.search(sentence) for pat in _MULTIPLE_PATTERNS):
            return "Multiple", _extract_multiple_selection_note(sentence)

    return "Once", None


def _resolve_selection_delegations(entries: list[VirtueFlawEntry]) -> None:
    """Resolve short entries that delegate rules to another entry via 'See <Name>'."""
    by_name = {entry.name: entry for entry in entries}
    for entry in entries:
        if entry.selection != "Once":
            continue
        plain_body = _normalize_prose(entry.body)
        if len(plain_body) > 300:
            continue
        for match in _SEE_DELEGATION_RE.finditer(plain_body):
            target_name = match.group(1).strip()
            target = by_name.get(target_name)
            if target is not None and target.name != entry.name and target.selection != "Once":
                entry.selection = target.selection
                entry.selection_note = target.selection_note
                break


def _append_note(existing: str | None, note: str) -> str:
    """Append a non-duplicate sentence/clause to an optional note string."""
    if not existing:
        return note
    if note in existing:
        return existing
    return f"{existing}; {note}"


def _resolve_exclusivities(entries: list[VirtueFlawEntry]) -> None:
    """Parse incompatibility & exclusivity rules across all Virtues and Flaws symmetrically."""
    by_name: dict[str, VirtueFlawEntry] = {entry.name: entry for entry in entries}
    known_names = set(by_name.keys())

    # Precompile exact name matchers (longest first to avoid partial overlaps)
    name_patterns: list[tuple[str, re.Pattern[str]]] = [
        (name, re.compile(r"(?<!\w)" + re.escape(name) + r"(?!\w)"))
        for name in sorted(known_names, key=len, reverse=True)
    ]

    groups: dict[str, set[str]] = {}
    directed_pairs: list[tuple[str, str]] = []
    notes_by_entry: dict[str, list[str]] = {name: [] for name in known_names}

    def _add_note(entry_name: str, note: str) -> None:
        if entry_name in notes_by_entry and note not in notes_by_entry[entry_name]:
            notes_by_entry[entry_name].append(note)

    def _add_group_member(group_name: str, member_name: str) -> None:
        if member_name in known_names:
            groups.setdefault(group_name, set()).add(member_name)

    def _add_pair(a: str, b: str) -> None:
        if a in known_names and b in known_names and a != b:
            directed_pairs.append((a, b))

    for entry in entries:
        sentences = _split_sentences(entry.body)

        for sentence in sentences:
            # --- 1. Exclusivity groups ---
            if _MAGICAL_FOCUS_GROUP_RE.search(sentence):
                _add_group_member("Magical Focus", entry.name)

            if _SIZE_GROUP_RE.search(sentence):
                _add_group_member("Size", entry.name)
                for size_member in ("Giant Blood", "Large", "Small Frame", "Dwarf"):
                    _add_group_member("Size", size_member)

            if _FAERIE_BLOOD_GROUP_RE.search(sentence):
                _add_group_member("Faerie Blood", "Faerie Blood")
                _add_group_member("Faerie Blood", "Strong Faerie Blood")

            if _SLEEP_GROUP_RE.search(sentence):
                _add_group_member("Sleep", "Night Terrors")
                _add_group_member("Sleep", "Sleep Disorder")

            if _CASTING_FATIGUE_GROUP_RE.search(sentence):
                _add_group_member("Casting Fatigue", "Withstand Casting")
                _add_group_member("Casting Fatigue", "Vulnerable Casting")
                _add_note("Withstand Casting", "Cannot start with both at character creation")
                _add_note("Vulnerable Casting", "Cannot start with both at character creation")

            # --- 2. General negative compatibility clauses (evaluated per semicolon clause) ---
            for raw_clause in sentence.split(";"):
                clause = raw_clause.strip()
                if not clause or not _NEGATIVE_COMPAT_RE.search(clause):
                    continue

                # Trim leading prerequisite clauses and trailing exception/suggestion clauses
                prohibition = _PREREQUISITE_PREFIX_RE.sub("", clause)
                prohibition = _PROHIBITION_CUTOFF_RE.split(prohibition, maxsplit=1)[0]
                prohibition_clean = _EXAMPLE_PAREN_RE.sub("", prohibition)
                low_proh = prohibition_clean.lower()

                # Direct matches against canonical Virtue/Flaw names
                matched_targets: set[str] = set()
                for candidate_name, pat in name_patterns:
                    if candidate_name == entry.name:
                        continue
                    if pat.search(prohibition_clean):
                        matched_targets.add(candidate_name)

                # Prose alias expansions for domain-specific phrasings in the Core Rules
                if "puissant artes liberales" in low_proh and "Puissant Ability" in known_names:
                    matched_targets.add("Puissant Ability")
                    _add_note(entry.name, "Incompatible with Puissant Ability (Artes Liberales)")
                    _add_note(
                        "Puissant Ability",
                        f"Incompatible with {entry.name} for Artes Liberales",
                    )

                if "for the same lore" in low_proh and "Puissant Ability" in matched_targets:
                    _add_note(entry.name, "Incompatible with Puissant Ability for the same Lore")
                    _add_note(
                        "Puissant Ability",
                        f"Incompatible with {entry.name} for the same Lore",
                    )

                if re.search(r"\bwith a deficiency\b", low_proh):
                    for target in ("Deficient Form", "Deficient Technique"):
                        if target in known_names:
                            matched_targets.add(target)

                if re.search(r"\bgiant,\s*mythic,\s*or\s*faerie blood\b", low_proh):
                    for target in ("Giant Blood", "Mythic Blood", "Faerie Blood"):
                        if target in known_names:
                            matched_targets.add(target)

                if (
                    re.search(r"\b(?:no magi may take|not available to magi)\b", low_proh)
                    and "Hermetic Magus" in known_names
                ):
                    matched_targets.add("Hermetic Magus")

                if re.search(r"\boffensive to beings of this sort\b", low_proh):
                    if "Offensive to (Beings)" in known_names:
                        matched_targets.add("Offensive to (Beings)")
                    if "gentle gift" in sentence.lower() or "inoffensive to them" in sentence.lower():
                        _add_note(
                            entry.name,
                            "Characters with The Gift may take this only with Gentle Gift "
                            "or Inoffensive to (Beings)",
                        )
                        if "The Gift" in matched_targets:
                            _add_note(
                                "The Gift",
                                f"May take {entry.name} only with Gentle Gift "
                                "or Inoffensive to (Beings)",
                            )

                # Conditional & category-wide caveats
                if entry.name == "Priest" and "Poor" in matched_targets:
                    _add_note("Priest", "Parish priests cannot take Poor")
                    _add_note("Poor", "Parish priests (Priest) cannot take Poor")

                if entry.name == "Warped Senses" and matched_targets:
                    _add_note(
                        "Warped Senses",
                        "Incompatible with Blind, Deaf, Keen Vision, or Sharp Ears "
                        "for the matching sense",
                    )
                    for sense_target in matched_targets:
                        _add_note(
                            sense_target,
                            "Incompatible with Warped Senses for the matching sense",
                        )

                if "hermetic virtues or flaws" in low_proh:
                    _add_note(entry.name, "Also incompatible with Hermetic Virtues and Flaws")

                if re.search(
                    r"\baffiliates (?:her|him|them) with a realm other than the infernal\b",
                    low_proh,
                ):
                    _add_note(
                        entry.name,
                        "Also incompatible with Virtues affiliated with non-Infernal realms",
                    )

                if re.search(r"\bany virtue that gives you such a reputation\b", low_proh):
                    _add_note(
                        entry.name,
                        "Incompatible with any Virtue granting a positive Reputation",
                    )

                if re.search(r"\bflaw that is only appropriate to hermetic magic\b", low_proh):
                    _add_note(
                        entry.name,
                        "Incompatible with Flaws only appropriate to Hermetic Magic",
                    )

                if re.search(
                    r"\brestrictions or necessary conditions that have the same\b",
                    low_proh,
                ):
                    _add_note(
                        entry.name,
                        "Incompatible with Restrictions or Necessary Conditions using "
                        "the same condition",
                    )

                for target in matched_targets:
                    _add_pair(entry.name, target)

    # --- 3. Implicit thematic exclusivity groups (only when all members are present) ---
    for group_name, members in IMPLICIT_EXCLUSIVITY_GROUPS.items():
        if all(m in known_names for m in members):
            for member in members:
                _add_group_member(group_name, member)

    # --- 4. Assign exclusivity groups and propagate all pairs symmetrically ---
    incompat_map: dict[str, set[str]] = {name: set() for name in known_names}

    for group_name, members in groups.items():
        if len(members) < 2:
            continue
        for member in members:
            # Prefer a specific exclusivity group if unset
            if by_name[member].exclusivity_group is None:
                by_name[member].exclusivity_group = group_name
            for other in members:
                if other != member:
                    incompat_map[member].add(other)

    for a, b in directed_pairs:
        incompat_map[a].add(b)
        incompat_map[b].add(a)

    for name, entry in by_name.items():
        entry.incompatible_with = sorted(incompat_map[name])
        if notes_by_entry[name]:
            combined: str | None = None
            for note in notes_by_entry[name]:
                combined = _append_note(combined, note)
            entry.incompatibility_note = combined


def format_frontmatter(entry: VirtueFlawEntry) -> str:
    """Format the YAML frontmatter for an entry."""
    return dump_frontmatter({
        "name": entry.name,
        "category": entry.category,
        "cost": entry.cost,
        "type": entry.types,
        "properties": entry.properties,
        "selection": entry.selection,
        "selection_note": entry.selection_note,
        "exclusivity_group": entry.exclusivity_group,
        "incompatible_with": entry.incompatible_links,
        "incompatibility_note": entry.incompatibility_note,
        "aliases": entry.aliases,
        "tags": entry.tags,
    })


def format_entry_markdown(entry: VirtueFlawEntry) -> str:
    """Format full markdown document with frontmatter, H1 heading, and body."""
    frontmatter = format_frontmatter(entry)
    body_text = entry.body.strip()
    return f"{frontmatter}\n\n# {entry.name}\n\n{body_text}\n"


def _parse_section_entries(
    lines: list[str],
    start_line_idx: int,
    end_line_idx: int,
    category: str,
    source_stem: str | None = None,
) -> list[VirtueFlawEntry]:
    """Parse Level 4 entries within a given line range."""
    entries: list[VirtueFlawEntry] = []
    i = start_line_idx

    while i < end_line_idx:
        line = lines[i]
        if line.startswith("#### "):
            entry_name = line[5:].strip()
            source_line = i + 1

            # The immediately following line contains the italic qualifiers
            qualifier_line = lines[i + 1].strip() if i + 1 < end_line_idx else ""
            parsed = parse_qualifiers(qualifier_line)

            # Find start of body
            k = i + 2
            while k < end_line_idx and not lines[k].strip():
                k += 1

            # Find end of body (next #### heading, ## section heading, or end marker)
            next_entry = k
            while next_entry < end_line_idx:
                next_line = lines[next_entry]
                if next_line.startswith(("#### ", "## ")):
                    break
                if next_line.startswith("---") and (
                    next_entry + 1 < end_line_idx and lines[next_entry + 1].startswith(">")
                ):
                    # Section end marker before Chapter 5
                    break
                next_entry += 1

            body_lines = lines[k:next_entry]
            body_text = rewrite_local_links(
                "".join(body_lines).strip(),
                source_stem=source_stem,
            )
            selection, selection_note = parse_selection_rules(body_text)

            entry = VirtueFlawEntry(
                name=entry_name,
                category=category,
                cost=parsed["cost"],
                types=parsed["types"],
                properties=parsed["properties"],
                raw_qualifiers=parsed["raw"],
                selection=selection,
                selection_note=selection_note,
                body=body_text,
                source_line=source_line,
            )
            entries.append(entry)
            i = next_entry
        else:
            i += 1

    return entries


def parse_virtues_and_flaws(
    text: str,
    source_label: str = "source",
    source_stem: str | None = None,
) -> tuple[list[VirtueFlawEntry], list[VirtueFlawEntry]]:
    """Extract all Virtues and Flaws from rules markdown text.

    Returns:
        tuple (virtues, flaws)
    """
    lines = text.splitlines(keepends=True)

    virtues_start: int | None = None
    list_of_flaws_idx: int | None = None
    flaws_start: int | None = None
    chapter_5_idx: int | None = None

    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped == "## Virtues" and virtues_start is None:
            virtues_start = idx
        elif stripped == "## List of Flaws" and list_of_flaws_idx is None:
            list_of_flaws_idx = idx
        elif stripped == "## Flaws" and flaws_start is None:
            flaws_start = idx
        elif stripped.startswith("# Chapter 5:") and chapter_5_idx is None:
            chapter_5_idx = idx

    if (
        virtues_start is None
        or list_of_flaws_idx is None
        or flaws_start is None
        or chapter_5_idx is None
    ):
        raise ValueError(
            f"Could not locate required section boundaries in {source_label}. "
            f"Found: Virtues={virtues_start}, ListOfFlaws={list_of_flaws_idx}, "
            f"Flaws={flaws_start}, Chapter5={chapter_5_idx}"
        )

    virtues = _parse_section_entries(
        lines, virtues_start, list_of_flaws_idx, "Virtue", source_stem=source_stem
    )
    flaws = _parse_section_entries(
        lines, flaws_start, chapter_5_idx, "Flaw", source_stem=source_stem
    )

    all_entries = virtues + flaws
    _resolve_selection_delegations(all_entries)
    _resolve_exclusivities(all_entries)

    return virtues, flaws


def extract_virtues_and_flaws(
    file_path: Path | str,
) -> tuple[list[VirtueFlawEntry], list[VirtueFlawEntry]]:
    """Extract all Virtues and Flaws from the core rules markdown file."""
    path = Path(file_path)
    content = path.read_text(encoding="utf-8")
    return parse_virtues_and_flaws(content, source_label=str(file_path), source_stem=path.stem)


def export_virtues_and_flaws(
    source_path: Path | str,
    output_dir: Path | str,
) -> dict[str, int]:
    """Parse core rules and export individual Virtue and Flaw notes."""
    source = Path(source_path)
    target_root = Path(output_dir)

    virtues_dir = target_root / "virtues"
    flaws_dir = target_root / "flaws"

    virtues_dir.mkdir(parents=True, exist_ok=True)
    flaws_dir.mkdir(parents=True, exist_ok=True)

    virtues, flaws = extract_virtues_and_flaws(source)

    for v in virtues:
        file_path = virtues_dir / v.filename
        content = format_entry_markdown(v)
        file_path.write_text(content, encoding="utf-8")

    for f in flaws:
        file_path = flaws_dir / f.filename
        content = format_entry_markdown(f)
        file_path.write_text(content, encoding="utf-8")

    # Generate standalone virtues.base and flaws.base database files
    virtues_base_path = target_root / "virtues.base"
    virtues_base_path.write_text(generate_virtues_base(), encoding="utf-8")

    flaws_base_path = target_root / "flaws.base"
    flaws_base_path.write_text(generate_flaws_base(), encoding="utf-8")

    return {
        "virtues": len(virtues),
        "flaws": len(flaws),
    }


__all__ = [
    "IMPLICIT_EXCLUSIVITY_GROUPS",
    "KNOWN_COSTS",
    "KNOWN_TYPES",
    "export_virtues_and_flaws",
    "extract_virtues_and_flaws",
    "format_entry_markdown",
    "format_frontmatter",
    "parse_qualifiers",
    "parse_selection_rules",
    "parse_virtues_and_flaws",
    "yaml_quote",
]

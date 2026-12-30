# SPDX-License-Identifier: MIT
"""Extractor and formatter for Ars Magica Virtues and Flaws."""

import re
from pathlib import Path
from typing import Any

from obsidian_ars_magica.bases import generate_flaws_base, generate_virtues_base
from obsidian_ars_magica.formatters import dump_frontmatter, rewrite_local_links, yaml_quote
from obsidian_ars_magica.models import SidebarEntry, VirtueFlawEntry
from obsidian_ars_magica.sidebars import (
    GENERIC_SIDEBAR_TITLES,
    RawSidebar,
    contains_phrase,
    format_related_sidebars_footer,
    format_sidebar_frontmatter,
    format_sidebar_markdown,
    heading_matches_entry,
    is_section_end_marker,
    make_unique_sidebar_name,
    normalize_plain_text,
    significant_tokens,
    singularize_word,
    split_entry_and_sidebars,
    unwrap_sidebar_markdown,
)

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

KNOWN_ABILITY_TYPES: tuple[str, ...] = (
    "Academic",
    "Arcane",
    "Martial",
    "Supernatural",
)

_ABILITY_TYPE_ORDER: dict[str, int] = {
    ability_type: idx for idx, ability_type in enumerate(KNOWN_ABILITY_TYPES)
}

# Implicit thematic mutual-exclusion groups not explicitly cross-referenced in both bodies.
# Applied whenever all members of a pair exist in the parsed corpus.
IMPLICIT_EXCLUSIVITY_GROUPS: dict[str, tuple[str, ...]] = {
    "Wealth": ("Wealthy", "Poor"),
    "Gift Nature": ("Gentle Gift", "Blatant Gift"),
}

_SIDEBAR_WINDOW = 3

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

# --- Ability-type & Supernatural Ability unlock patterns ---

_ABILITY_TYPE_TOKEN_RE = re.compile(r"\b(Academic|Arcane|Martial)\b", re.IGNORECASE)

_ABILITY_CHOICE_PATTERNS: tuple[re.Pattern[str], ...] = (
    # e.g. "You may take one group of restricted Abilities ..., either Martial, Academic, or Arcane Abilities."
    # e.g. "You may take one restricted group of Abilities ..., such as Academic or Martial Abilities."
    re.compile(
        r"\b(?:may|can)\s+(?:also\s+)?(?:take|purchase|buy|learn|select|acquire)\s+"
        r"one\s+(?:group\s+of\s+restricted|restricted\s+group\s+of)\s+abilities\b",
        re.IGNORECASE,
    ),
    # e.g. "You may take either Arcane or Academic Abilities, but not both, at character creation."
    re.compile(
        r"\b(?:may|can)\s+(?:also\s+)?(?:take|purchase|buy|learn|select|acquire)\s+"
        r"either\s+(?:(?:academic|arcane|martial)(?:,\s*(?:or\s+)?|\s+or\s+))+"
        r"(?:academic|arcane|martial)\s+(?:abilities|skills)\b",
        re.IGNORECASE,
    ),
)

_RESTRICTED_TYPE_LIST_EXPR = (
    r"(?:(?:academic|arcane|martial)(?:,\s*(?:and\s+)?|\s+and\s+))*(?:academic|arcane|martial)"
)

_DIRECT_ABILITY_TYPE_PATTERNS: tuple[re.Pattern[str], ...] = (
    # Active permission: "may take Academic Abilities", "is allowed to learn Martial Abilities",
    # "can spend experience points on Arcane Abilities", "may take Academic skills".
    # Rejects definite-article enumerations such as "the Academic Abilities: Latin and Artes Liberales".
    re.compile(
        r"\b(?:may|can|(?:is|are)\s+allowed\s+to)\s+"
        r"(?:also\s+)?"
        r"(?:take|purchase|buy|learn|select|acquire|spend\s+experience\s+points\s+on)\s+"
        r"(?:any\s+)?"
        rf"(?P<types>{_RESTRICTED_TYPE_LIST_EXPR})\s+"
        r"(?:abilit(?:y|ies)|skills)\b(?!\s*:)",
        re.IGNORECASE,
    ),
    # Passive permission: "Academic Abilities may be bought for the character"
    re.compile(
        rf"\b(?P<types>{_RESTRICTED_TYPE_LIST_EXPR})\s+"
        r"abilities\s+may\s+be\s+(?:bought|taken|purchased|learned|selected|acquired)\b",
        re.IGNORECASE,
    ),
    # Mandatory university training XP: "must be spent on Latin and Academic Abilities"
    re.compile(
        r"\bmust\s+be\s+spent\s+on\s+"
        r"(?:[A-Za-z][A-Za-z' -]*?\s+and\s+)?"
        rf"(?P<types>{_RESTRICTED_TYPE_LIST_EXPR})\s+"
        r"abilities\b",
        re.IGNORECASE,
    ),
)

_SUPERNATURAL_ABILITY_GRANT_PATTERNS: tuple[re.Pattern[str], ...] = (
    # e.g. "Choosing this Virtue confers the [Supernatural] Ability Second Sight 1"
    # e.g. "This Virtue bestows the Ability Font of Knowledge 1."
    # e.g. "This Virtue gives the character the Supernatural Ability of Corpse Magic, at a score of 1."
    # e.g. "This gives her the Supernatural Ability Hex at 1."
    # e.g. "She gains the Supernatural Ability Induction (page 166) with a score of 1."
    re.compile(
        r"\b(?:confers|bestows|gives\s+(?:the\s+character|her|him|you)|gains)\s+"
        r"the\s+(?P<sup_kw>Supernatural\s+)?Ability\s+(?:of\s+)?"
        r"(?P<name>[A-Z][A-Za-z0-9'()\- ]+?)"
        r"(?:\s*\(page\s+\d+\))?"
        r"(?:,?\s+(?:at(?:\s+a\s+score\s+of)?|with\s+a\s+score\s+of))?\s+1\b",
    ),
    # e.g. "Selecting this Virtue gives the character the Crafter's Healing Ability at a score of 1."
    re.compile(
        r"\b(?:gives|grants|confers\s+on)\s+(?:the\s+character|her|him|you)\s+"
        r"the\s+(?P<name>[A-Z][A-Za-z0-9'()\- ]+?)\s+(?P<sup_kw>Supernatural\s+)?Ability\s+"
        r"(?:at(?:\s+a\s+score\s+of)?|with\s+a\s+score\s+of)\s+1\b",
    ),
    # e.g. "This Virtue grants a score of 1 in the Supernatural Ability Summon Animals."
    re.compile(
        r"\bgrants\s+a\s+score\s+of\s+1\s+in\s+the\s+(?P<sup_kw>Supernatural\s+)Ability\s+"
        r"(?P<name>[A-Z][A-Za-z0-9'()\- ]+?)(?:\s*\(page\s+\d+\))?(?:[.,;]|$)",
    ),
)

_MAGICAL_BLOOD_SUPERNATURAL_RE = re.compile(
    r"\bgains\s+an\s+appropriate\s+Supernatural\s+Ability\s*"
    r"\(one\s+associated\s+with\s+a\s+Minor\s+Virtue\)",
    re.IGNORECASE,
)

_ABILITY_DELEGATION_PATTERNS: tuple[re.Pattern[str], ...] = (
    # Same-as / benefits / effects delegation:
    # e.g. "This is the same as the Knight Virtue"
    # e.g. "This Virtue offers the same benefits as Doctor in (Faculty)."
    # e.g. "This Virtue includes the effects of the Brother-Knight Virtue"
    re.compile(
        r"\b(?:is\s+the\s+same\s+as|offers\s+the\s+same\s+benefits\s+as|"
        r"includes\s+the\s+effects\s+of)\s+(?:the\s+)?"
        r"(?P<target>[A-Z][A-Za-z0-9'()/\- ]+?)"
        r"(?:\s+(?:Minor|Major)\s+)?(?:\s+(?:Virtue|Flaw))?(?=[,.;]|$)",
    ),
    # Free Virtue/Flaw grant:
    # e.g. "This gives you the Virtue Second Sight (see page 106) at no cost"
    # e.g. "This Virtue grants the Second Sight Virtue for free"
    # e.g. "You get the Dowsing Virtue for free."
    re.compile(
        r"\b(?:gives\s+(?:you|the\s+character|her|him)|grants|gets?)\s+the\s+"
        r"(?:(?:Virtue|Flaw)\s+(?P<target_after>[A-Z][A-Za-z0-9'()/\- ]+?)"
        r"(?:\s*\([^)]*\))?\s+(?:at\s+no\s+cost|for\s+free)"
        r"|(?P<target_before>[A-Z][A-Za-z0-9'()/\- ]+?)\s+"
        r"(?:(?:Minor|Major)\s+)?(?:Virtue|Flaw)\s+(?:for\s+free|at\s+no\s+cost|free\b))",
    ),
)


def _normalize_prose(text: str) -> str:
    """Strip markup/links and normalize typography for reliable sentence parsing."""
    return normalize_plain_text(text)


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


def _sort_ability_types(types: set[str] | list[str]) -> list[str]:
    """Return deduplicated Ability Types in canonical order."""
    return sorted(set(types), key=lambda t: (_ABILITY_TYPE_ORDER.get(t, 99), t))


def _normalize_entry_key(name: str) -> str:
    """Normalize an entry name for tolerant delegation lookups (e.g. 'Brother-Knight')."""
    return re.sub(r"[\s\-–—]+", " ", name.strip().lower())


def parse_ability_type_unlocks(
    body: str,
    entry_types: list[str] | None = None,
) -> tuple[list[str], list[str], str | None]:
    """Parse Virtue or Flaw rules text to determine unlocked Ability Types and Abilities.

    Args:
        body: Raw or link-rewritten markdown body text of the Virtue or Flaw.
        entry_types: Optional qualifier types for the entry (e.g. ``["Supernatural"]``).
            When provided, untagged ``"Ability <Name> 1"`` grants are only treated as
            Supernatural Abilities on Supernatural entries.

    Returns:
        Tuple of ``(unlocks_ability_types, unlocks_abilities, unlocks_ability_types_note)``.
    """
    sentences = _split_sentences(body)
    types_found: set[str] = set()
    abilities_found: set[str] = set()
    note: str | None = None

    is_supernatural_entry = entry_types is None or any(
        "supernatural" in t.lower() for t in entry_types
    )

    for sentence in sentences:
        # 1. Choice-of-type unlocks (e.g. Custos, Templar Specialist, Wise One)
        choice_matched = False
        for choice_pat in _ABILITY_CHOICE_PATTERNS:
            m_choice = choice_pat.search(sentence)
            if m_choice:
                extracted = [
                    tok.capitalize()
                    for tok in _ABILITY_TYPE_TOKEN_RE.findall(sentence[m_choice.start() :])
                ]
                if extracted:
                    types_found.update(extracted)
                    note = _append_note(note, "Choose one")
                    choice_matched = True
                    break
        if choice_matched:
            continue

        # 2. Direct full-type unlocks (Academic, Arcane, Martial)
        for direct_pat in _DIRECT_ABILITY_TYPE_PATTERNS:
            for match in direct_pat.finditer(sentence):
                for tok in _ABILITY_TYPE_TOKEN_RE.findall(match.group("types")):
                    types_found.add(tok.capitalize())

        # 3. Direct specific Supernatural Ability grants (score of 1)
        for sup_pat in _SUPERNATURAL_ABILITY_GRANT_PATTERNS:
            for match in sup_pat.finditer(sentence):
                has_sup_kw = bool(match.group("sup_kw"))
                if not has_sup_kw and not is_supernatural_entry:
                    continue
                ability_name = match.group("name").strip().rstrip(",")
                if ability_name:
                    types_found.add("Supernatural")
                    abilities_found.add(ability_name)

        # 4. Conditional Supernatural Ability grant (Magical Blood: Magic Spirit bloodline)
        if _MAGICAL_BLOOD_SUPERNATURAL_RE.search(sentence):
            types_found.add("Supernatural")
            note = _append_note(
                note,
                "Magic Spirit bloodline only; one Minor Supernatural Ability",
            )

    return _sort_ability_types(types_found), sorted(abilities_found), note


def _resolve_ability_type_delegations(entries: list[VirtueFlawEntry]) -> None:
    """Propagate ability-type and specific Ability unlocks across delegated/free Virtues."""
    by_key: dict[str, VirtueFlawEntry] = {
        _normalize_entry_key(entry.name): entry for entry in entries
    }

    # Iterate until convergence in case of multi-hop delegations
    changed = True
    while changed:
        changed = False
        for entry in entries:
            sentences = _split_sentences(entry.body)
            for sentence in sentences:
                for pat in _ABILITY_DELEGATION_PATTERNS:
                    for match in pat.finditer(sentence):
                        raw_target = (
                            match.groupdict().get("target")
                            or match.groupdict().get("target_after")
                            or match.groupdict().get("target_before")
                        )
                        if not raw_target:
                            continue
                        target = by_key.get(_normalize_entry_key(raw_target))
                        if target is None or target.name == entry.name:
                            continue
                        if not target.unlocks_ability_types and not target.unlocks_abilities:
                            continue

                        merged_types = _sort_ability_types(
                            set(entry.unlocks_ability_types) | set(target.unlocks_ability_types)
                        )
                        merged_abilities = sorted(
                            set(entry.unlocks_abilities) | set(target.unlocks_abilities)
                        )
                        merged_note = entry.unlocks_ability_types_note
                        if target.unlocks_ability_types_note:
                            merged_note = _append_note(
                                merged_note, target.unlocks_ability_types_note
                            )

                        if (
                            merged_types != entry.unlocks_ability_types
                            or merged_abilities != entry.unlocks_abilities
                            or merged_note != entry.unlocks_ability_types_note
                        ):
                            entry.unlocks_ability_types = merged_types
                            entry.unlocks_abilities = merged_abilities
                            entry.unlocks_ability_types_note = merged_note
                            changed = True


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
        "unlocks_ability_types": entry.unlocks_ability_types,
        "unlocks_abilities": entry.unlocked_ability_links,
        "unlocks_ability_types_note": entry.unlocks_ability_types_note,
        "sidebars": entry.sidebar_links,
        "aliases": entry.aliases,
        "tags": entry.tags,
    })


def format_entry_markdown(entry: VirtueFlawEntry) -> str:
    """Format full markdown document with frontmatter, H1 heading, and body."""
    frontmatter = format_frontmatter(entry)
    body_text = entry.body.strip()
    footer = format_related_sidebars_footer(entry.sidebar_links)
    if footer:
        return f"{frontmatter}\n\n# {entry.name}\n\n{body_text}\n\n{footer}\n"
    return f"{frontmatter}\n\n# {entry.name}\n\n{body_text}\n"


def _find_related_entries_for_sidebar(
    sb: RawSidebar,
    section_entries: list[VirtueFlawEntry],
    all_entries: list[VirtueFlawEntry],
) -> list[VirtueFlawEntry]:
    """Find all Virtues and Flaws relevant to a multi-entry sidebar."""
    related: list[VirtueFlawEntry] = []

    # Pattern 1: "<Topic> Characters" sidebars (e.g. "Animal Characters")
    char_match = re.match(r"^(.+?)\s+characters?$", sb.title.strip(), re.IGNORECASE)
    if char_match:
        topic = singularize_word(char_match.group(1).strip().lower())
        char_phrase_re = re.compile(
            rf"\b{re.escape(topic)}s?\s+characters?\b",
            re.IGNORECASE,
        )
        for entry in all_entries:
            prop_tokens: set[str] = set()
            for prop in entry.properties:
                prop_tokens.update(significant_tokens(prop))
            if topic in prop_tokens or char_phrase_re.search(entry.body):
                related.append(entry)
        return sorted(related, key=lambda e: e.name)

    # Pattern 2: Topic sidebars introducing a family of entries (e.g. "The Knights Templar")
    title_tokens = significant_tokens(sb.title)
    next_idx = sb.after_entry_index + 1
    shared_next_tokens: set[str] = set()
    if 0 <= next_idx < len(section_entries):
        shared_next_tokens = title_tokens & significant_tokens(section_entries[next_idx].name)

    if shared_next_tokens:
        for entry in all_entries:
            if shared_next_tokens <= significant_tokens(entry.name):
                related.append(entry)
    else:
        clean_title = re.sub(r"^the\s+", "", sb.title.strip(), flags=re.IGNORECASE)
        for entry in all_entries:
            if contains_phrase(entry.name, clean_title) or contains_phrase(
                entry.body, clean_title
            ):
                related.append(entry)

    return sorted(related, key=lambda e: e.name)


def _resolve_section_sidebars(
    section_entries: list[VirtueFlawEntry],
    raw_sidebars: list[RawSidebar],
    all_entries: list[VirtueFlawEntry],
    used_filenames: set[str],
    source_stem: str | None = None,
) -> list[SidebarEntry]:
    """Convert all extracted sidebars to standalone SidebarEntry notes and link them."""
    if not raw_sidebars:
        return []

    n = len(section_entries)
    # sidebar_index -> (owner_entry_index, optional_disambiguation_label)
    assigned: dict[int, tuple[int, str | None]] = {}

    def _nearby_indices(center: int) -> list[int]:
        lo = max(0, center - _SIDEBAR_WINDOW)
        hi = min(n - 1, center + _SIDEBAR_WINDOW)
        return list(range(lo, hi + 1))

    # Pass 1: Explicit entry-name match in sidebar headings within local window
    for sb_idx, sb in enumerate(raw_sidebars):
        if sb.title.lower() in GENERIC_SIDEBAR_TITLES:
            continue
        candidates: list[tuple[int, int, int]] = []  # (specificity_neg, distance, entry_idx)
        for entry_idx in _nearby_indices(sb.after_entry_index):
            entry_name = section_entries[entry_idx].name
            if any(heading_matches_entry(h, entry_name) for h in sb.headings):
                distance = abs(entry_idx - sb.after_entry_index)
                candidates.append((-len(entry_name), distance, entry_idx))
        if candidates:
            candidates.sort()
            assigned[sb_idx] = (candidates[0][2], None)

    # Collect distinctive sidebar subheading aliases for Pass 1 owners (e.g. "Sorcerous Music")
    owner_aliases: dict[int, list[str]] = {}
    for sb_idx, (owner_idx, _) in assigned.items():
        for heading in raw_sidebars[sb_idx].headings:
            clean_alias = re.sub(r"\s*\([^)]*\)\s*", " ", heading).strip()
            if (
                clean_alias
                and len(clean_alias) >= 4
                and clean_alias.lower() not in GENERIC_SIDEBAR_TITLES
            ):
                owner_aliases.setdefault(owner_idx, []).append(clean_alias)

    # Pass 2: Generic-titled sidebars (e.g. "Example") matched by entry name or owned subheading
    for sb_idx, sb in enumerate(raw_sidebars):
        if sb_idx in assigned or sb.title.lower() not in GENERIC_SIDEBAR_TITLES:
            continue
        plain_sb = _normalize_prose(sb.raw_text)
        # (priority, -len, distance, entry_idx, matched_label)
        generic_candidates: list[tuple[int, int, int, int, str]] = []
        for entry_idx in _nearby_indices(sb.after_entry_index):
            entry_name = section_entries[entry_idx].name
            distance = abs(entry_idx - sb.after_entry_index)
            if contains_phrase(plain_sb, entry_name):
                generic_candidates.append((0, -len(entry_name), distance, entry_idx, entry_name))
                continue
            for alias in owner_aliases.get(entry_idx, []):
                if contains_phrase(plain_sb, alias):
                    generic_candidates.append((1, -len(alias), distance, entry_idx, alias))
                    break
        if generic_candidates:
            generic_candidates.sort()
            _, _, _, owner_idx, matched_label = generic_candidates[0]
            assigned[sb_idx] = (owner_idx, matched_label)
        elif not sb.preceded_by_page_break and 0 <= sb.after_entry_index < n:
            owner_idx = sb.after_entry_index
            assigned[sb_idx] = (owner_idx, section_entries[owner_idx].name)

    # Pass 3: Topical overlap with the immediately preceding entry
    for sb_idx, sb in enumerate(raw_sidebars):
        if sb_idx in assigned:
            continue
        prev_idx = sb.after_entry_index
        if not (0 <= prev_idx < n):
            continue
        title_tokens = significant_tokens(sb.title)
        if not title_tokens:
            continue
        prev_entry = section_entries[prev_idx]
        prev_tokens = significant_tokens(f"{prev_entry.name} {prev_entry.body}")
        next_idx = prev_idx + 1
        next_name_tokens = (
            significant_tokens(section_entries[next_idx].name) if next_idx < n else set()
        )
        if (title_tokens & prev_tokens) and not (title_tokens & next_name_tokens):
            assigned[sb_idx] = (prev_idx, None)

    # Build standalone SidebarEntry notes for every sidebar (single-entry & multi-entry)
    standalone_sidebars: list[SidebarEntry] = []
    # Track per-owner sidebars so links on entries follow a clean reading order
    owner_sidebar_order: dict[int, list[tuple[tuple[int, int, int], str]]] = {}

    for sb_idx, sb in enumerate(raw_sidebars):
        unwrapped = unwrap_sidebar_markdown(sb.raw_text, sb.title)
        rewritten_body = rewrite_local_links(unwrapped, source_stem=source_stem)

        if sb_idx in assigned:
            owner_idx, matched_label = assigned[sb_idx]
            owner = section_entries[owner_idx]
            if sb.title.lower() in GENERIC_SIDEBAR_TITLES:
                qualifier = matched_label or owner.name
                base_name = f"{qualifier} {sb.title}"
            else:
                base_name = sb.title
            sidebar_name = make_unique_sidebar_name(base_name, used_filenames)
            folder = "virtues" if owner.category == "Virtue" else "flaws"
            related_refs = [(owner.name, folder)]

            sort_key = (
                0 if sb.after_entry_index == owner_idx else 1,
                0 if sb.title.lower() not in GENERIC_SIDEBAR_TITLES else 1,
                sb.source_line,
            )
            owner_sidebar_order.setdefault(owner_idx, []).append((sort_key, sidebar_name))
        else:
            sidebar_name = make_unique_sidebar_name(sb.title, used_filenames)
            related_entries = _find_related_entries_for_sidebar(sb, section_entries, all_entries)
            related_refs = []
            for rel in related_entries:
                folder = "virtues" if rel.category == "Virtue" else "flaws"
                related_refs.append((rel.name, folder))
                if sidebar_name not in rel.related_sidebars:
                    rel.related_sidebars.append(sidebar_name)

        standalone_sidebars.append(
            SidebarEntry(
                name=sidebar_name,
                category="Sidebar",
                body=rewritten_body,
                source_line=sb.source_line,
                related_entries=related_refs,
            )
        )

    # Attach single-entry sidebar links to owners in natural reading order
    for owner_idx, items in owner_sidebar_order.items():
        items.sort(key=lambda pair: pair[0])
        owner = section_entries[owner_idx]
        for _, sidebar_name in items:
            if sidebar_name not in owner.related_sidebars:
                owner.related_sidebars.append(sidebar_name)

    return standalone_sidebars


def _parse_section_entries(
    lines: list[str],
    start_line_idx: int,
    end_line_idx: int,
    category: str,
    source_stem: str | None = None,
) -> tuple[list[VirtueFlawEntry], list[RawSidebar]]:
    """Parse Level 4 entries and titled blockquote sidebars within a given line range."""
    entries: list[VirtueFlawEntry] = []
    raw_sidebars: list[RawSidebar] = []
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

            # Find end of body (next #### heading, ## section heading, or section-end marker)
            next_entry = k
            while next_entry < end_line_idx:
                next_line = lines[next_entry]
                if next_line.startswith(("#### ", "## ")):
                    break
                if is_section_end_marker(lines, next_entry, end_line_idx):
                    # Section end marker (--- before chapter epigraph)
                    break
                next_entry += 1

            body_lines = lines[k:next_entry]
            entry_index = len(entries)
            prose_raw, entry_sidebars = split_entry_and_sidebars(
                body_lines,
                body_start_line_no=k + 1,
                section_category=category,
                entry_index=entry_index,
            )
            raw_sidebars.extend(entry_sidebars)

            body_text = rewrite_local_links(
                prose_raw,
                source_stem=source_stem,
            )

            entry = VirtueFlawEntry(
                name=entry_name,
                category=category,
                cost=parsed["cost"],
                types=parsed["types"],
                properties=parsed["properties"],
                raw_qualifiers=parsed["raw"],
                body=body_text,
                source_line=source_line,
            )
            entries.append(entry)
            i = next_entry
        else:
            i += 1

    return entries, raw_sidebars


def parse_virtues_flaws_and_sidebars(
    text: str,
    source_label: str = "source",
    source_stem: str | None = None,
) -> tuple[list[VirtueFlawEntry], list[VirtueFlawEntry], list[SidebarEntry]]:
    """Extract all Virtues, Flaws, and standalone Sidebars from rules markdown text.

    Returns:
        tuple (virtues, flaws, sidebars)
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

    virtues, virtue_sidebars = _parse_section_entries(
        lines, virtues_start, list_of_flaws_idx, "Virtue", source_stem=source_stem
    )
    flaws, flaw_sidebars = _parse_section_entries(
        lines, flaws_start, chapter_5_idx, "Flaw", source_stem=source_stem
    )

    all_entries = virtues + flaws

    # Convert all extracted sidebars to standalone notes and link from relevant entries
    used_filenames: set[str] = set()
    sidebars: list[SidebarEntry] = []
    sidebars.extend(
        _resolve_section_sidebars(
            virtues, virtue_sidebars, all_entries, used_filenames, source_stem=source_stem
        )
    )
    sidebars.extend(
        _resolve_section_sidebars(
            flaws, flaw_sidebars, all_entries, used_filenames, source_stem=source_stem
        )
    )

    # Extract per-entry selection & ability-unlock metadata on final entry bodies
    for entry in all_entries:
        selection, selection_note = parse_selection_rules(entry.body)
        (
            unlocks_ability_types,
            unlocks_abilities,
            unlocks_ability_types_note,
        ) = parse_ability_type_unlocks(entry.body, entry_types=entry.types)
        entry.selection = selection
        entry.selection_note = selection_note
        entry.unlocks_ability_types = unlocks_ability_types
        entry.unlocks_abilities = unlocks_abilities
        entry.unlocks_ability_types_note = unlocks_ability_types_note

    _resolve_selection_delegations(all_entries)
    _resolve_ability_type_delegations(all_entries)
    _resolve_exclusivities(all_entries)

    return virtues, flaws, sidebars


def parse_virtues_and_flaws(
    text: str,
    source_label: str = "source",
    source_stem: str | None = None,
) -> tuple[list[VirtueFlawEntry], list[VirtueFlawEntry]]:
    """Extract all Virtues and Flaws from rules markdown text.

    Returns:
        tuple (virtues, flaws)
    """
    virtues, flaws, _ = parse_virtues_flaws_and_sidebars(
        text, source_label=source_label, source_stem=source_stem
    )
    return virtues, flaws


def extract_virtues_flaws_and_sidebars(
    file_path: Path | str,
) -> tuple[list[VirtueFlawEntry], list[VirtueFlawEntry], list[SidebarEntry]]:
    """Extract all Virtues, Flaws, and standalone Sidebars from the core rules markdown file."""
    path = Path(file_path)
    content = path.read_text(encoding="utf-8")
    return parse_virtues_flaws_and_sidebars(
        content, source_label=str(file_path), source_stem=path.stem
    )


def extract_virtues_and_flaws(
    file_path: Path | str,
) -> tuple[list[VirtueFlawEntry], list[VirtueFlawEntry]]:
    """Extract all Virtues and Flaws from the core rules markdown file."""
    virtues, flaws, _ = extract_virtues_flaws_and_sidebars(file_path)
    return virtues, flaws


def export_virtues_and_flaws(
    source_path: Path | str,
    output_dir: Path | str,
) -> dict[str, int]:
    """Parse core rules and export individual Virtue, Flaw, and standalone Sidebar notes."""
    source = Path(source_path)
    target_root = Path(output_dir)

    virtues_dir = target_root / "virtues"
    flaws_dir = target_root / "flaws"

    virtues_dir.mkdir(parents=True, exist_ok=True)
    flaws_dir.mkdir(parents=True, exist_ok=True)

    virtues, flaws, sidebars = extract_virtues_flaws_and_sidebars(source)

    for v in virtues:
        file_path = virtues_dir / v.filename
        content = format_entry_markdown(v)
        file_path.write_text(content, encoding="utf-8")

    for f in flaws:
        file_path = flaws_dir / f.filename
        content = format_entry_markdown(f)
        file_path.write_text(content, encoding="utf-8")

    if sidebars:
        sidebars_dir = target_root / "sidebars"
        sidebars_dir.mkdir(parents=True, exist_ok=True)
        for s in sidebars:
            file_path = sidebars_dir / s.filename
            content = format_sidebar_markdown(s)
            file_path.write_text(content, encoding="utf-8")

    # Generate standalone virtues.base and flaws.base database files
    virtues_base_path = target_root / "virtues.base"
    virtues_base_path.write_text(generate_virtues_base(), encoding="utf-8")

    flaws_base_path = target_root / "flaws.base"
    flaws_base_path.write_text(generate_flaws_base(), encoding="utf-8")

    return {
        "virtues": len(virtues),
        "flaws": len(flaws),
        "sidebars": len(sidebars),
    }


__all__ = [
    "IMPLICIT_EXCLUSIVITY_GROUPS",
    "KNOWN_ABILITY_TYPES",
    "KNOWN_COSTS",
    "KNOWN_TYPES",
    "export_virtues_and_flaws",
    "extract_virtues_and_flaws",
    "extract_virtues_flaws_and_sidebars",
    "format_entry_markdown",
    "format_frontmatter",
    "format_sidebar_frontmatter",
    "format_sidebar_markdown",
    "parse_ability_type_unlocks",
    "parse_qualifiers",
    "parse_selection_rules",
    "parse_virtues_and_flaws",
    "parse_virtues_flaws_and_sidebars",
    "yaml_quote",
]

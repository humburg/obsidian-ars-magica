# SPDX-License-Identifier: MIT
"""Data models representing Ars Magica content items."""

import re
from dataclasses import dataclass, field

from obsidian_ars_magica.formatters import sanitize_filename

TECH_ABBREV: dict[str, str] = {
    "Creo": "Cr",
    "Intellego": "In",
    "Muto": "Mu",
    "Perdo": "Pe",
    "Rego": "Re",
}

FORM_ABBREV: dict[str, str] = {
    "Animal": "An",
    "Aquam": "Aq",
    "Auram": "Au",
    "Corpus": "Co",
    "Herbam": "He",
    "Ignem": "Ig",
    "Imaginem": "Im",
    "Mentem": "Me",
    "Terram": "Te",
    "Vim": "Vi",
}

TECHNIQUES: list[str] = list(TECH_ABBREV.keys())
FORMS: list[str] = list(FORM_ABBREV.keys())


def _format_note_link(name: str, folder: str | None = None) -> str:
    """Format an Obsidian wikilink pointing to a canonical note by name."""
    if not name:
        return ""
    stem = sanitize_filename(name).removesuffix(".md")
    if folder:
        target = f"{folder.strip('/')}/{stem}"
        return f"[[{target}|{name}]]"
    if stem == name:
        return f"[[{stem}]]"
    return f"[[{stem}|{name}]]"


@dataclass
class BaseNoteEntry:
    """Base dataclass representing an atomic Obsidian note."""

    name: str
    category: str
    body: str = ""
    source_line: int = 0

    @property
    def filename(self) -> str:
        """Sanitized file name with spaces and problematic characters replaced by hyphens."""
        return sanitize_filename(self.name)

    @property
    def aliases(self) -> list[str]:
        """List of aliases for Obsidian wikilink and AI resolution."""
        return [self.name]

    @property
    def tags(self) -> list[str]:
        """Generate normalized tags for Obsidian tag filtering and AI queries."""
        return [self.category.lower()]


@dataclass
class VirtueFlawEntry(BaseNoteEntry):
    """Represents a single parsed Virtue or Flaw."""

    cost: str = ""  # e.g., "Major", "Minor", "Free", "Minor or Major"
    types: list[str] = field(default_factory=list)  # e.g., ["Hermetic"]
    properties: list[str] = field(default_factory=list)  # e.g., ["Tainted"]
    raw_qualifiers: str = ""
    selection: str = "Once"  # "Once", "Twice", or "Multiple"
    selection_note: str | None = None
    exclusivity_group: str | None = None
    incompatible_with: list[str] = field(default_factory=list)
    incompatibility_note: str | None = None
    unlocks_ability_types: list[str] = field(default_factory=list)
    unlocks_abilities: list[str] = field(default_factory=list)
    unlocks_ability_types_note: str | None = None
    related_sidebars: list[str] = field(default_factory=list)

    @property
    def incompatible_links(self) -> list[str]:
        """Obsidian wikilinks for each mutually exclusive or incompatible entry."""
        return [_format_note_link(name) for name in self.incompatible_with]

    @property
    def unlocked_ability_links(self) -> list[str]:
        """Folder-qualified Obsidian wikilinks for specific unlocked Abilities."""
        return [_format_note_link(name, folder="abilities") for name in self.unlocks_abilities]

    @property
    def sidebar_links(self) -> list[str]:
        """Folder-qualified Obsidian wikilinks for related standalone sidebars."""
        return [_format_note_link(name, folder="sidebars") for name in self.related_sidebars]

    @property
    def tags(self) -> list[str]:
        """Generate normalized tags for Obsidian tag filtering and AI queries."""
        raw_tags: list[str] = [self.category.lower()]

        for t in self.types:
            # Split compound types such as 'General and Hermetic'
            for sub_t in re.split(r"\s+(?:and|or)\s+", t, flags=re.IGNORECASE):
                normalized = re.sub(r"[^\w]+", "-", sub_t.lower(), flags=re.UNICODE).strip("-")
                if normalized:
                    raw_tags.append(normalized)

        if self.cost:
            for sub_c in re.split(r"\s+(?:and|or)\s+", self.cost, flags=re.IGNORECASE):
                normalized = re.sub(r"[^\w]+", "-", sub_c.lower(), flags=re.UNICODE).strip("-")
                if normalized:
                    raw_tags.append(normalized)

        for p in self.properties:
            normalized = re.sub(r"[^\w]+", "-", p.lower(), flags=re.UNICODE).strip("-")
            if normalized:
                raw_tags.append(normalized)

        # De-duplicate while preserving insertion order
        return list(dict.fromkeys(raw_tags))


@dataclass
class SidebarEntry(BaseNoteEntry):
    """Represents a standalone multi-entry sidebar note extracted from rules text."""

    category: str = "Sidebar"
    related_entries: list[tuple[str, str]] = field(default_factory=list)

    @property
    def related_links(self) -> list[str]:
        """Folder-qualified Obsidian wikilinks to related Virtue or Flaw notes."""
        return [
            _format_note_link(name, folder=folder)
            for name, folder in self.related_entries
        ]


@dataclass
class AbilityEntry(BaseNoteEntry):
    """Represents a single parsed Ability."""

    ability_type: str = "General"  # e.g., "General", "Academic", "Arcane", "Martial", "Supernatural"
    specialties: list[str] = field(default_factory=list)
    untrained: bool = True
    related_sidebars: list[str] = field(default_factory=list)
    source: str = "Definitive Edition"
    category: str = "Ability"

    @property
    def sidebar_links(self) -> list[str]:
        """Folder-qualified Obsidian wikilinks for related standalone sidebars."""
        return [_format_note_link(name, folder="sidebars") for name in self.related_sidebars]

    @property
    def aliases(self) -> list[str]:
        """List of aliases for Obsidian wikilink and AI resolution."""
        aliases_list = [self.name]
        if self.name == "Chirurgy":
            aliases_list.append("Chirurgy (kie-RUHR-gee)")
        return aliases_list

    @property
    def tags(self) -> list[str]:
        """Generate normalized tags for Obsidian tag filtering and AI queries."""
        raw_tags = [self.category.lower()]
        norm_type = re.sub(r"[^\w]+", "-", self.ability_type.lower(), flags=re.UNICODE).strip("-")
        if norm_type:
            raw_tags.append(norm_type)
        return list(dict.fromkeys(raw_tags))


@dataclass
class SpellEntry(BaseNoteEntry):
    """Represents a single parsed Ars Magica spell."""

    technique: str = ""
    form: str = ""
    level: int | str = 0  # integer level (e.g. 20, 50) or "General"
    range: str = ""  # e.g. "Touch", "Voice"
    duration: str = ""  # e.g. "Sun", "Momentary"
    target: str = ""  # e.g. "Individual", "Group"
    ritual: bool = False
    technique_requisites: list[str] = field(default_factory=list)
    form_requisites: list[str] = field(default_factory=list)
    base_level: int | str = 0  # integer base or "General" / "Special"
    range_magnitude: int = 0
    duration_magnitude: int = 0
    target_magnitude: int = 0
    additional_magnitudes: int = 0
    additional_modifiers: list[str] = field(default_factory=list)
    raw_rdt: str = ""
    raw_design: str = ""
    category: str = "Spell"

    @property
    def total_magnitudes(self) -> int:
        """Sum of range, duration, target, and additional magnitudes."""
        return (
            self.range_magnitude
            + self.duration_magnitude
            + self.target_magnitude
            + self.additional_magnitudes
        )

    @property
    def primary_arts(self) -> str:
        """Two-letter technique and two-letter form abbreviation (e.g. 'CrAn')."""
        t_ab = TECH_ABBREV.get(self.technique, self.technique[:2].capitalize())
        f_ab = FORM_ABBREV.get(self.form, self.form[:2].capitalize())
        return f"{t_ab}{f_ab}"

    @property
    def arts_shorthand(self) -> str:
        """Full arts abbreviation including requisites (e.g. 'CrAn' or 'CrAn(Re)')."""
        primary = self.primary_arts
        req_parts: list[str] = []
        for t in self.technique_requisites:
            req_parts.append(TECH_ABBREV.get(t, t[:2].capitalize()))
        for f in self.form_requisites:
            req_parts.append(FORM_ABBREV.get(f, f[:2].capitalize()))

        if req_parts:
            return f"{primary}({', '.join(req_parts)})"
        return primary

    @property
    def guideline_link(self) -> str:
        """Wiki-link destination to the associated guideline section and level."""
        if isinstance(self.base_level, int) and self.base_level > 0:
            return f"[[{self.technique}-{self.form}-Guidelines#Level {self.base_level}]]"
        if self.base_level == "General":
            return f"[[{self.technique}-{self.form}-Guidelines#Level General]]"
        return f"[[{self.technique}-{self.form}-Guidelines]]"

    @property
    def guideline_display_link(self) -> str:
        """Wiki-link formatted with readable display text for markdown bodies."""
        if isinstance(self.base_level, int) and self.base_level > 0:
            return (
                f"[[{self.technique}-{self.form}-Guidelines#Level {self.base_level}|"
                f"{self.technique} {self.form} Base {self.base_level}]]"
            )
        if self.base_level == "General":
            return (
                f"[[{self.technique}-{self.form}-Guidelines#Level General|"
                f"{self.technique} {self.form} Base General]]"
            )
        return f"[[{self.technique}-{self.form}-Guidelines|{self.technique} {self.form} Guidelines]]"

    @property
    def aliases(self) -> list[str]:
        """Obsidian aliases for wikilinks and auto-completion."""
        aliases_list = [self.name]
        level_str = "Gen" if self.level == "General" else str(self.level)
        primary_alias = f"{self.primary_arts} {level_str}"
        if primary_alias not in aliases_list:
            aliases_list.append(primary_alias)

        if self.arts_shorthand != self.primary_arts:
            full_alias = f"{self.arts_shorthand} {level_str}"
            if full_alias not in aliases_list:
                aliases_list.append(full_alias)

        return aliases_list

    @property
    def tags(self) -> list[str]:
        """Obsidian tags for filtering."""
        tags_list = [
            self.category.lower(),
            self.technique.lower(),
            self.form.lower(),
            self.primary_arts.lower(),
        ]
        if self.ritual:
            tags_list.append("ritual")
        for t in self.technique_requisites:
            tags_list.append(f"requisite/{t.lower()}")
        for f in self.form_requisites:
            tags_list.append(f"requisite/{f.lower()}")
        return list(dict.fromkeys(tags_list))


@dataclass
class GuidelineLevelEntry:
    """Represents guidelines grouped under a single level."""

    level: int | str  # integer level (e.g. 5, 20) or "General"
    bullets: list[str] = field(default_factory=list)


@dataclass
class GuidelineSection:
    """Represents the complete guidelines for a Technique + Form pair."""

    technique: str
    form: str
    intro_body: str = ""
    guidelines_by_level: list[GuidelineLevelEntry] = field(default_factory=list)
    source_line: int = 0
    category: str = "Spell Guidelines"

    @property
    def name(self) -> str:
        """Canonical note title."""
        return f"{self.technique} {self.form} Guidelines"

    @property
    def primary_arts(self) -> str:
        """Two-letter abbreviation, e.g. 'CrAn'."""
        t_ab = TECH_ABBREV.get(self.technique, self.technique[:2].capitalize())
        f_ab = FORM_ABBREV.get(self.form, self.form[:2].capitalize())
        return f"{t_ab}{f_ab}"

    @property
    def filename(self) -> str:
        """File name for the guideline note."""
        return f"{self.technique}-{self.form}-Guidelines.md"

    @property
    def aliases(self) -> list[str]:
        """Aliases for Obsidian linking."""
        return [
            f"{self.technique} {self.form} Guidelines",
            f"{self.primary_arts} Guidelines",
        ]

    @property
    def tags(self) -> list[str]:
        """Tags for guideline notes."""
        return [
            "spell-guidelines",
            self.technique.lower(),
            self.form.lower(),
            self.primary_arts.lower(),
        ]


def _format_ability_link(ability: str) -> str:
    """Format an Obsidian wikilink pointing to a canonical Ability note.

    Uses a folder-qualified link for Crossbow to prevent ambiguity with
    equipment/missile-weapons/Crossbow.md.
    """
    if ability == "Crossbow":
        return _format_note_link(ability, folder="abilities")
    return _format_note_link(ability)


def _append_unique_alias(aliases_list: list[str], candidate: str) -> None:
    """Append ``candidate`` to ``aliases_list`` unless an equal alias exists case-insensitively."""
    if not candidate:
        return
    if candidate.lower() not in {existing.lower() for existing in aliases_list}:
        aliases_list.append(candidate)


@dataclass
class ArmorEntry(BaseNoteEntry):
    """Represents a single parsed armor or armor-component entry."""

    partial_prot: int | float | None = None
    partial_load: int | float | None = None
    full_prot: int | float | None = None
    full_load: int | float | None = None
    cost: str | None = None
    raw_name: str = ""
    armor_type: str = "Body Armor"  # "Body Armor", "Surcoat/Greaves", "Helmet", "Barding"
    perception_penalty: int | None = None
    animal_only: bool = False
    source: str = "Definitive Edition"
    category: str = "Armor"

    @property
    def aliases(self) -> list[str]:
        """List of aliases including original table name when normalized."""
        aliases_list = [self.name]
        _append_unique_alias(aliases_list, self.raw_name)
        return aliases_list

    @property
    def tags(self) -> list[str]:
        """Obsidian tags for armor filtering."""
        raw_tags = ["equipment", "armor"]
        if self.armor_type and self.armor_type != "Body Armor":
            norm_type = re.sub(
                r"[^\w]+", "-", self.armor_type.lower(), flags=re.UNICODE
            ).strip("-")
            if norm_type:
                raw_tags.append(norm_type)
        if self.animal_only:
            raw_tags.append("animal-only")
        if self.cost:
            norm_cost = re.sub(r"[^\w]+", "-", self.cost.lower(), flags=re.UNICODE).strip("-")
            if norm_cost:
                raw_tags.append(norm_cost)
        return list(dict.fromkeys(raw_tags))


@dataclass
class MeleeWeaponEntry(BaseNoteEntry):
    """Represents a single parsed melee weapon entry."""

    ability: str = ""
    init: int | None = None
    atk: int | None = None
    dfn: int | None = None
    dam: int | None = None
    strength: int | None = None
    load: int | None = None
    cost: str | None = None
    footnote: str = ""
    raw_name: str = ""
    animal_only: bool = False
    source: str = "Definitive Edition"
    availability: str | None = None
    damage_types: list[str] = field(default_factory=list)
    damage_levels: int | None = None
    category: str = "Melee Weapon"

    @property
    def ability_link(self) -> str:
        """Obsidian wikilink to the weapon's Martial or General Ability note."""
        return _format_ability_link(self.ability)

    @property
    def aliases(self) -> list[str]:
        """List of aliases including original table name when normalized."""
        aliases_list = [self.name]
        if self.name == "Buckler Shield":
            _append_unique_alias(aliases_list, "Buckler")
        _append_unique_alias(aliases_list, self.raw_name)
        return aliases_list

    @property
    def tags(self) -> list[str]:
        """Obsidian tags for melee weapon filtering."""
        raw_tags = ["equipment", "melee-weapon"]
        if self.ability:
            norm_ab = re.sub(r"[^\w]+", "-", self.ability.lower(), flags=re.UNICODE).strip("-")
            if norm_ab:
                raw_tags.append(norm_ab)
        if self.animal_only:
            raw_tags.append("animal-only")
        if self.cost:
            norm_cost = re.sub(r"[^\w]+", "-", self.cost.lower(), flags=re.UNICODE).strip("-")
            if norm_cost:
                raw_tags.append(norm_cost)
        return list(dict.fromkeys(raw_tags))


@dataclass
class MissileWeaponEntry(BaseNoteEntry):
    """Represents a single parsed missile weapon or ammunition entry."""

    ability: str = ""
    init: int | None = None
    atk: int | None = None
    dfn: int | None = None
    dam: int | None = None
    range: int | None = None
    strength: int | None = None
    load: int | None = None
    cost: str | None = None
    two_handed: bool = False
    footnote: str = ""
    raw_name: str = ""
    is_ammunition: bool = False
    animal_only: bool = False
    source: str = "Definitive Edition"
    availability: str | None = None
    damage_types: list[str] = field(default_factory=list)
    damage_levels: int | None = None
    category: str = "Missile Weapon"

    @property
    def ability_link(self) -> str:
        """Obsidian wikilink to the weapon's Martial or General Ability note."""
        return _format_ability_link(self.ability)

    @property
    def aliases(self) -> list[str]:
        """List of aliases including original table name when normalized."""
        aliases_list = [self.name]
        _append_unique_alias(aliases_list, self.raw_name)
        return aliases_list

    @property
    def tags(self) -> list[str]:
        """Obsidian tags for missile weapon filtering."""
        raw_tags = ["equipment", "missile-weapon"]
        if self.ability:
            norm_ab = re.sub(r"[^\w]+", "-", self.ability.lower(), flags=re.UNICODE).strip("-")
            if norm_ab:
                raw_tags.append(norm_ab)
        if self.is_ammunition:
            raw_tags.append("ammunition")
        if self.animal_only:
            raw_tags.append("animal-only")
        if self.two_handed:
            raw_tags.append("two-handed")
        if self.cost:
            norm_cost = re.sub(r"[^\w]+", "-", self.cost.lower(), flags=re.UNICODE).strip("-")
            if norm_cost:
                raw_tags.append(norm_cost)
        return list(dict.fromkeys(raw_tags))


@dataclass
class NaturalWeaponEntry(BaseNoteEntry):
    """Represents a single natural weapon entry from the Bestiary or supplements."""

    ability: str = "Brawl"
    init: int | None = None
    atk: int | None = None
    dfn: int | None = None
    dam: int | None = None
    raw_name: str = ""
    extra_aliases: list[str] = field(default_factory=list)
    source: str = "Definitive Edition"
    category: str = "Natural Weapon"

    @property
    def ability_link(self) -> str:
        """Obsidian wikilink to the Brawl Ability note."""
        return _format_ability_link(self.ability)

    @property
    def aliases(self) -> list[str]:
        """List of aliases including raw table name and anatomical synonyms."""
        aliases_list = [self.name]
        _append_unique_alias(aliases_list, self.raw_name)
        for alias in self.extra_aliases:
            _append_unique_alias(aliases_list, alias)
        return aliases_list

    @property
    def tags(self) -> list[str]:
        """Obsidian tags for natural weapon filtering."""
        raw_tags = ["equipment", "natural-weapon"]
        if self.ability:
            norm_ab = re.sub(r"[^\w]+", "-", self.ability.lower(), flags=re.UNICODE).strip("-")
            if norm_ab:
                raw_tags.append(norm_ab)
        return list(dict.fromkeys(raw_tags))


@dataclass
class CreatureEntry(BaseNoteEntry):
    """Represents a single parsed creature from Chapter 13: Bestiary."""

    realm: str = "Mundane"  # Mundane, Magic, Faerie, Infernal, Divine
    might: int | None = None
    might_form: str | None = None
    size: int | str | None = None
    soak: int | str | None = None
    raw_soak: str = ""
    confidence: str | None = None
    creature_group: str | None = None  # e.g., Beast, Daimon, Elemental, Revenant, Corrupt Beast
    latin_name: str | None = None
    equipment: list[str] = field(default_factory=list)
    vis: str | None = None
    raw_name: str = ""
    extra_aliases: list[str] = field(default_factory=list)
    category: str = "Creature"

    @property
    def aliases(self) -> list[str]:
        """List of aliases including original heading, Latin name, and shorthand forms."""
        aliases_list = [self.name]
        if self.raw_name and self.raw_name not in aliases_list:
            aliases_list.append(self.raw_name)
        if self.latin_name and self.latin_name not in aliases_list:
            aliases_list.append(self.latin_name)
        for alias in self.extra_aliases:
            if alias and alias not in aliases_list:
                aliases_list.append(alias)
        return aliases_list

    @property
    def tags(self) -> list[str]:
        """Obsidian tags for creature filtering."""
        raw_tags = ["creature", "bestiary"]
        if self.realm:
            norm_realm = re.sub(r"[^\w]+", "-", self.realm.lower(), flags=re.UNICODE).strip("-")
            if norm_realm:
                raw_tags.append(norm_realm)
        if self.might_form:
            for sub_form in re.split(r"\s+(?:and|or)\s+", self.might_form, flags=re.IGNORECASE):
                norm_form = re.sub(r"[^\w]+", "-", sub_form.lower(), flags=re.UNICODE).strip("-")
                if norm_form:
                    raw_tags.append(norm_form)
        if self.creature_group:
            norm_group = re.sub(
                r"[^\w]+", "-", self.creature_group.lower(), flags=re.UNICODE
            ).strip("-")
            if norm_group:
                raw_tags.append(norm_group)
        return list(dict.fromkeys(raw_tags))


GEAR_ABILITY_CANONICAL_LINKS: dict[str, str] = {
    "animal handling": "Animal Handling",
    "area lore": "(Area) Lore",
    "(area) lore": "(Area) Lore",
    "artes liberales": "Artes Liberales",
    "athletics": "Athletics",
    "charm": "Charm",
    "concentration": "Concentration",
    "folk ken": "Folk Ken",
    "guile": "Guile",
    "hunt": "Hunt",
    "legerdemain": "Legerdemain",
    "medicine": "Medicine",
    "ride": "Ride",
    "second sight": "Second Sight",
    "stealth": "Stealth",
}


def _slug_tag(value: str) -> str:
    """Normalize arbitrary text into a kebab-case Obsidian tag segment."""
    return re.sub(r"[^\w]+", "-", value.lower(), flags=re.UNICODE).strip("-")


@dataclass
class GearEntry(BaseNoteEntry):
    """Represents a non-combat tool, bonus item, or alchemical apparatus."""

    gear_type: str = "Tool"  # "Tool", "Adventuring Gear", "Alchemical Apparatus"
    ability: str | None = None
    specialty: str | None = None
    assistance: str | None = None  # "Major", "Minor", or None
    bonus_note: str | None = None
    source: str = "Social - Grogs"
    raw_name: str = ""
    extra_aliases: list[str] = field(default_factory=list)
    category: str = "Gear"

    @property
    def ability_link(self) -> str:
        """Return a wikilink for DE Chapter 5 Abilities, or plain text otherwise."""
        if not self.ability:
            return ""
        canonical = GEAR_ABILITY_CANONICAL_LINKS.get(self.ability.lower())
        if canonical:
            return _format_note_link(canonical)
        return self.ability

    @property
    def aliases(self) -> list[str]:
        aliases_list = [self.name]
        _append_unique_alias(aliases_list, self.raw_name)
        for alias in self.extra_aliases:
            _append_unique_alias(aliases_list, alias)
        return aliases_list

    @property
    def tags(self) -> list[str]:
        raw_tags = ["equipment", "gear"]
        if self.gear_type:
            t = _slug_tag(self.gear_type)
            if t:
                raw_tags.append(t)
        if self.assistance:
            a = _slug_tag(self.assistance)
            if a:
                raw_tags.append(a)
        return list(dict.fromkeys(raw_tags))


@dataclass
class VehicleEntry(BaseNoteEntry):
    """Represents a ship class or priced land vehicle."""

    vehicle_type: str = "Ship"  # "Ship", "Land Vehicle"
    size: int | None = None
    capacity: str | None = None
    crew: int | None = None
    cost: str | None = None
    damage_modifier: int | None = None
    source: str = "Magic - Hermetic Projects"
    raw_name: str = ""
    extra_aliases: list[str] = field(default_factory=list)
    category: str = "Vehicle"

    @property
    def aliases(self) -> list[str]:
        aliases_list = [self.name]
        _append_unique_alias(aliases_list, self.raw_name)
        for alias in self.extra_aliases:
            _append_unique_alias(aliases_list, alias)
        return aliases_list

    @property
    def tags(self) -> list[str]:
        raw_tags = ["equipment", "vehicle"]
        if self.vehicle_type:
            t = _slug_tag(self.vehicle_type)
            if t:
                raw_tags.append(t)
        return list(dict.fromkeys(raw_tags))


@dataclass
class FormulaItemEntry(BaseNoteEntry):
    """Represents an Alchemical Reagent or Pharmaceutical Theriac."""

    formula_type: str = "Alchemical Reagent"  # or "Pharmaceutical Theriac"
    level: int = 0
    parameter: str = ""  # Alteration (Reagents) or Potency (Theriacs)
    ability: str = "Philosophiae"  # "Philosophiae" or "Medicine"
    vis_cost: str | None = None
    is_poison: bool = False
    source: str = "Art & Academe"
    raw_name: str = ""
    category: str = "Alchemical Reagent"

    @property
    def ability_link(self) -> str:
        """Wikilink to the Ability governing this formula."""
        return _format_note_link(self.ability)

    @property
    def aliases(self) -> list[str]:
        aliases_list = [self.name]
        _append_unique_alias(aliases_list, self.raw_name)
        return aliases_list

    @property
    def tags(self) -> list[str]:
        domain = "alchemy" if "reagent" in self.formula_type.lower() else "medicine"
        raw_tags = ["equipment", domain]
        if self.formula_type:
            ft = _slug_tag(self.formula_type)
            if ft:
                raw_tags.append(ft)
        if self.parameter:
            p = _slug_tag(self.parameter)
            if p:
                raw_tags.append(p)
        if self.is_poison:
            raw_tags.append("poison")
        return list(dict.fromkeys(raw_tags))


@dataclass
class ThingOfVirtueEntry(BaseNoteEntry):
    """Represents an Herb, Object, Formed Stone, or Tree of Virtue."""

    virtue_item_type: str = "Herb of Virtue"
    vis_pawns: int | None = None
    vis_art: str | None = None
    shape_material_bonuses: list[str] = field(default_factory=list)
    source: str = "Realms of Power - Magic"
    raw_name: str = ""
    extra_aliases: list[str] = field(default_factory=list)
    category: str = "Thing of Virtue"

    @property
    def aliases(self) -> list[str]:
        aliases_list = [self.name]
        _append_unique_alias(aliases_list, self.raw_name)
        for alias in self.extra_aliases:
            _append_unique_alias(aliases_list, alias)
        return aliases_list

    @property
    def tags(self) -> list[str]:
        raw_tags = ["equipment", "thing-of-virtue"]
        if self.virtue_item_type:
            vt = _slug_tag(self.virtue_item_type)
            if vt:
                raw_tags.append(vt)
        if self.vis_art:
            for part in self.vis_art.split():
                vp = _slug_tag(part)
                if vp:
                    raw_tags.append(vp)
        return list(dict.fromkeys(raw_tags))


@dataclass
class EquipmentReferenceEntry(BaseNoteEntry):
    """Represents a consolidated reference note (price lists, kits, prose tables)."""

    reference_type: str = "Price List"
    source: str = ""
    category: str = "Equipment Reference"

    @property
    def aliases(self) -> list[str]:
        return [self.name]

    @property
    def tags(self) -> list[str]:
        raw_tags = ["equipment", "reference"]
        if self.reference_type:
            rt = _slug_tag(self.reference_type)
            if rt:
                raw_tags.append(rt)
        return list(dict.fromkeys(raw_tags))

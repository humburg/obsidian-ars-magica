# SPDX-License-Identifier: MIT
"""Obsidian Bases definitions and generators for Ars Magica content."""


def format_guideline_bases_block(technique: str, form: str) -> str:
    """Format an embedded Obsidian Bases code block querying spells for this Technique and Form."""
    return f"""```base
filters:
  and:
    - file.inFolder("spells")
    - 'technique == "{technique}"'
    - 'form == "{form}"'
formulas:
  name: 'file.asLink(note.name)'
properties:
  formula.name:
    displayName: Spell
  level:
    displayName: Level
  range:
    displayName: R
  duration:
    displayName: D
  target:
    displayName: T
  ritual:
    displayName: Ritual
views:
  - type: table
    name: "Known Spells"
    order:
      - formula.name
      - level
      - range
      - duration
      - target
      - ritual
    sort:
      - property: level
        direction: ASC
```"""


def generate_spells_base() -> str:
    """Generate standalone Obsidian Base content for Spells (spells.base)."""
    return """filters:
  and:
    - file.inFolder("spells")
formulas:
  name: 'file.asLink(note.name)'
properties:
  formula.name:
    displayName: Spell
  technique:
    displayName: Technique
  form:
    displayName: Form
  level:
    displayName: Level
  range:
    displayName: R
  duration:
    displayName: D
  target:
    displayName: T
  ritual:
    displayName: Ritual
  base_level:
    displayName: Base
  total_magnitudes:
    displayName: Magnitudes
views:
  - type: table
    name: "All Spells"
    order:
      - formula.name
      - technique
      - form
      - level
      - range
      - duration
      - target
      - ritual
    sort:
      - property: formula.name
        direction: ASC
  - type: table
    name: "By Arts"
    groupBy:
      property: arts
      direction: ASC
    order:
      - formula.name
      - level
      - range
      - duration
      - target
      - ritual
    sort:
      - property: level
        direction: ASC
  - type: table
    name: "Ritual Spells"
    filters:
      and:
        - 'ritual == true'
    order:
      - formula.name
      - technique
      - form
      - level
      - range
      - duration
      - target
    sort:
      - property: formula.name
        direction: ASC
"""


def _generate_entity_base(folder: str, entity_name: str, plural_name: str) -> str:
    """Helper to generate standalone Obsidian Base content for Virtues or Flaws."""
    return f"""filters:
  and:
    - file.inFolder("{folder}")
formulas:
  name: 'file.asLink(note.name)'
properties:
  formula.name:
    displayName: {entity_name}
  cost:
    displayName: Cost
  type:
    displayName: Type
  properties:
    displayName: Properties
  selection:
    displayName: Selection
  selection_note:
    displayName: Selection Note
  exclusivity_group:
    displayName: Exclusivity Group
  incompatible_with:
    displayName: Incompatible With
  incompatibility_note:
    displayName: Incompatibility Note
  unlocks_ability_types:
    displayName: Unlocks Ability Types
  unlocks_abilities:
    displayName: Unlocks Abilities
  unlocks_ability_types_note:
    displayName: Ability Access Note
views:
  - type: table
    name: "{plural_name}"
    order:
      - formula.name
      - cost
      - type
      - selection
      - exclusivity_group
      - incompatible_with
      - unlocks_ability_types
      - properties
    sort:
      - property: formula.name
        direction: ASC
  - type: table
    name: "By Cost"
    groupBy:
      property: cost
      direction: ASC
    order:
      - formula.name
      - type
      - selection
      - exclusivity_group
      - incompatible_with
      - unlocks_ability_types
      - properties
    sort:
      - property: formula.name
        direction: ASC
  - type: table
    name: "Repeatable"
    filters:
      and:
        - 'selection != "Once"'
    order:
      - formula.name
      - cost
      - type
      - selection
      - selection_note
      - properties
    sort:
      - property: formula.name
        direction: ASC
  - type: table
    name: "Ability Access"
    filters:
      and:
        - '!unlocks_ability_types.isEmpty()'
    order:
      - formula.name
      - cost
      - type
      - unlocks_ability_types
      - unlocks_abilities
      - unlocks_ability_types_note
      - properties
    sort:
      - property: formula.name
        direction: ASC
"""


def generate_virtues_base() -> str:
    """Generate standalone Obsidian Base content for Virtues (virtues.base)."""
    return _generate_entity_base("virtues", "Virtue", "All Virtues")


def generate_flaws_base() -> str:
    """Generate standalone Obsidian Base content for Flaws (flaws.base)."""
    return _generate_entity_base("flaws", "Flaw", "All Flaws")


def generate_abilities_base() -> str:
    """Generate standalone Obsidian Base content for Abilities (abilities.base)."""
    return """filters:
  and:
    - file.inFolder("abilities")
formulas:
  name: 'file.asLink(note.name)'
properties:
  formula.name:
    displayName: Ability
  type:
    displayName: Type
  untrained:
    displayName: Untrained
  specialties:
    displayName: Specialties
  source:
    displayName: Source
views:
  - type: table
    name: "All Abilities"
    order:
      - formula.name
      - type
      - untrained
      - specialties
      - source
    sort:
      - property: formula.name
        direction: ASC
  - type: table
    name: "By Type"
    groupBy:
      property: type
      direction: ASC
    order:
      - formula.name
      - untrained
      - specialties
      - source
    sort:
      - property: formula.name
        direction: ASC
  - type: table
    name: "By Source"
    groupBy:
      property: source
      direction: ASC
    order:
      - formula.name
      - type
      - untrained
      - specialties
    sort:
      - property: formula.name
        direction: ASC
"""


def generate_armor_base() -> str:
    """Generate standalone Obsidian Base content for Armor (armor.base)."""
    return """filters:
  and:
    - file.inFolder("equipment/armor")
formulas:
  name: 'file.asLink(note.name)'
properties:
  formula.name:
    displayName: Armor
  armor_type:
    displayName: Type
  partial_prot:
    displayName: Partial Prot
  partial_load:
    displayName: Partial Load
  full_prot:
    displayName: Full Prot
  full_load:
    displayName: Full Load
  perception_penalty:
    displayName: Per Penalty
  cost:
    displayName: Cost
  animal_only:
    displayName: Animal Only
  source:
    displayName: Source
views:
  - type: table
    name: "All Armor"
    order:
      - formula.name
      - armor_type
      - partial_prot
      - partial_load
      - full_prot
      - full_load
      - perception_penalty
      - cost
      - animal_only
      - source
    sort:
      - property: partial_prot
        direction: ASC
  - type: table
    name: "Human Armor"
    filters:
      and:
        - 'animal_only != true'
    order:
      - formula.name
      - armor_type
      - partial_prot
      - partial_load
      - full_prot
      - full_load
      - perception_penalty
      - cost
      - source
    sort:
      - property: partial_prot
        direction: ASC
  - type: table
    name: "Animal Equipment"
    filters:
      and:
        - 'animal_only == true'
    order:
      - formula.name
      - armor_type
      - partial_prot
      - full_prot
      - cost
      - source
    sort:
      - property: formula.name
        direction: ASC
  - type: table
    name: "By Type"
    groupBy:
      property: armor_type
      direction: ASC
    order:
      - formula.name
      - partial_prot
      - partial_load
      - full_prot
      - full_load
      - perception_penalty
      - cost
      - animal_only
      - source
    sort:
      - property: partial_prot
        direction: ASC
  - type: table
    name: "By Cost"
    groupBy:
      property: cost
      direction: ASC
    order:
      - formula.name
      - armor_type
      - partial_prot
      - partial_load
      - full_prot
      - full_load
      - animal_only
      - source
    sort:
      - property: partial_prot
        direction: ASC
  - type: table
    name: "By Source"
    groupBy:
      property: source
      direction: ASC
    order:
      - formula.name
      - armor_type
      - partial_prot
      - full_prot
      - cost
      - animal_only
    sort:
      - property: formula.name
        direction: ASC
"""


def generate_melee_weapons_base() -> str:
    """Generate standalone Obsidian Base content for Melee Weapons (melee-weapons.base)."""
    return """filters:
  and:
    - file.inFolder("equipment/melee-weapons")
formulas:
  name: 'file.asLink(note.name)'
properties:
  formula.name:
    displayName: Weapon
  ability:
    displayName: Ability
  init:
    displayName: Init
  atk:
    displayName: Atk
  dfn:
    displayName: Dfn
  dam:
    displayName: Dam
  strength:
    displayName: Str
  load:
    displayName: Load
  cost:
    displayName: Cost
  animal_only:
    displayName: Animal Only
  source:
    displayName: Source
views:
  - type: table
    name: "All Melee Weapons"
    order:
      - formula.name
      - ability
      - init
      - atk
      - dfn
      - dam
      - strength
      - load
      - cost
      - source
    sort:
      - property: formula.name
        direction: ASC
  - type: table
    name: "By Ability"
    groupBy:
      property: ability
      direction: ASC
    order:
      - formula.name
      - init
      - atk
      - dfn
      - dam
      - strength
      - load
      - cost
      - source
    sort:
      - property: formula.name
        direction: ASC
  - type: table
    name: "By Cost"
    groupBy:
      property: cost
      direction: ASC
    order:
      - formula.name
      - ability
      - init
      - atk
      - dfn
      - dam
      - strength
      - load
      - source
    sort:
      - property: formula.name
        direction: ASC
  - type: table
    name: "By Source"
    groupBy:
      property: source
      direction: ASC
    order:
      - formula.name
      - ability
      - init
      - atk
      - dfn
      - dam
      - strength
      - load
      - cost
    sort:
      - property: formula.name
        direction: ASC
"""


def generate_missile_weapons_base() -> str:
    """Generate standalone Obsidian Base content for Missile Weapons (missile-weapons.base)."""
    return """filters:
  and:
    - file.inFolder("equipment/missile-weapons")
formulas:
  name: 'file.asLink(note.name)'
properties:
  formula.name:
    displayName: Weapon
  ability:
    displayName: Ability
  init:
    displayName: Init
  atk:
    displayName: Atk
  dfn:
    displayName: Dfn
  dam:
    displayName: Dam
  range:
    displayName: Range
  strength:
    displayName: Str
  load:
    displayName: Load
  cost:
    displayName: Cost
  two_handed:
    displayName: Two-Handed
  is_ammunition:
    displayName: Ammunition
  animal_only:
    displayName: Animal Only
  source:
    displayName: Source
views:
  - type: table
    name: "All Missile Weapons"
    order:
      - formula.name
      - ability
      - init
      - atk
      - dfn
      - dam
      - range
      - strength
      - load
      - cost
      - two_handed
      - is_ammunition
      - source
    sort:
      - property: formula.name
        direction: ASC
  - type: table
    name: "By Ability"
    groupBy:
      property: ability
      direction: ASC
    order:
      - formula.name
      - init
      - atk
      - dfn
      - dam
      - range
      - strength
      - load
      - cost
      - two_handed
      - is_ammunition
      - source
    sort:
      - property: formula.name
        direction: ASC
  - type: table
    name: "Ammunition"
    filters:
      and:
        - 'is_ammunition == true'
    order:
      - formula.name
      - init
      - atk
      - dfn
      - dam
      - range
      - strength
      - cost
      - source
    sort:
      - property: formula.name
        direction: ASC
  - type: table
    name: "By Source"
    groupBy:
      property: source
      direction: ASC
    order:
      - formula.name
      - ability
      - init
      - atk
      - dfn
      - dam
      - range
      - strength
      - load
      - cost
      - two_handed
      - is_ammunition
    sort:
      - property: formula.name
        direction: ASC
"""


def generate_natural_weapons_base() -> str:
    """Generate standalone Obsidian Base content for Natural Weapons (natural-weapons.base)."""
    return """filters:
  and:
    - file.inFolder("equipment/natural-weapons")
formulas:
  name: 'file.asLink(note.name)'
properties:
  formula.name:
    displayName: Weapon
  ability:
    displayName: Ability
  init:
    displayName: Init
  atk:
    displayName: Atk
  dfn:
    displayName: Dfn
  dam:
    displayName: Dam
  source:
    displayName: Source
views:
  - type: table
    name: "All Natural Weapons"
    order:
      - formula.name
      - ability
      - init
      - atk
      - dfn
      - dam
      - source
    sort:
      - property: formula.name
        direction: ASC
  - type: table
    name: "By Source"
    groupBy:
      property: source
      direction: ASC
    order:
      - formula.name
      - ability
      - init
      - atk
      - dfn
      - dam
    sort:
      - property: formula.name
        direction: ASC
"""


def generate_bestiary_base() -> str:
    """Generate standalone Obsidian Base content for Bestiary creatures (bestiary.base)."""
    return """filters:
  and:
    - file.inFolder("bestiary")
formulas:
  name: 'file.asLink(note.name)'
properties:
  formula.name:
    displayName: Creature
  realm:
    displayName: Realm
  might:
    displayName: Might
  might_form:
    displayName: Form
  size:
    displayName: Size
  soak:
    displayName: Soak
  creature_group:
    displayName: Group
  equipment:
    displayName: Equipment
views:
  - type: table
    name: "All Creatures"
    order:
      - formula.name
      - realm
      - might
      - might_form
      - size
      - soak
      - creature_group
      - equipment
    sort:
      - property: formula.name
        direction: ASC
  - type: table
    name: "By Realm"
    groupBy:
      property: realm
      direction: ASC
    order:
      - formula.name
      - might
      - might_form
      - size
      - soak
      - creature_group
      - equipment
    sort:
      - property: formula.name
        direction: ASC
  - type: table
    name: "By Might"
    filters:
      and:
        - 'might != null'
    order:
      - formula.name
      - realm
      - might
      - might_form
      - size
      - soak
      - creature_group
    sort:
      - property: might
        direction: DESC
  - type: table
    name: "By Form"
    groupBy:
      property: might_form
      direction: ASC
    order:
      - formula.name
      - realm
      - might
      - size
      - soak
      - creature_group
    sort:
      - property: might
        direction: DESC
"""


def generate_tools_gear_base() -> str:
    """Generate standalone Obsidian Base content for Tools & Gear (tools-and-gear.base)."""
    return """filters:
  and:
    - file.inFolder("equipment/tools-and-gear")
formulas:
  name: 'file.asLink(note.name)'
properties:
  formula.name:
    displayName: Item
  gear_type:
    displayName: Type
  ability:
    displayName: Ability
  specialty:
    displayName: Specialty
  assistance:
    displayName: Assistance
  bonus_note:
    displayName: Bonus
  source:
    displayName: Source
views:
  - type: table
    name: "All Tools & Gear"
    order:
      - formula.name
      - gear_type
      - ability
      - specialty
      - assistance
      - bonus_note
      - source
    sort:
      - property: formula.name
        direction: ASC
  - type: table
    name: "By Ability Bonus"
    filters:
      and:
        - 'assistance != null'
    groupBy:
      property: ability
      direction: ASC
    order:
      - formula.name
      - specialty
      - assistance
      - bonus_note
      - source
    sort:
      - property: formula.name
        direction: ASC
  - type: table
    name: "By Type"
    groupBy:
      property: gear_type
      direction: ASC
    order:
      - formula.name
      - ability
      - specialty
      - assistance
      - bonus_note
      - source
    sort:
      - property: formula.name
        direction: ASC
  - type: table
    name: "By Source"
    groupBy:
      property: source
      direction: ASC
    order:
      - formula.name
      - gear_type
      - ability
      - assistance
      - bonus_note
    sort:
      - property: formula.name
        direction: ASC
"""


def generate_vehicles_base() -> str:
    """Generate standalone Obsidian Base content for Ships & Vehicles (ships-and-vehicles.base)."""
    return """filters:
  and:
    - file.inFolder("equipment/ships-and-vehicles")
formulas:
  name: 'file.asLink(note.name)'
properties:
  formula.name:
    displayName: Vessel / Vehicle
  vehicle_type:
    displayName: Type
  size:
    displayName: Size
  capacity:
    displayName: Capacity
  crew:
    displayName: Crew
  cost:
    displayName: Cost
  damage_modifier:
    displayName: Dam Mod
  source:
    displayName: Source
views:
  - type: table
    name: "All Ships & Vehicles"
    order:
      - formula.name
      - vehicle_type
      - size
      - capacity
      - crew
      - cost
      - damage_modifier
      - source
    sort:
      - property: formula.name
        direction: ASC
  - type: table
    name: "Ships by Size"
    filters:
      and:
        - 'vehicle_type == "Ship"'
    order:
      - formula.name
      - size
      - capacity
      - crew
      - cost
      - damage_modifier
      - source
    sort:
      - property: size
        direction: ASC
  - type: table
    name: "By Source"
    groupBy:
      property: source
      direction: ASC
    order:
      - formula.name
      - vehicle_type
      - size
      - capacity
      - crew
      - cost
    sort:
      - property: formula.name
        direction: ASC
"""


def generate_alchemy_medicine_base() -> str:
    """Generate standalone Obsidian Base content for Reagents & Theriacs (alchemy-and-medicine.base)."""
    return """filters:
  and:
    - file.inFolder("equipment/alchemy-and-medicine")
formulas:
  name: 'file.asLink(note.name)'
properties:
  formula.name:
    displayName: Formula
  formula_type:
    displayName: Type
  level:
    displayName: Level
  parameter:
    displayName: Parameter
  ability:
    displayName: Ability
  vis_cost:
    displayName: Vis Cost
  is_poison:
    displayName: Poison
  source:
    displayName: Source
views:
  - type: table
    name: "All Formulae"
    order:
      - formula.name
      - formula_type
      - level
      - parameter
      - ability
      - vis_cost
      - is_poison
      - source
    sort:
      - property: level
        direction: ASC
  - type: table
    name: "Alchemical Reagents"
    filters:
      and:
        - 'formula_type == "Alchemical Reagent"'
    order:
      - formula.name
      - level
      - parameter
      - vis_cost
      - source
    sort:
      - property: level
        direction: ASC
  - type: table
    name: "Pharmaceutical Theriacs"
    filters:
      and:
        - 'formula_type == "Pharmaceutical Theriac"'
    order:
      - formula.name
      - level
      - parameter
      - is_poison
      - source
    sort:
      - property: level
        direction: ASC
  - type: table
    name: "Poisons"
    filters:
      and:
        - 'is_poison == true'
    order:
      - formula.name
      - formula_type
      - level
      - parameter
      - source
    sort:
      - property: level
        direction: ASC
  - type: table
    name: "By Level"
    groupBy:
      property: level
      direction: ASC
    order:
      - formula.name
      - formula_type
      - parameter
      - ability
      - source
    sort:
      - property: formula.name
        direction: ASC
"""


def generate_things_of_virtue_base() -> str:
    """Generate standalone Obsidian Base content for Things of Virtue (things-of-virtue.base)."""
    return """filters:
  and:
    - file.inFolder("equipment/things-of-virtue")
formulas:
  name: 'file.asLink(note.name)'
properties:
  formula.name:
    displayName: Thing of Virtue
  virtue_item_type:
    displayName: Type
  vis_pawns:
    displayName: Vis Pawns
  vis_art:
    displayName: Vis Art
  shape_material_bonuses:
    displayName: Shape & Material
  source:
    displayName: Source
views:
  - type: table
    name: "All Things of Virtue"
    order:
      - formula.name
      - virtue_item_type
      - vis_pawns
      - vis_art
      - shape_material_bonuses
      - source
    sort:
      - property: formula.name
        direction: ASC
  - type: table
    name: "By Type"
    groupBy:
      property: virtue_item_type
      direction: ASC
    order:
      - formula.name
      - vis_pawns
      - vis_art
      - shape_material_bonuses
      - source
    sort:
      - property: formula.name
        direction: ASC
  - type: table
    name: "By Vis Art"
    groupBy:
      property: vis_art
      direction: ASC
    order:
      - formula.name
      - virtue_item_type
      - vis_pawns
      - shape_material_bonuses
      - source
    sort:
      - property: formula.name
        direction: ASC
  - type: table
    name: "By Source"
    groupBy:
      property: source
      direction: ASC
    order:
      - formula.name
      - virtue_item_type
      - vis_pawns
      - vis_art
      - shape_material_bonuses
    sort:
      - property: formula.name
        direction: ASC
"""


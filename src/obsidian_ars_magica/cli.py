# SPDX-License-Identifier: MIT
"""Command-line interface for obsidian-ars-magica tooling."""

import argparse
import sys
from pathlib import Path

from obsidian_ars_magica.abilities import export_abilities
from obsidian_ars_magica.bestiary import export_bestiary
from obsidian_ars_magica.bulk import export_all
from obsidian_ars_magica.equipment import export_equipment
from obsidian_ars_magica.guidelines import export_guidelines
from obsidian_ars_magica.non_combat_gear import export_non_combat_gear
from obsidian_ars_magica.spells import export_spells
from obsidian_ars_magica.virtues_flaws import export_virtues_and_flaws

DEFAULT_SOURCE = Path(
    "Ars-Magica-Open-License/reviewed/Ars Magica - Definitive Edition (Core Rules).md"
)
DEFAULT_OUTPUT = Path("output")


def _build_parser() -> argparse.ArgumentParser:
    """Construct command-line argument parser with common options."""
    parser = argparse.ArgumentParser(
        prog="obsidian-ars-magica",
        description="Tools for converting and enhancing Ars Magica Open License markdown for Obsidian.",
    )

    common_parser = argparse.ArgumentParser(add_help=False)
    common_parser.add_argument(
        "--source",
        type=Path,
        default=DEFAULT_SOURCE,
        help=f"Source core rules markdown file (default: {DEFAULT_SOURCE})",
    )
    common_parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Target output directory (default: {DEFAULT_OUTPUT})",
    )

    supplements_parser = argparse.ArgumentParser(add_help=False)
    supplements_parser.add_argument(
        "--supplements-dir",
        type=Path,
        default=None,
        help="Directory containing 5e supplement markdown files (defaults to source file's folder).",
    )
    supplements_parser.add_argument(
        "--no-supplements",
        action="store_true",
        help="Skip extraction of supplement weapons, armor, natural weapons, and weapon abilities.",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser(
        "extract-virtues-flaws",
        parents=[common_parser],
        help="Extract Virtues and Flaws into separate notes and generate virtues.base and flaws.base.",
    )

    subparsers.add_parser(
        "extract-abilities",
        parents=[common_parser, supplements_parser],
        help="Extract Abilities into separate notes and generate abilities.base.",
    )

    subparsers.add_parser(
        "extract-spells",
        parents=[common_parser],
        help="Extract Spells into separate notes and generate spells.base.",
    )

    subparsers.add_parser(
        "extract-guidelines",
        parents=[common_parser],
        help="Extract Spell Guidelines into 50 Technique+Form notes with embedded Bases views.",
    )

    subparsers.add_parser(
        "extract-equipment",
        parents=[common_parser, supplements_parser],
        help=(
            "Extract Armor, Melee Weapons, and Missile Weapons into separate notes "
            "and generate armor.base, melee-weapons.base, and missile-weapons.base."
        ),
    )

    subparsers.add_parser(
        "extract-non-combat-gear",
        parents=[common_parser, supplements_parser],
        help=(
            "Extract non-combat gear, ships/vehicles, alchemy/medicine, Things of Virtue, "
            "and equipment reference notes from 5e supplements."
        ),
    )

    subparsers.add_parser(
        "extract-bestiary",
        parents=[common_parser],
        help=(
            "Extract Bestiary creatures, natural weapons, and bestiary-only equipment "
            "into separate notes and generate bestiary.base and natural-weapons.base."
        ),
    )

    subparsers.add_parser(
        "extract-all",
        aliases=["all"],
        parents=[common_parser, supplements_parser],
        help="Run all extraction tools in one go to generate a complete Obsidian vault.",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    """Main CLI entrypoint."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    source_path: Path = args.source
    output_dir: Path = args.output

    if not source_path.exists():
        print(f"Error: Source file does not exist: {source_path}", file=sys.stderr)
        return 1

    print(f"Reading source: {source_path}")
    print(f"Exporting to:   {output_dir}")

    if args.command == "extract-virtues-flaws":
        counts = export_virtues_and_flaws(source_path, output_dir)
        print(f"Successfully extracted {counts['virtues']} Virtues to {output_dir / 'virtues'}")
        print(f"Successfully extracted {counts['flaws']} Flaws to {output_dir / 'flaws'}")
        if counts.get("sidebars"):
            print(
                f"Successfully extracted {counts['sidebars']} Sidebars to {output_dir / 'sidebars'}"
            )
        print(f"Generated Base databases: {output_dir / 'virtues.base'}, {output_dir / 'flaws.base'}")
        return 0

    supp_kwargs: dict = {}
    if getattr(args, "supplements_dir", None) is not None or getattr(args, "no_supplements", False):
        supp_kwargs = {
            "supplements_dir": args.supplements_dir,
            "include_supplements": not args.no_supplements,
        }

    if args.command == "extract-abilities":
        counts = export_abilities(source_path, output_dir, **supp_kwargs)
        print(f"Successfully extracted {counts['abilities']} Abilities to {output_dir / 'abilities'}")
        if counts.get("sidebars"):
            print(
                f"Successfully extracted {counts['sidebars']} Sidebars to {output_dir / 'sidebars'}"
            )
        print(f"Generated Base database:  {output_dir / 'abilities.base'}")
        return 0

    if args.command == "extract-spells":
        counts = export_spells(source_path, output_dir)
        print(f"Successfully extracted {counts['spells']} Spells to {output_dir / 'spells'}")
        print(f"Generated Base database:  {output_dir / 'spells.base'}")
        return 0

    if args.command == "extract-guidelines":
        counts = export_guidelines(source_path, output_dir)
        print(f"Successfully extracted {counts['guidelines']} Guideline sections to {output_dir / 'guidelines'}")
        return 0

    if args.command == "extract-equipment":
        counts = export_equipment(source_path, output_dir, **supp_kwargs)
        print(f"Successfully extracted {counts['armor']} Armor entries to {output_dir / 'equipment' / 'armor'}")
        print(
            f"Successfully extracted {counts['melee_weapons']} Melee Weapons "
            f"to {output_dir / 'equipment' / 'melee-weapons'}"
        )
        print(
            f"Successfully extracted {counts['missile_weapons']} Missile Weapons "
            f"to {output_dir / 'equipment' / 'missile-weapons'}"
        )
        if counts.get("natural_weapons"):
            print(
                f"Successfully extracted {counts['natural_weapons']} Supplement Natural Weapons "
                f"to {output_dir / 'equipment' / 'natural-weapons'}"
            )
        print(
            f"Generated Base databases: {output_dir / 'armor.base'}, "
            f"{output_dir / 'melee-weapons.base'}, {output_dir / 'missile-weapons.base'}"
        )
        return 0

    if args.command == "extract-non-combat-gear":
        supp_dir = args.supplements_dir if args.supplements_dir is not None else source_path.parent
        counts = export_non_combat_gear(supp_dir, output_dir)
        print(
            f"Successfully extracted {counts['tools_and_gear']} Tools & Gear "
            f"to {output_dir / 'equipment' / 'tools-and-gear'}"
        )
        print(
            f"Successfully extracted {counts['ships_and_vehicles']} Ships & Vehicles "
            f"to {output_dir / 'equipment' / 'ships-and-vehicles'}"
        )
        print(
            f"Successfully extracted {counts['alchemy_and_medicine']} Alchemy & Medicine items "
            f"to {output_dir / 'equipment' / 'alchemy-and-medicine'}"
        )
        print(
            f"Successfully extracted {counts['things_of_virtue']} Things of Virtue "
            f"to {output_dir / 'equipment' / 'things-of-virtue'}"
        )
        print(
            f"Successfully extracted {counts['references']} Equipment References "
            f"to {output_dir / 'equipment' / 'references'}"
        )
        print(
            f"Generated Base databases: {output_dir / 'tools-and-gear.base'}, "
            f"{output_dir / 'ships-and-vehicles.base'}, "
            f"{output_dir / 'alchemy-and-medicine.base'}, "
            f"{output_dir / 'things-of-virtue.base'}"
        )
        return 0

    if args.command == "extract-bestiary":
        counts = export_bestiary(source_path, output_dir)
        print(f"Successfully extracted {counts['creatures']} Creatures to {output_dir / 'bestiary'}")
        print(
            f"Successfully extracted {counts['natural_weapons']} Natural Weapons "
            f"to {output_dir / 'equipment' / 'natural-weapons'}"
        )
        if counts["extra_armor"]:
            print(
                f"Successfully added {counts['extra_armor']} Bestiary Armor entries "
                f"to {output_dir / 'equipment' / 'armor'}"
            )
        if counts["extra_melee_weapons"]:
            print(
                f"Successfully added {counts['extra_melee_weapons']} Bestiary Melee Weapons "
                f"to {output_dir / 'equipment' / 'melee-weapons'}"
            )
        print(
            f"Generated Base databases: {output_dir / 'bestiary.base'}, "
            f"{output_dir / 'natural-weapons.base'}"
        )
        return 0

    if args.command in ("extract-all", "all"):
        def progress(stage: str, counts: dict[str, int]) -> None:
            if stage == "virtues_flaws":
                print(f"Successfully extracted {counts['virtues']} Virtues to {output_dir / 'virtues'}")
                print(f"Successfully extracted {counts['flaws']} Flaws to {output_dir / 'flaws'}")
                if counts.get("sidebars"):
                    print(
                        f"Successfully extracted {counts['sidebars']} Sidebars "
                        f"to {output_dir / 'sidebars'}"
                    )
                print(f"Generated Base databases: {output_dir / 'virtues.base'}, {output_dir / 'flaws.base'}")
            elif stage == "abilities":
                print(f"Successfully extracted {counts['abilities']} Abilities to {output_dir / 'abilities'}")
                if counts.get("sidebars"):
                    print(
                        f"Successfully extracted {counts['sidebars']} Sidebars "
                        f"to {output_dir / 'sidebars'}"
                    )
                print(f"Generated Base database:  {output_dir / 'abilities.base'}")
            elif stage == "spells":
                print(f"Successfully extracted {counts['spells']} Spells to {output_dir / 'spells'}")
                print(f"Generated Base database:  {output_dir / 'spells.base'}")
            elif stage == "guidelines":
                print(f"Successfully extracted {counts['guidelines']} Guideline sections to {output_dir / 'guidelines'}")
            elif stage == "equipment":
                print(f"Successfully extracted {counts['armor']} Armor entries to {output_dir / 'equipment' / 'armor'}")
                print(
                    f"Successfully extracted {counts['melee_weapons']} Melee Weapons "
                    f"to {output_dir / 'equipment' / 'melee-weapons'}"
                )
                print(
                    f"Successfully extracted {counts['missile_weapons']} Missile Weapons "
                    f"to {output_dir / 'equipment' / 'missile-weapons'}"
                )
                if counts.get("natural_weapons"):
                    print(
                        f"Successfully extracted {counts['natural_weapons']} Supplement Natural Weapons "
                        f"to {output_dir / 'equipment' / 'natural-weapons'}"
                    )
                print(
                    f"Generated Base databases: {output_dir / 'armor.base'}, "
                    f"{output_dir / 'melee-weapons.base'}, {output_dir / 'missile-weapons.base'}"
                )
            elif stage == "bestiary":
                print(
                    f"Successfully extracted {counts['creatures']} Creatures "
                    f"to {output_dir / 'bestiary'}"
                )
                print(
                    f"Successfully extracted {counts['natural_weapons']} Natural Weapons "
                    f"to {output_dir / 'equipment' / 'natural-weapons'}"
                )
                if counts["extra_armor"]:
                    print(
                        f"Successfully added {counts['extra_armor']} Bestiary Armor entries "
                        f"to {output_dir / 'equipment' / 'armor'}"
                    )
                if counts["extra_melee_weapons"]:
                    print(
                        f"Successfully added {counts['extra_melee_weapons']} Bestiary Melee Weapons "
                        f"to {output_dir / 'equipment' / 'melee-weapons'}"
                    )
                print(
                    f"Generated Base databases: {output_dir / 'bestiary.base'}, "
                    f"{output_dir / 'natural-weapons.base'}"
                )
            elif stage == "non_combat_gear":
                print(
                    f"Successfully extracted {counts['tools_and_gear']} Tools & Gear "
                    f"to {output_dir / 'equipment' / 'tools-and-gear'}"
                )
                print(
                    f"Successfully extracted {counts['ships_and_vehicles']} Ships & Vehicles "
                    f"to {output_dir / 'equipment' / 'ships-and-vehicles'}"
                )
                print(
                    f"Successfully extracted {counts['alchemy_and_medicine']} Alchemy & Medicine items "
                    f"to {output_dir / 'equipment' / 'alchemy-and-medicine'}"
                )
                print(
                    f"Successfully extracted {counts['things_of_virtue']} Things of Virtue "
                    f"to {output_dir / 'equipment' / 'things-of-virtue'}"
                )
                print(
                    f"Successfully extracted {counts['references']} Equipment References "
                    f"to {output_dir / 'equipment' / 'references'}"
                )
                print(
                    f"Generated Base databases: {output_dir / 'tools-and-gear.base'}, "
                    f"{output_dir / 'ships-and-vehicles.base'}, "
                    f"{output_dir / 'alchemy-and-medicine.base'}, "
                    f"{output_dir / 'things-of-virtue.base'}"
                )

        counts = export_all(source_path, output_dir, progress_callback=progress, **supp_kwargs)
        print(f"Bulk extraction complete: {counts['total']} total notes generated.")
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())

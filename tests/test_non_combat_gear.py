# SPDX-License-Identifier: MIT
"""Unit and integration tests for non-combat gear, Things of Virtue, and references."""

import re
from pathlib import Path

from obsidian_ars_magica.bulk import export_all
from obsidian_ars_magica.non_combat_gear import (
    ART_ACADEME_FILE,
    CHURCH_FILE,
    CITY_GUILD_FILE,
    COVENANTS_FILE,
    GROGS_FILE,
    HEDGE_MAGIC_FILE,
    HERMETIC_PROJECTS_FILE,
    MYSTERIES_FILE,
    ROP_MAGIC_FILE,
    export_non_combat_gear,
    extract_non_combat_gear,
    format_formula_item_markdown,
    format_gear_markdown,
    format_thing_of_virtue_markdown,
    format_vehicle_markdown,
)

REVIEWED_DIR = Path("Ars-Magica-Open-License/reviewed")
CORE_RULES_PATH = REVIEWED_DIR / "Ars Magica - Definitive Edition (Core Rules).md"


def test_non_combat_gear_synthetic(tmp_path: Path):
    """Test synthetic parsing of Tools, Apparatus, Ships, Formulae, Things of Virtue, and Refs."""
    (tmp_path / GROGS_FILE).write_text(
        """### Encumbrance and Load

Using a pulley to assist in lifting a load adds 3 to the character's effective Strength.

> ### The Grog Pack
> - Five paces of hawser

> ### Equipment Bonuses
>
> | Equipment | Ability (Specialty) | Assistance |
> | --- | --- | --- |
> | Rope | Athletics (climbing) | Major |
> | Guild badge | Guild Lore (gaining favors) | Minor |
""",
        encoding="utf-8",
    )
    (tmp_path / MYSTERIES_FILE).write_text(
        """> ### Alchemical Equipment
>
> **Alembic:** A distilling device.
""",
        encoding="utf-8",
    )
    (tmp_path / HERMETIC_PROJECTS_FILE).write_text(
        """> ### Ship Sizes and Capacity
>
> | Size | Capacity | Crew | Cost | Dam | Example |
> | --- | --- | --- | --- | --- | --- |
> | +5 | 20 tons | 8 | 8 pounds | 2 | Coastal buss, knarr, small cog |

The knarr is an open Scandinavian vessel.
""",
        encoding="utf-8",
    )
    (tmp_path / CITY_GUILD_FILE).write_text(
        """## Price List

| Item | Standard Price |
| --- | --- |
| Cart | 10 pennies |
""",
        encoding="utf-8",
    )
    (tmp_path / ART_ACADEME_FILE).write_text(
        """### Example Reagents

##### Preservative
Reagent Level 10<br>
Alteration: Slight<br>
Proofs wood against rot.

> ### Reagent Guidelines
> Should NOT leak into Preservative.

### Example Theriacs

##### Concoction of Litharge and Henbane
Theriac Level 15<br>
Potency: Strong<br>
This poison inflicts a Heavy Wound.

> ### Theriac Guidelines
> Should NOT leak into Concoction.
""",
        encoding="utf-8",
    )
    (tmp_path / HEDGE_MAGIC_FILE).write_text(
        """> #### Example Reagents
>
> ##### Lapis Maior
> Reagent Level 15<br>
> Alteration: Substantial<br>
> Requires three pawns of Vim or Terram vis per dose.
""",
        encoding="utf-8",
    )
    (tmp_path / ROP_MAGIC_FILE).write_text(
        """### Herbs of Virtue

#### Centaury

Centaury of Virtue contains 2 pawns of Rego vis.

> ### Shape and Material Bonuses for Herbs of Virtue
>
> **Centaury:** +3 Flight
""",
        encoding="utf-8",
    )
    (tmp_path / CHURCH_FILE).write_text(
        """> ### Templar Equipment
> #### Brother-Knights
> Standard issue gear.
""",
        encoding="utf-8",
    )
    (tmp_path / COVENANTS_FILE).write_text(
        """## Price List

#### Travel

| | |
|---|---|
| 12 wagons, or one coach | 1 pound |
""",
        encoding="utf-8",
    )

    gear, vehicles, formulae, tov, refs = extract_non_combat_gear(tmp_path)

    gear_by_name = {g.name: g for g in gear}
    assert {"Rope", "Guild Badge", "Pulley", "Lever", "Alembic"} == set(gear_by_name)
    assert gear_by_name["Rope"].ability_link == "[[Athletics]]"
    assert gear_by_name["Guild Badge"].ability_link == "Guild Lore"  # non-DE plain text

    veh_by_name = {v.name: v for v in vehicles}
    assert {"Coastal Buss", "Cart", "Coach"} == set(veh_by_name)
    assert veh_by_name["Coastal Buss"].size == 5
    assert "Knarr" in veh_by_name["Coastal Buss"].aliases

    f_by_name = {f.name: f for f in formulae}
    assert "Reagent Guidelines" not in f_by_name["Preservative"].body
    assert "Theriac Guidelines" not in f_by_name["Concoction of Litharge and Henbane"].body
    assert f_by_name["Concoction of Litharge and Henbane"].is_poison is True
    assert f_by_name["Lapis Maior"].vis_cost is not None

    assert len(tov) == 1
    assert tov[0].name == "Centaury"
    assert tov[0].vis_pawns == 2
    assert tov[0].vis_art == "Rego"
    assert tov[0].shape_material_bonuses == ["+3 Flight"]

    ref_names = {r.name for r in refs}
    assert {"The Grog Pack", "Templar Equipment", "Covenant Price List"}.issubset(ref_names)


def test_non_combat_gear_formatters(tmp_path: Path):
    """Ensure markdown formatters emit expected metadata callouts and frontmatter."""
    (tmp_path / GROGS_FILE).write_text(
        """> ### Equipment Bonuses
> | Equipment | Ability (Specialty) | Assistance |
> | --- | --- | --- |
> | Rope | Athletics (climbing) | Major |
""",
        encoding="utf-8",
    )
    gear, _, _, _, _ = extract_non_combat_gear(tmp_path)
    md = format_gear_markdown(gear[0])
    assert 'category: "Gear"' in md
    assert "**Ability:** [[Athletics]] (climbing)" in md
    assert "**Bonus:** -3 Ease Factor" in md

    counts = export_non_combat_gear(tmp_path, tmp_path / "out")
    assert counts["tools_and_gear"] == 1
    assert (tmp_path / "out" / "equipment" / "tools-and-gear" / "Rope.md").exists()
    assert (tmp_path / "out" / "tools-and-gear.base").exists()
    assert not (tmp_path / "out" / "ships-and-vehicles.base").exists()


def test_non_combat_gear_real_corpus_completeness_and_links(tmp_path: Path):
    """Full-corpus audit: exact counts, zero HTML artifacts, zero leaks, zero broken links."""
    assert CORE_RULES_PATH.exists()

    gear, vehicles, formulae, tov, refs = extract_non_combat_gear(REVIEWED_DIR)
    assert len(gear) == 28
    assert len(vehicles) == 11
    assert len(formulae) == 24
    assert len(tov) == 31
    assert len(refs) == 10

    all_new = [*gear, *vehicles, *formulae, *tov, *refs]
    assert len(all_new) == 104

    for item in all_new:
        assert item.body.strip(), f"Empty body in {item.name}"
        assert "<!--" not in item.body, f"HTML comment in {item.name}"
        assert "<a id=" not in item.body, f"HTML anchor in {item.name}"
        assert "<br" not in item.body.lower(), f"HTML <br> in {item.name}"
        lower_aliases = [a.lower() for a in item.aliases]
        assert len(lower_aliases) == len(set(lower_aliases)), (
            f"Duplicate aliases in {item.name}: {item.aliases}"
        )

    # Check sidebar/adjacent-text isolation
    f_by_name = {f.name: f for f in formulae}
    assert "Reagent Guidelines" not in f_by_name["Preservative"].body
    assert "500 cubic inches" not in f_by_name["Fire Damp"].body
    assert "Theriac Guidelines" not in f_by_name["Troche of Colocynth"].body
    assert "Institutional Education" not in f_by_name["Lochoch of Fox Lungs"].body
    assert f_by_name["Concoction of Litharge and Henbane"].is_poison is True
    assert "Greek Fire" in f_by_name

    # Verify Shape & Material bonuses and vis metadata on Things of Virtue
    tov_by_name = {t.name: t for t in tov}
    assert tov_by_name["Centaury"].shape_material_bonuses == ["+3 Flight"]
    assert tov_by_name["Bufonites"].shape_material_bonuses == ["+3 detect poison"]
    assert "Wrestling in the Herb Garden" not in tov_by_name["Henbane of Virtue"].body
    assert "Spell-like Creo Herbam Vis" not in tov_by_name["Truffles of Virtue"].body
    assert tov_by_name["Truffles of Virtue"].vis_pawns == 2
    assert tov_by_name["Truffles of Virtue"].vis_art == "Creo Herbam"
    assert tov_by_name["Blackthorn"].vis_pawns == 2
    assert tov_by_name["Rowan"].vis_pawns is None

    # Verify Writing & Lab Equipment excludes Illuminators sidebar
    ref_by_name = {r.name: r for r in refs}
    assert "Illuminators" not in ref_by_name["Writing and Laboratory Equipment"].body

    # 1. No leaked sidebar & single merged Price List table in Personal Price List
    personal_pl_body = ref_by_name["Personal Price List and Craft Benchmarks"].body
    assert "Finished Goods Craft Levels" not in personal_pl_body
    assert personal_pl_body.count("| Item | Standard Price |") == 1
    assert "| Shield, buckler | 3 shillings |\n| Shield, heater | 8 shillings |" in personal_pl_body
    for r in refs:
        for ln in r.body.splitlines():
            assert not ln.startswith("> "), f"Stray blockquote in {r.name}: {ln}"

    # 2. Unbroken Markdown table & complete legend/units prose in Prices of Goods
    pog_body = ref_by_name["Prices of Goods"].body
    assert "Mythic Pounds of silver per tun or ton" in pog_body
    assert "Hashed marks (#)" in pog_body
    assert "## Weights and Measures" in pog_body
    pog_lines = pog_body.splitlines()
    pearls_idx = next(i for i, ln in enumerate(pog_lines) if ln.startswith("| Pearls |"))
    assert pog_lines[pearls_idx + 1].startswith("| Pewterware |")

    # Corpus-wide Markdown table integrity check across all 104 notes
    for item in all_new:
        lines = item.body.splitlines()
        in_table = False
        for i, ln in enumerate(lines):
            s = ln.strip()
            if s.startswith("|"):
                if not in_table:
                    nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
                    assert re.match(r"^\|[\s:\-|]+\|$", nxt), (
                        f"Broken table in {item.name} at line {i + 1}: {s}"
                    )
                    in_table = True
            else:
                in_table = False

    # 3. No duplicate H1/H3 headings & normalized heading hierarchy in all 10 reference notes
    for r in refs:
        headings = [
            (len(m.group(1)), m.group(2).strip())
            for ln in r.body.splitlines()
            if (m := re.match(r"^(#+)\s+(.*)$", ln.strip()))
        ]
        for lvl, title in headings:
            assert title.lower() != r.name.lower(), (
                f"Duplicate heading in {r.name}: {'#' * lvl} {title}"
            )
        if headings:
            assert min(lvl for lvl, _ in headings) == 2, (
                f"Unnormalized heading levels in {r.name}: {headings}"
            )

    # 4. Complete Mythic Herbalism concoction rules in Mythic Herbalism Concoctions
    mh_body = ref_by_name["Mythic Herbalism Concoctions"].body
    for phrase in (
        "one-third the Ease Factor",
        "After one season",
        "contact poison",
        "Sun Duration",
        "## Mythic Herbalism Ease Factor Table",
    ):
        assert phrase in mh_body, f"Missing '{phrase}' in Mythic Herbalism Concoctions"
    assert "Root-Cutter" not in mh_body
    assert "**Specialties**" not in mh_body

    # 5. Complete ship descriptions in equipment/ships-and-vehicles/
    veh_by_name = {v.name: v for v in vehicles}
    assert "River barges are flat-bottomed, low-draft vessels" in veh_by_name["River Barge"].body
    assert "hulk" not in veh_by_name["River Barge"].body.lower()
    assert "Smaller than the cog, the buss is a round-bodied" in veh_by_name["Coastal Buss"].body
    assert "The knarr is an open Scandinavian vessel" in veh_by_name["Coastal Buss"].body
    assert "The cog is a high-sided vessel" in veh_by_name["Medium Cog"].body
    assert "The nef fills the same role as the cog and is commonly used" in veh_by_name["Medium Cog"].body
    assert "The cog is a high-sided vessel" in veh_by_name["Large Merchant Cog"].body
    assert "The nef fills" not in veh_by_name["Large Merchant Cog"].body

    # Verify formatted markdown strings generate cleanly
    assert "Poison" in format_formula_item_markdown(f_by_name["Concoction of Litharge and Henbane"])
    assert "Size:" in format_vehicle_markdown(next(v for v in vehicles if v.name == "Medium Cog"))
    assert "Shape & Material:" in format_thing_of_virtue_markdown(tov_by_name["Centaury"])

    # Full export check + zero broken wikilinks & zero missing source #anchors
    counts = export_all(CORE_RULES_PATH, tmp_path)
    assert counts["tools_and_gear"] == 28
    assert counts["ships_and_vehicles"] == 11
    assert counts["alchemy_and_medicine"] == 24
    assert counts["things_of_virtue"] == 31
    assert counts["equipment_references"] == 10

    for base_name in (
        "tools-and-gear.base",
        "ships-and-vehicles.base",
        "alchemy-and-medicine.base",
        "things-of-virtue.base",
    ):
        assert (tmp_path / base_name).exists()

    exported_stems = {p.stem for p in tmp_path.rglob("*.md")}
    exported_rel_paths = {
        p.relative_to(tmp_path).with_suffix("").as_posix() for p in tmp_path.rglob("*.md")
    }
    reviewed_stems = {p.stem for p in REVIEWED_DIR.glob("*.md")}
    link_re = re.compile(r"\[\[([^\]|#]+)(?:#([^\]|]+))?")

    def slugify(h: str) -> str:
        s = h.lstrip("#").strip().lower()
        s = re.sub(r"[^\w\s-]", "", s)
        return re.sub(r"\s", "-", s)

    book_anchors: dict[str, set[str]] = {}

    def get_anchors(stem: str) -> set[str]:
        if stem not in book_anchors:
            txt = (REVIEWED_DIR / f"{stem}.md").read_text(encoding="utf-8")
            ancs = set(re.findall(r'id="([^"]+)"', txt))
            for ln in txt.splitlines():
                s = re.sub(r"^>\s*", "", ln.strip())
                if s.startswith("#"):
                    ancs.add(slugify(s))
            book_anchors[stem] = {a.lower() for a in ancs}
        return book_anchors[stem]

    unresolved: list[tuple[str, str]] = []
    missing_anchors: list[tuple[str, str, str]] = []
    checked_dirs = [
        tmp_path / "equipment" / "tools-and-gear",
        tmp_path / "equipment" / "ships-and-vehicles",
        tmp_path / "equipment" / "alchemy-and-medicine",
        tmp_path / "equipment" / "things-of-virtue",
        tmp_path / "equipment" / "references",
    ]
    for folder in checked_dirs:
        for md_file in folder.glob("*.md"):
            text = md_file.read_text(encoding="utf-8")
            for target, anchor in link_re.findall(text):
                if target.startswith("sources/"):
                    stem = target.removeprefix("sources/")
                    if stem not in reviewed_stems:
                        unresolved.append((md_file.name, target))
                    elif anchor and anchor.lower() not in get_anchors(stem):
                        missing_anchors.append((md_file.name, stem, anchor))
                elif "/" in target:
                    if target not in exported_rel_paths:
                        unresolved.append((md_file.name, target))
                elif target not in exported_stems:
                    unresolved.append((md_file.name, target))

    assert unresolved == [], f"Unresolved wikilinks: {unresolved}"
    assert missing_anchors == [], f"Missing source anchors: {missing_anchors}"

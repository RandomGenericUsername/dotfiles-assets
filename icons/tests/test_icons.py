"""Icon corpus tests: canonical template ownership, row semantics, and the gate.

The tests derive every count from `icons/mappings/icons.yaml` and the template
tree. A number typed into a test is a second source of truth that goes stale on
the next corpus edit; the row/file equality and the canonical path are the real
rules.

The gate tests drive `scripts/validate-icons.py` itself against a two-row
fixture corpus, so each new release-time check has a failure it is proven to
catch (and a pass it does not overreach into).
"""

from __future__ import annotations

import importlib.util
import sys
from copy import deepcopy
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
ICONS = ROOT / "icons"
MANIFEST = yaml.safe_load((ICONS / "mappings/icons.yaml").read_text())
TEMPLATES = ICONS / "templates"

_SPEC = importlib.util.spec_from_file_location(
    "validate_icons", ROOT / "scripts" / "validate-icons.py"
)
assert _SPEC and _SPEC.loader
validate_icons = importlib.util.module_from_spec(_SPEC)
sys.modules["validate_icons"] = validate_icons
_SPEC.loader.exec_module(validate_icons)

_CATALOG_SPEC = importlib.util.spec_from_file_location(
    "validate_catalog", ROOT / "scripts" / "validate-catalog.py"
)
assert _CATALOG_SPEC and _CATALOG_SPEC.loader
validate_catalog = importlib.util.module_from_spec(_CATALOG_SPEC)
sys.modules["validate_catalog"] = validate_catalog
_CATALOG_SPEC.loader.exec_module(validate_catalog)


def _group(name: str) -> dict:
    return MANIFEST[name]


def _variants(name: str) -> dict[str, dict]:
    return {variant["name"]: variant for variant in _group(name)["variants"]}


def _rows() -> list[tuple[str, str, str, str]]:
    """(group, variant name, style, template) for every row in the group map."""
    rows: list[tuple[str, str, str, str]] = []
    for group_name, group in MANIFEST.items():
        for variant in group["variants"]:
            style = variant.get("style") or "default"
            rows.append((group_name, variant["name"], style, variant["template"]))
    return rows


def test_every_row_owns_one_canonical_template() -> None:
    # The canonical hierarchy is `<group>/<variant>/<style>/icon.svg`, and the
    # composer materialized every shared drawing so a row owns exactly one file.
    # Deriving all three counts from the data/tree is the proof: a row count that
    # disagrees with the SVG count, or a template path shared by two rows, fails.
    rows = _rows()
    svgs = sorted(TEMPLATES.rglob("*.svg"))
    assert len(rows) == len(svgs)
    assert len({template for _group_name, _name, _style, template in rows}) == len(rows)
    assert {template for *_rest, template in rows} == {
        path.relative_to(TEMPLATES).as_posix() for path in svgs
    }

    for group_name, name, style, template in rows:
        assert template == f"{group_name}/{name}/{style}/icon.svg"
        assert (TEMPLATES / template).is_file(), template
        assert template.split("/", 1)[0] == group_name

    # A group directory holds only rows from that group: the top-level directory
    # is the group name, and every group has a directory at this tag.
    group_dirs = {path.name for path in TEMPLATES.iterdir() if path.is_dir()}
    assert group_dirs == set(MANIFEST)
    for directory in TEMPLATES.iterdir():
        if not directory.is_dir():
            continue
        for svg in directory.rglob("*.svg"):
            relative = svg.relative_to(TEMPLATES).as_posix()
            assert relative.startswith(f"{directory.name}/"), relative


def test_media_controls_carry_active_and_shape_states() -> None:
    group = _group("media-controls")
    assert group["surface"] == "dark-glass"
    assert group["color_mappings"]["COLOR_FOREGROUND"] == "on_surface"
    variants = _variants("media-controls")
    assert set(variants) == {"shuffle", "shuffle-active", "repeat", "repeat-once", "repeat-off"}
    assert "color_mappings" not in variants["shuffle"]
    assert variants["shuffle-active"]["color_mappings"]["COLOR_FOREGROUND"] == "primary"
    assert variants["repeat"]["color_mappings"]["COLOR_FOREGROUND"] == "primary"
    assert variants["repeat-once"]["color_mappings"]["COLOR_FOREGROUND"] == "primary"
    assert "color_mappings" not in variants["repeat-off"]
    for variant in variants.values():
        template = TEMPLATES / variant["template"]
        assert template.is_file(), template
        assert "{{COLOR_FOREGROUND}}" in template.read_text(), template
    assert 'fill-opacity="0.5"' in (TEMPLATES / variants["shuffle"]["template"]).read_text()
    assert 'fill-opacity' not in (TEMPLATES / variants["shuffle-active"]["template"]).read_text()


def test_serves_matches_every_paint_site() -> None:
    # REQ-151: a group must declare every layer it is painted on, or the
    # surface-aware chain treats the glyph as a wrong-surface blank.
    # `brightness` is drawn by the dark-glass settings slider; the three media
    # groups are painted by both the dark-glass panel/tray and the wallpaper
    # media strip. Defaults stay where they were.
    assert _group("brightness")["surface"] == "wallpaper"
    assert _group("brightness")["serves"] == ["wallpaper", "dark-glass"]
    for name in ("media-controls", "media-transport", "media-transport-panel"):
        assert _group(name)["surface"] == "dark-glass"
        assert _group(name)["serves"] == ["wallpaper", "dark-glass"]

    # No other group was widened: these are the only multi-surface groups.
    multi_surface = {
        name
        for name, group in MANIFEST.items()
        if len(group.get("serves", [group["surface"]])) > 1
    }
    assert multi_surface == {
        "battery",
        "power-menu",
        "bluetooth",
        "volume",
        "microphone",
        "brightness",
        "media-controls",
        "media-transport",
        "media-transport-panel",
    }


def test_settings_gear_is_one_drawing_owned_by_both_rows() -> None:
    settings = _variants("settings")["default"]
    panel = _variants("settings-panel")["settings"]
    assert settings["template"] == "settings/default/default/icon.svg"
    assert panel["template"] == "settings-panel/settings/default/icon.svg"
    # The canonical hierarchy gives each row its own file; schema_major 2 still
    # single-sources the byte-identical drawing, so the two copies cannot drift.
    assert settings["template"] != panel["template"]
    assert (TEMPLATES / settings["template"]).read_bytes() == (
        TEMPLATES / panel["template"]
    ).read_bytes()
    for variant in (settings, panel):
        path = TEMPLATES / variant["template"]
        assert path.is_file(), path
        text = path.read_text()
        assert 'viewBox="0 0 1024 1024"' in text
        assert "{{COLOR_FOREGROUND}}" in text
    assert _group("settings")["surface"] == "wallpaper"
    assert _group("settings-panel")["surface"] == "dark-glass"
    assert "color_mappings" not in panel
    assert _group("settings-panel")["color_mappings"]["COLOR_FOREGROUND"] == "on_surface"


def test_schema_major_2_retires_system_rows_and_collapses_ladders() -> None:
    names = {
        variant["name"]
        for group in MANIFEST.values()
        for variant in group["variants"]
    }
    assert not [name for name in names if name.startswith("system-")]

    # The collapse is provenance, not path sharing: the materialized copies are
    # byte-identical, so the drawing is still one drawing while every row owns
    # its canonical file.
    ladder_groups = {
        "signal-": "settings-panel/signal-high/default/icon.svg",
        "wifi-signal-": "settings-panel/wifi-signal-full/default/icon.svg",
        "bluetooth-signal-": "settings-panel/bluetooth-signal-full/default/icon.svg",
    }
    variants = _variants("settings-panel")
    for prefix, exemplar in ladder_groups.items():
        names_in_group = [name for name in variants if name.startswith(prefix)]
        assert names_in_group, prefix
        expected = (TEMPLATES / exemplar).read_bytes()
        for name in names_in_group:
            assert (TEMPLATES / variants[name]["template"]).read_bytes() == expected, name
        if prefix == "signal-":
            for name in names_in_group:
                if name.endswith(("-low", "-medium", "-good")):
                    assert any(
                        token.startswith("OPACITY_")
                        for token in (variants[name].get("color_mappings") or {})
                    ), name

    volume = _variants("volume")
    assert volume["medium"]["template"] == "volume/medium/default/icon.svg"
    assert volume["max"]["template"] == "volume/max/default/icon.svg"
    assert volume["medium"]["template"] != volume["max"]["template"]
    assert (TEMPLATES / volume["medium"]["template"]).read_bytes() == (
        TEMPLATES / volume["max"]["template"]
    ).read_bytes()
    assert volume["medium"]["color_mappings"]["OPACITY_ARC_1"] == "0.5"

    network = _variants("network")
    for state in ("wifi-high", "wifi-medium", "wifi-low"):
        default = network[f"{state}-default"]["template"]
        rounded = network[f"{state}-rounded"]["template"]
        assert default == f"network/{state}-default/default/icon.svg"
        assert rounded == f"network/{state}-rounded/rounded/icon.svg"
        assert (TEMPLATES / default).read_bytes() == (
            TEMPLATES / "network/wifi-high-default/default/icon.svg"
        ).read_bytes()
        assert (TEMPLATES / rounded).read_bytes() == (
            TEMPLATES / "network/wifi-high-rounded/rounded/icon.svg"
        ).read_bytes()
    assert network["ethernet-connected-rounded"]["template"] != (
        network["ethernet-connected-bold"]["template"]
    )
    assert (TEMPLATES / network["ethernet-connected-rounded"]["template"]).read_bytes() == (
        TEMPLATES / network["ethernet-connected-bold"]["template"]
    ).read_bytes()
    assert _group("network")["styles"] == ["default", "bold", "rounded"]


def test_bluetooth_carries_rune_and_badge_as_styles_chosen_per_surface() -> None:
    group = _group("bluetooth")
    # ONE category, two art sets: the style axis carries the drawing, and
    # `surface_styles` says which surface renders which style (REQ-150).
    assert group["styles"] == ["rune", "badge"]
    assert group["surface_styles"] == {"wallpaper": "rune", "dark-glass": "badge"}
    assert group["serves"] == ["wallpaper", "dark-glass"]
    assert group["surface"] == "wallpaper"
    # `surface_styles` is a render-time choice, not a row-placement contract: the
    # group's default surface may select a non-default style and any declared
    # style may be selected on any served surface (REQ-150 correction).
    assert group["styles"][0] == "rune"
    # The bar's state table is resolution data and does not move.
    assert group["bar_mappings"]["states"] == {
        "bluetooth-on": "bluetooth-on",
        "bluetooth-off": "bluetooth-off",
    }

    variants = _variants("bluetooth")
    assert set(variants) == {
        "bluetooth-on",
        "bluetooth-off",
        "bluetooth-on-badge",
        "bluetooth-off-badge",
    }
    assert {(v["state"], v["style"]) for v in variants.values()} == {
        ("bluetooth-on", "rune"),
        ("bluetooth-off", "rune"),
        ("bluetooth-on", "badge"),
        ("bluetooth-off", "badge"),
    }

    # The rune set is the bar art, on the group's default (wallpaper) surface.
    for name in ("bluetooth-on", "bluetooth-off"):
        assert variants[name]["style"] == "rune"
        assert "template" in variants[name]
        assert "surface" not in variants[name]
        assert "color_mappings" not in variants[name]

    # The badge set is the PANEL art: the same drawing as the settings-panel
    # rows (materialized per row) and the panel's own pins -- on = accent tint,
    # off = the panel ink. No row-level `surface`: the style is served on every
    # surface of the group, so a flip of `surface_styles` is legal.
    panel = _variants("settings-panel")
    panel_drawing = (TEMPLATES / panel["bluetooth"]["template"]).read_bytes()
    for name in ("bluetooth-on-badge", "bluetooth-off-badge"):
        assert variants[name]["style"] == "badge"
        assert "surface" not in variants[name]
        assert (TEMPLATES / variants[name]["template"]).read_bytes() == panel_drawing
    assert variants["bluetooth-on-badge"]["color_mappings"]["COLOR_FOREGROUND"] == "primary"
    assert variants["bluetooth-off-badge"]["color_mappings"]["COLOR_FOREGROUND"] == "on_surface"
    assert panel["bluetooth"]["color_mappings"]["COLOR_FOREGROUND"] == "primary"
    assert "color_mappings" not in panel["bluetooth-off"]
    assert TEMPLATES.joinpath(panel["bluetooth"]["template"]).is_file()


# --------------------------------------------------------------------------- #
# The gate's new release-time checks, each driven through check_mappings()
# --------------------------------------------------------------------------- #


def _svg() -> str:
    return '<svg xmlns="http://www.w3.org/2000/svg"></svg>'


def _base_group() -> dict:
    return {
        "g": {
            "surface": "wallpaper",
            "color_mappings": {"COLOR_FOREGROUND": "on_backdrop"},
            "variants": [
                {"name": "a", "template": "g/a/default/icon.svg", "output": "a.svg"},
            ],
            "bar_mappings": {
                "widget": "g",
                "icon_size": 24,
                "states": {"a": "a"},
            },
        }
    }


def _write_corpus(root: Path, groups: dict) -> None:
    mappings = root / "icons" / "mappings"
    mappings.mkdir(parents=True)
    (mappings / "icons.yaml").write_text("g: {}\n")
    (mappings / "defaults.yaml").write_text(
        "defaults:\n  COLOR_FOREGROUND: on_backdrop\n"
    )
    proposal: list[str] = []
    for group_name, entry in groups.items():
        proposal.append(f"`{group_name}`")
        for variant in entry["variants"]:
            proposal.append(f"`{variant['name']}`")
            target = root / "icons" / "templates" / variant["template"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(_svg())
    (mappings / "ROLE-MIGRATION.md").write_text("\n".join(proposal) + "\n")


def _with_wlogout(groups: dict) -> dict:
    """Add a minimal valid wlogout group unless the test supplies its own."""
    if "wlogout" in groups:
        return groups
    groups = deepcopy(groups)
    groups["wlogout"] = {
        "surface": "wallpaper",
        "color_mappings": {"COLOR_FOREGROUND": "on_backdrop"},
        "variants": [
            {
                "name": "lock",
                "template": "wlogout/lock/default/icon.svg",
                "output": "lock.svg",
            }
        ],
    }
    return groups


def _run_gate(tmp_path: Path, monkeypatch, groups: dict):
    root = tmp_path
    groups = _with_wlogout(groups)
    _write_corpus(root, groups)
    _write_wlogout_stylesheet(
        root, [variant["output"] for variant in groups["wlogout"]["variants"]]
    )
    monkeypatch.setattr(
        validate_icons,
        "parse_yaml_subset",
        lambda _text, _source: deepcopy(groups),
    )
    errors: list[str] = []
    notes: list[str] = []
    validate_icons.check_mappings(
        root,
        {"COLOR_FOREGROUND": "on_backdrop"},
        {"on_backdrop", "on_surface", "primary"},
        [],
        errors,
        notes,
    )
    return errors, notes


def test_gate_accepts_the_base_fixture(tmp_path, monkeypatch) -> None:
    errors, _notes = _run_gate(tmp_path, monkeypatch, _base_group())
    assert errors == []


def test_gate_rejects_duplicate_output_within_a_group(tmp_path, monkeypatch) -> None:
    groups = _base_group()
    groups["g"]["variants"].append(
        {"name": "b", "template": "g/b/default/icon.svg", "output": "a.svg"}
    )
    errors, _notes = _run_gate(tmp_path, monkeypatch, groups)
    assert any("already emitted by another variant in group 'g'" in e for e in errors), errors


def test_gate_rejects_duplicate_output_across_groups(tmp_path, monkeypatch) -> None:
    groups = _base_group()
    groups["h"] = {
        "surface": "wallpaper",
        "color_mappings": {"COLOR_FOREGROUND": "on_backdrop"},
        "variants": [
            {"name": "b", "template": "h/b/default/icon.svg", "output": "a.svg"},
        ],
    }
    errors, _notes = _run_gate(tmp_path, monkeypatch, groups)
    assert any("also emitted by group 'g'" in e for e in errors), errors


@pytest.mark.parametrize("widget", ["", "   ", 7])
def test_gate_rejects_a_bad_bar_widget(tmp_path, monkeypatch, widget) -> None:
    groups = _base_group()
    groups["g"]["bar_mappings"]["widget"] = widget
    errors, _notes = _run_gate(tmp_path, monkeypatch, groups)
    assert any("bar_mappings.widget` must be a non-empty string" in e for e in errors), errors


@pytest.mark.parametrize("size", [0, -1, "24", 2.5, True])
def test_gate_rejects_a_bad_icon_size(tmp_path, monkeypatch, size) -> None:
    groups = _base_group()
    groups["g"]["bar_mappings"]["icon_size"] = size
    errors, _notes = _run_gate(tmp_path, monkeypatch, groups)
    assert any("bar_mappings.icon_size` must be a positive integer" in e for e in errors), errors


def test_gate_rejects_a_non_string_state_key(tmp_path, monkeypatch) -> None:
    groups = _base_group()
    groups["g"]["bar_mappings"]["states"] = {123: "a"}
    errors, _notes = _run_gate(tmp_path, monkeypatch, groups)
    assert any("state key 123 must be a non-empty string" in e for e in errors), errors


def test_gate_rejects_unknown_group_variant_and_bar_keys(tmp_path, monkeypatch) -> None:
    groups = _base_group()
    groups["g"]["mystery"] = 1
    groups["g"]["variants"][0]["mystery"] = 1
    groups["g"]["bar_mappings"]["mystery"] = 1
    errors, _notes = _run_gate(tmp_path, monkeypatch, groups)
    assert any("unknown key(s) ['mystery']" in e for e in errors), errors
    assert any("unknown variant key(s) ['mystery']" in e for e in errors), errors
    assert any("unknown `bar_mappings` key(s) ['mystery']" in e for e in errors), errors


def test_gate_rejects_a_state_target_that_does_not_declare_the_state(
    tmp_path, monkeypatch
) -> None:
    # Unstyled (no `styles`): the table key and the target row's `state` must
    # agree, exactly as they do on a styled group.
    groups = _base_group()
    groups["g"]["bar_mappings"]["states"] = {"other": "a"}
    errors, _notes = _run_gate(tmp_path, monkeypatch, groups)
    assert any("must resolve to a row that draws that state" in e for e in errors), errors


def test_gate_rejects_an_unaddressable_declared_state(tmp_path, monkeypatch) -> None:
    # A row that declares `state:` is part of the bar vocabulary and must be
    # addressable; a row that declares none (power-menu's modern variants) is
    # outside it and needs no table entry.
    groups = _base_group()
    groups["g"]["variants"].append(
        {
            "name": "b",
            "state": "other",
            "template": "g/b/default/icon.svg",
            "output": "b.svg",
        }
    )
    errors, _notes = _run_gate(tmp_path, monkeypatch, groups)
    assert any("declares state 'other'" in e for e in errors), errors


def test_gate_requires_an_explicit_style_on_a_styled_group(tmp_path, monkeypatch) -> None:
    groups = _base_group()
    groups["g"]["styles"] = ["default", "bold"]
    errors, _notes = _run_gate(tmp_path, monkeypatch, groups)
    assert any("must declare its `style`" in e for e in errors), errors


def _styled_group() -> dict:
    return {
        "b": {
            "surface": "wallpaper",
            "serves": ["wallpaper", "dark-glass"],
            "styles": ["rune", "badge"],
            "surface_styles": {"wallpaper": "rune", "dark-glass": "badge"},
            "color_mappings": {"COLOR_FOREGROUND": "on_backdrop"},
            "variants": [
                {
                    "name": "on-rune",
                    "state": "on",
                    "style": "rune",
                    "template": "b/on-rune/rune/icon.svg",
                    "output": "b-on-rune.svg",
                },
                {
                    "name": "off-rune",
                    "state": "off",
                    "style": "rune",
                    "template": "b/off-rune/rune/icon.svg",
                    "output": "b-off-rune.svg",
                },
                {
                    "name": "on-badge",
                    "state": "on",
                    "style": "badge",
                    "template": "b/on-badge/badge/icon.svg",
                    "output": "b-on-badge.svg",
                },
            ],
            "bar_mappings": {
                "widget": "b",
                "icon_size": 24,
                "states": {"on": "on-rune", "off": "off-rune"},
            },
        }
    }


def test_gate_rejects_a_surface_style_with_a_state_hole(tmp_path, monkeypatch) -> None:
    errors, _notes = _run_gate(tmp_path, monkeypatch, _styled_group())
    assert any(
        "surface 'dark-glass' selects style 'badge', which has no row for state(s) 'off'"
        in e
        for e in errors
    ), errors


def test_gate_rejects_surface_styles_that_name_an_unserved_surface(
    tmp_path, monkeypatch
) -> None:
    groups = _styled_group()
    groups["b"]["surface_styles"]["solid"] = "rune"
    errors, _notes = _run_gate(tmp_path, monkeypatch, groups)
    assert any("is not a surface the group serves" in e for e in errors), errors


def test_gate_rejects_surface_styles_that_name_an_undeclared_style(
    tmp_path, monkeypatch
) -> None:
    groups = _styled_group()
    groups["b"]["surface_styles"]["wallpaper"] = "nope"
    errors, _notes = _run_gate(tmp_path, monkeypatch, groups)
    assert any("it must be one of the declared styles" in e for e in errors), errors


def test_gate_rejects_a_non_canonical_template_path(tmp_path, monkeypatch) -> None:
    groups = _base_group()
    groups["g"]["variants"][0]["template"] = "other/a/default/icon.svg"
    errors, _notes = _run_gate(tmp_path, monkeypatch, groups)
    assert any("the canonical path for this row is" in e for e in errors), errors
    assert any("sits outside a group directory" in e for e in errors), errors


def test_gate_notes_an_orphan_template_without_failing(tmp_path, monkeypatch) -> None:
    groups = _base_group()
    orphan = tmp_path / "icons" / "templates" / "g" / "orphan" / "default" / "icon.svg"
    orphan.parent.mkdir(parents=True)
    orphan.write_text(_svg())
    errors, notes = _run_gate(tmp_path, monkeypatch, groups)
    assert errors == []
    assert any("referenced by no variant" in note for note in notes), notes


# --------------------------------------------------------------------------- #
# The wlogout stylesheet <-> group artifact contract
# --------------------------------------------------------------------------- #


def _write_wlogout_stylesheet(root: Path, names: list[str]) -> None:
    stylesheet = root / "templates" / "wlogout" / "style.css.tpl"
    stylesheet.parent.mkdir(parents=True)
    rules = "\n".join(
        f'#{name.removesuffix(".svg")} {{ background-image: '
        f'image(url("{{{{STATE_ROOT}}}}/dotfiles/current/icons/{name}")); }}'
        for name in names
    )
    stylesheet.write_text(rules + "\n")


def _wlogout_errors(root: Path, group: dict) -> list[str]:
    errors: list[str] = []
    validate_icons.check_wlogout_artifacts(
        root, {"wlogout": deepcopy(group)}, errors
    )
    return errors


def test_wlogout_stylesheet_matches_the_group_artifacts() -> None:
    errors: list[str] = []
    references = validate_icons.check_wlogout_artifacts(ROOT, MANIFEST, errors)
    assert errors == []
    assert references == len(_group("wlogout")["variants"])
    assert len(_group("wlogout").get("serves", [_group("wlogout")["surface"]])) == 1


def test_wlogout_gate_rejects_a_referenced_name_that_is_not_an_output(
    tmp_path,
) -> None:
    group = _group("wlogout")
    names = [variant["output"] for variant in group["variants"]] + ["ghost.svg"]
    _write_wlogout_stylesheet(tmp_path, names)
    errors = _wlogout_errors(tmp_path, group)
    assert any("'ghost.svg' is not the `output` of a `wlogout` variant" in e for e in errors), errors


def test_wlogout_gate_rejects_an_unreferenced_variant(tmp_path) -> None:
    group = _group("wlogout")
    names = [
        variant["output"] for variant in group["variants"] if variant["name"] != "lock"
    ]
    _write_wlogout_stylesheet(tmp_path, names)
    errors = _wlogout_errors(tmp_path, group)
    assert any("output 'lock.svg' is not referenced by the stylesheet" in e for e in errors), errors


def test_wlogout_gate_rejects_a_multi_surface_group(tmp_path) -> None:
    group = deepcopy(_group("wlogout"))
    group["serves"] = ["wallpaper", "dark-glass"]
    _write_wlogout_stylesheet(
        tmp_path, [variant["output"] for variant in group["variants"]]
    )
    errors = _wlogout_errors(tmp_path, group)
    assert any("move it to the suffixed names" in e for e in errors), errors


# --------------------------------------------------------------------------- #
# The catalog's derived counts (no free-text number is trusted on its own)
# --------------------------------------------------------------------------- #


def test_catalog_derived_counts_match_the_mapping_and_tree() -> None:
    catalog = yaml.safe_load((ROOT / "catalog.yaml").read_text())
    declared = catalog["classes"]["icons"]["derived_counts"]
    derived = validate_catalog.derive_icons_counts(ROOT)
    assert declared == derived
    assert derived == {
        "template_dirs": len({template.split("/", 1)[0] for *_x, template in _rows()}),
        "svg_files": len(list(TEMPLATES.rglob("*.svg"))),
        "variant_rows": len(_rows()),
    }


def test_catalog_gate_rejects_a_stale_derived_count() -> None:
    errors: list[str] = []
    validate_catalog.check_derived_counts(
        ROOT, "icons", {"template_dirs": 13, "svg_files": 106, "variant_rows": 130}, errors
    )
    assert any("derived_counts.template_dirs is 13" in e for e in errors), errors
    assert any("derived_counts.svg_files is 106" in e for e in errors), errors
    assert any("derived_counts.variant_rows is 130" in e for e in errors), errors

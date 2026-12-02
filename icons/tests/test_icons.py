"""Icon corpus tests: canonical ownership, the family model, and the gate.

Every count is derived from `icons/mappings/icons.yaml` and the template tree. A
number typed into a test is a second source of truth that goes stale on the next
corpus edit; the row/file equality and the canonical path are the real rules.

The gate tests drive `scripts/validate-icons.py` itself against a small fixture
corpus, so each release-time check has a failure it is proven to catch.
"""

from __future__ import annotations

import importlib.util
import re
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

HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def _group(name: str) -> dict:
    return MANIFEST[name]


def _variants(name: str) -> dict[str, dict]:
    return {variant["name"]: variant for variant in _group(name)["variants"]}


def _rows() -> list[tuple[str, str, str, str, str]]:
    """(group, variant name, state, style, template) for every row."""
    rows: list[tuple[str, str, str, str, str]] = []
    for group_name, group in MANIFEST.items():
        for variant in group["variants"]:
            state = variant.get("state", variant["name"])
            style = variant.get("style") or "default"
            rows.append((group_name, variant["name"], state, style, variant["template"]))
    return rows


def test_every_row_owns_one_canonical_template() -> None:
    # Canonical hierarchy: `<group>/<state>/<style>/icon.svg`, one file per row.
    rows = _rows()
    svgs = sorted(TEMPLATES.rglob("*.svg"))
    assert len(rows) == len(svgs)
    assert len({template for *_rest, template in rows}) == len(rows)
    assert {template for *_rest, template in rows} == {
        path.relative_to(TEMPLATES).as_posix() for path in svgs
    }

    for group_name, name, state, style, template in rows:
        assert template == f"{group_name}/{state}/{style}/icon.svg", (group_name, name)
        assert (TEMPLATES / template).is_file(), template
        assert template.split("/", 1)[0] == group_name

    group_dirs = {path.name for path in TEMPLATES.iterdir() if path.is_dir()}
    assert group_dirs == set(MANIFEST)
    for directory in TEMPLATES.iterdir():
        if not directory.is_dir():
            continue
        for svg in directory.rglob("*.svg"):
            relative = svg.relative_to(TEMPLATES).as_posix()
            assert relative.startswith(f"{directory.name}/"), relative


def test_no_group_or_variant_pins_the_ink() -> None:
    # The surface owns the ink; only defaults.yaml declares COLOR_FOREGROUND.
    assert validate_icons.load_defaults(ROOT, [])["COLOR_FOREGROUND"] == "on_surface"
    for group_name, group in MANIFEST.items():
        mappings = group.get("color_mappings") or {}
        assert not (set(mappings) & set(validate_icons.INK_TOKENS)), group_name
        for variant in group["variants"]:
            mappings = variant.get("color_mappings") or {}
            assert not (set(mappings) & set(validate_icons.INK_TOKENS)), (
                group_name,
                variant["name"],
            )


def test_every_color_mapping_value_is_a_role_not_a_literal() -> None:
    roles = set(
        yaml.safe_load((ICONS / "mappings/vocabulary.json").read_text())["roles"]
    )
    defaults = validate_icons.load_defaults(ROOT, [])
    for group_name, group in MANIFEST.items():
        maps = [group.get("color_mappings") or {}]
        maps += [variant.get("color_mappings") or {} for variant in group["variants"]]
        for mapping in maps:
            for token, value in mapping.items():
                if token.startswith("COLOR_"):
                    assert not HEX.match(str(value)), (group_name, token, value)
                    assert value in roles, (group_name, token, value)
    for token, value in defaults.items():
        assert not HEX.match(str(value)), (token, value)
        assert value in roles, (token, value)


def test_wifi_is_one_family_with_bare_and_badge_styles() -> None:
    group = _group("wifi")
    assert group["surface"] == "wallpaper"
    assert group["serves"] == ["wallpaper", "dark-glass"]
    assert group["styles"] == ["bare", "badge"]
    assert group["surface_styles"] == {"wallpaper": "bare", "dark-glass": "badge"}
    assert group["color_mappings"]["COLOR_BACKGROUND"] == "surface_container_high"

    variants = _variants("wifi")
    assert {(v["state"], v["style"]) for v in variants.values()} == {
        (state, style)
        for state in ("full", "high", "medium", "low")
        for style in ("bare", "badge")
    }
    # The bar's high and the panel's good unify on `high`.
    assert "good" not in {v["state"] for v in variants.values()}
    assert variants["full-badge"]["state"] == "full"
    assert variants["high-badge"]["state"] == "high"
    for name, variant in variants.items():
        assert "COLOR_FOREGROUND" not in (variant.get("color_mappings") or {})
        if variant["style"] == "badge":
            text = (TEMPLATES / variant["template"]).read_text()
            assert "{{COLOR_BACKGROUND}}" in text
            assert "{{COLOR_FOREGROUND}}" in text


def test_ethernet_and_wifi_status_are_split_bare_families() -> None:
    assert "network" not in MANIFEST
    ethernet = _group("ethernet")
    assert ethernet["surface"] == "wallpaper"
    assert ethernet["serves"] == ["wallpaper"]
    assert ethernet["styles"] == ["bare"]
    assert {v["state"] for v in ethernet["variants"]} == {
        "connected",
        "no-internet",
        "not-connected",
    }
    status = _group("wifi-status")
    assert status["surface"] == "wallpaper"
    assert status["styles"] == ["bare"]
    assert {v["state"] for v in status["variants"]} == {
        "no-internet",
        "not-connected",
    }
    for name in ("ethernet", "wifi-status"):
        for variant in _group(name)["variants"]:
            assert variant["style"] == "bare"
            assert variant["template"].startswith(f"{name}/")


def test_settings_is_one_gear_for_bar_and_panel() -> None:
    assert "settings-panel" not in MANIFEST
    group = _group("settings")
    assert group["surface"] == "wallpaper"
    assert group["serves"] == ["wallpaper", "dark-glass"]
    assert len(group["variants"]) == 1
    row = group["variants"][0]
    assert row["template"] == "settings/default/default/icon.svg"
    assert row["output"] == "status-bar-settings.svg"
    assert "{{COLOR_FOREGROUND}}" in (TEMPLATES / row["template"]).read_text()
    # The panel gear is not a second group/row any more.
    assert not (TEMPLATES / "settings-panel").exists()


def test_bluetooth_badge_style_replaces_the_panel_duplicate() -> None:
    group = _group("bluetooth")
    assert group["styles"] == ["rune", "badge"]
    assert group["surface_styles"] == {"wallpaper": "rune", "dark-glass": "badge"}
    variants = _variants("bluetooth")
    assert {(v["state"], v["style"]) for v in variants.values()} == {
        ("bluetooth-on", "rune"),
        ("bluetooth-off", "rune"),
        ("bluetooth-on", "badge"),
        ("bluetooth-off", "badge"),
    }
    for name, variant in variants.items():
        assert "COLOR_FOREGROUND" not in (variant.get("color_mappings") or {}), name
        assert "surface" not in variant
        assert (TEMPLATES / variant["template"]).is_file()


def test_bluetooth_signal_is_its_own_normalized_strength_family() -> None:
    group = _group("bluetooth-signal")
    assert group["surface"] == "dark-glass"
    assert group["serves"] == ["dark-glass"]
    assert group["styles"] == ["badge"]
    assert group["color_mappings"]["COLOR_BACKGROUND"] == "surface_container_high"
    variants = _variants("bluetooth-signal")
    assert set(variants) == {"full", "good", "medium", "low"}
    for variant in variants.values():
        assert "COLOR_FOREGROUND" not in (variant.get("color_mappings") or {})
        assert "COLOR_BACKGROUND" not in (variant.get("color_mappings") or {})
        assert variant["style"] == "badge"


def test_media_is_one_family_with_bare_and_filled_drawings() -> None:
    for retired in ("media-controls", "media-transport", "media-transport-panel"):
        assert retired not in MANIFEST
    group = _group("media")
    assert group["surface"] == "dark-glass"
    assert group["serves"] == ["wallpaper", "dark-glass"]
    assert group["styles"] == ["bare", "filled"]
    assert "surface_styles" not in group
    variants = _variants("media")
    assert {(v["state"], v["style"]) for v in variants.values()} == {
        ("shuffle", "bare"),
        ("shuffle-active", "bare"),
        ("repeat", "bare"),
        ("repeat-once", "bare"),
        ("repeat-off", "bare"),
        ("previous", "bare"),
        ("next", "bare"),
        ("play", "bare"),
        ("pause", "bare"),
        ("play", "filled"),
        ("pause", "filled"),
    }
    for variant in variants.values():
        assert "COLOR_FOREGROUND" not in (variant.get("color_mappings") or {})
    filled = (TEMPLATES / variants["play-filled"]["template"]).read_text()
    assert "{{COLOR_BACKGROUND}}" in filled


def test_the_retired_families_are_gone() -> None:
    names = {
        variant["name"] for group in MANIFEST.values() for variant in group["variants"]
    }
    assert not [name for name in names if name.startswith("system-")]
    assert not [name for name in names if name.startswith("signal-")]
    assert _group("wlogout")["surface"] == "wallpaper"


def test_categories_partition_every_group() -> None:
    data = yaml.safe_load((ICONS / "mappings/categories.yaml").read_text())
    categories = data["categories"]
    assert [category["name"] for category in categories] == [
        "Audio",
        "Connectivity",
        "Power",
        "System",
        "Launchers",
        "Interface",
        "Feedback",
        "Legacy · unassigned",
    ]
    assigned: list[str] = []
    for category in categories:
        assert category["groups"]
        assigned.extend(category["groups"])
    assert len(assigned) == len(set(assigned))
    assert set(assigned) == set(MANIFEST)
    # Compatibility: the taxonomy is not a mapping.
    assert "categories" in yaml.safe_load(
        (ICONS / "mappings/categories.yaml").read_text()
    )


# --------------------------------------------------------------------------- #
# The gate's release-time checks, each driven through check_mappings()
# --------------------------------------------------------------------------- #


def _svg() -> str:
    return '<svg xmlns="http://www.w3.org/2000/svg"></svg>'


def _base_group() -> dict:
    return {
        "g": {
            "surface": "wallpaper",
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


def _categories_for(groups: dict) -> list[dict]:
    return [{"name": "Test", "groups": list(groups)}]


def _categories_text(categories: list[dict]) -> str:
    lines = ["categories:"]
    for category in categories:
        lines.append(f"  - name: {category['name']}")
        lines.append("    groups:")
        for group in category["groups"]:
            lines.append(f"      - {group}")
    return "\n".join(lines) + "\n"


def _write_corpus(
    root: Path, groups: dict, categories: list[dict] | None = None
) -> None:
    mappings = root / "icons" / "mappings"
    mappings.mkdir(parents=True)
    (mappings / "icons.yaml").write_text("g: {}\n")
    (mappings / "defaults.yaml").write_text(
        "defaults:\n  COLOR_FOREGROUND: on_backdrop\n"
    )
    (mappings / "categories.yaml").write_text(
        _categories_text(categories if categories is not None else _categories_for(groups))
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
        "variants": [
            {
                "name": "lock",
                "template": "wlogout/lock/default/icon.svg",
                "output": "lock.svg",
            }
        ],
    }
    return groups


def _run_gate(
    tmp_path: Path,
    monkeypatch,
    groups: dict,
    categories: list[dict] | None = None,
):
    root = tmp_path
    groups = _with_wlogout(groups)
    _write_corpus(root, groups, categories)
    _write_wlogout_stylesheet(
        root, [variant["output"] for variant in groups["wlogout"]["variants"]]
    )
    real_parse = validate_icons.parse_yaml_subset

    def fake_parse(text: str, source: str):
        if source == validate_icons.MANIFEST:
            return deepcopy(groups)
        return real_parse(text, source)

    monkeypatch.setattr(validate_icons, "parse_yaml_subset", fake_parse)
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


def test_gate_rejects_a_group_ink_pin(tmp_path, monkeypatch) -> None:
    groups = _base_group()
    groups["g"]["color_mappings"] = {"COLOR_FOREGROUND": "on_backdrop"}
    errors, _notes = _run_gate(tmp_path, monkeypatch, groups)
    assert any("is an ink pin" in e for e in errors), errors


def test_gate_rejects_a_variant_ink_pin(tmp_path, monkeypatch) -> None:
    groups = _base_group()
    groups["g"]["variants"][0]["color_mappings"] = {"COLOR_JOIN": "on_backdrop"}
    errors, _notes = _run_gate(tmp_path, monkeypatch, groups)
    assert any("is an ink pin" in e for e in errors), errors


def test_gate_rejects_a_literal_hex_mapping_value(tmp_path, monkeypatch) -> None:
    groups = _base_group()
    groups["g"]["color_mappings"] = {"COLOR_ACCENT": "#ff0000"}
    errors, _notes = _run_gate(tmp_path, monkeypatch, groups)
    assert any("literal colours are forbidden" in e for e in errors), errors


def test_gate_rejects_literal_paint_in_a_non_brand_template(
    tmp_path, monkeypatch
) -> None:
    groups = _base_group()
    _write_corpus(tmp_path, _with_wlogout(groups))
    path = tmp_path / "icons" / "templates" / "g" / "a" / "default" / "icon.svg"
    path.write_text('<svg xmlns="http://www.w3.org/2000/svg"><path fill="#ff0000"/></svg>')
    real_parse = validate_icons.parse_yaml_subset

    def fake_parse(text: str, source: str):
        if source == validate_icons.MANIFEST:
            return deepcopy(_with_wlogout(groups))
        return real_parse(text, source)

    monkeypatch.setattr(validate_icons, "parse_yaml_subset", fake_parse)
    _write_wlogout_stylesheet(tmp_path, ["lock.svg"])
    errors: list[str] = []
    validate_icons.check_mappings(
        tmp_path, {"COLOR_FOREGROUND": "on_backdrop"}, {"on_surface"}, [], errors, []
    )
    assert any("literal paint" in e for e in errors), errors


def test_gate_rejects_a_shared_template_path(tmp_path, monkeypatch) -> None:
    groups = _base_group()
    groups["g"]["variants"].append(
        {"name": "b", "template": "g/a/default/icon.svg", "output": "b.svg"}
    )
    errors, _notes = _run_gate(tmp_path, monkeypatch, groups)
    assert any("is also owned by" in e for e in errors), errors


def test_gate_rejects_a_style_that_owns_no_row(tmp_path, monkeypatch) -> None:
    groups = _base_group()
    groups["g"]["styles"] = ["default", "bold"]
    groups["g"]["variants"][0]["style"] = "default"
    errors, _notes = _run_gate(tmp_path, monkeypatch, groups)
    assert any("own no row" in e for e in errors), errors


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
    groups = _base_group()
    groups["g"]["bar_mappings"]["states"] = {"other": "a"}
    errors, _notes = _run_gate(tmp_path, monkeypatch, groups)
    assert any("must resolve to a row that draws that state" in e for e in errors), errors


def test_gate_rejects_an_unaddressable_declared_state(tmp_path, monkeypatch) -> None:
    groups = _base_group()
    groups["g"]["variants"].append(
        {
            "name": "b",
            "state": "other",
            "template": "g/other/default/icon.svg",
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
            "variants": [
                {
                    "name": "on-rune",
                    "state": "on",
                    "style": "rune",
                    "template": "b/on/rune/icon.svg",
                    "output": "b-on-rune.svg",
                },
                {
                    "name": "off-rune",
                    "state": "off",
                    "style": "rune",
                    "template": "b/off/rune/icon.svg",
                    "output": "b-off-rune.svg",
                },
                {
                    "name": "on-badge",
                    "state": "on",
                    "style": "badge",
                    "template": "b/on/badge/icon.svg",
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
# The categories taxonomy
# --------------------------------------------------------------------------- #


def test_gate_rejects_an_uncategorized_group(tmp_path, monkeypatch) -> None:
    groups = _with_wlogout(_base_group())
    categories = [{"name": "Test", "groups": ["wlogout"]}]
    errors, _notes = _run_gate(tmp_path, monkeypatch, groups, categories)
    assert any("group(s) have no category" in e for e in errors), errors


def test_gate_rejects_an_unknown_group_in_a_category(tmp_path, monkeypatch) -> None:
    groups = _with_wlogout(_base_group())
    categories = [
        {"name": "Test", "groups": list(groups) + ["ghost"]},
    ]
    errors, _notes = _run_gate(tmp_path, monkeypatch, groups, categories)
    assert any("'ghost' is not a group" in e for e in errors), errors


def test_gate_rejects_a_group_on_two_shelves(tmp_path, monkeypatch) -> None:
    groups = _with_wlogout(_base_group())
    categories = [
        {"name": "Test", "groups": list(groups)},
        {"name": "Other", "groups": ["g"]},
    ]
    errors, _notes = _run_gate(tmp_path, monkeypatch, groups, categories)
    assert any("already appears in category" in e for e in errors), errors


def test_gate_rejects_a_missing_categories_file(tmp_path, monkeypatch) -> None:
    groups = _with_wlogout(_base_group())
    _write_corpus(tmp_path, groups)
    (tmp_path / "icons" / "mappings" / "categories.yaml").unlink()
    real_parse = validate_icons.parse_yaml_subset

    def fake_parse(text: str, source: str):
        if source == validate_icons.MANIFEST:
            return deepcopy(groups)
        return real_parse(text, source)

    monkeypatch.setattr(validate_icons, "parse_yaml_subset", fake_parse)
    errors: list[str] = []
    validate_icons.check_mappings(
        tmp_path, {"COLOR_FOREGROUND": "on_backdrop"}, {"on_surface"}, [], errors, []
    )
    assert any("categories.yaml: missing" in e for e in errors), errors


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

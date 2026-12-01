#!/usr/bin/env python3
"""validate-skins -- the `skins` class contract, asserted against the corpus.

WHAT THIS GATE PROVES (Appearance token model v2, contracts v0.14.0):

  1. THE LOCAL CONTRACT IS HONEST. `skins/schema.json` carries
     `schema_major: 2`, names the canonical `contracts` paths and proves its
     vendored claim: every file under `skins/contracts/` is a byte copy whose
     sha256 matches `skins/contracts/PIN`. The three appearance schemas are the
     delegates (`appearance-manifest`, `appearance-json`,
     `appearance-artifact`); the generation manifest schema is vendored for
     contract-byte parity (this class does not emit generations), and the
     frozen v1 skin schemas are pinned at the same tag for provenance. The
     51-role palette list is `palette.v1`, checked against
     `icons/mappings/vocabulary.json`.

  2. EVERY MANIFEST IS A V2 APPEARANCE MANIFEST. The required manifests exist
     (currently `glass`, `flat`, `paper`, `terminal` and `terminal-host`), no
     extra manifest hides beside them, `name` equals the file stem,
     and the document validates against the vendored `appearance-manifest`
     schema (nested `surface`, `state`, `type`, `ink`, `layout.<app>`, optional
     `mode.dark`/`mode.light` overrides and the optional root `host` policy).
     A `structure`, `variant`, `transition` or `animation` property fails;
     layout keys must be namespaced app names with numeric values. `host` is a
     policy object, not a token group: its `inherit` allowlist is non-empty,
     unique and limited to the outer panel plus the inner rectangle radii:
     `surface.panel.radius`, `surface.panel.border-width`,
     `surface.card.radius`, `surface.control.radius` and
     `surface.cell.radius`; `fallback` is `skin|error`. The allowlist is
     RECTANGLE-ONLY: `surface.pill.radius` is deliberately absent because a
     pill is a capsule whose identity stays explicit, and no padding, gap,
     type, paint, colour, state, layout or non-panel border-width path is
     delegable.

  3. EVERY MODE RESOLVES TO A VALID tokens.json. For each manifest the gate
     resolves the base groups plus the selected `mode.dark`/`mode.light`
     override (a provided group replaces the base group as a whole) and
     validates the result against the vendored `appearance-json` schema. The
     resolved document is `version: 2` plus the five fully resolved groups.
     The gate then feeds deterministic host probe values through every `[host]`
     policy: an inherited path must resolve to the supplied value, no other
     token may move, and a manifest with no `[host]` policy must be unchanged.
     This is how `glass`, `paper` and `terminal-host` follow the host panel and
     rectangle radii while `terminal` and `flat` stay explicit.

  4. PLACEHOLDER COVERAGE IS TWO-WAY AND THE PER-FORMAT UNIT RULE HOLDS.
     Every `{{SKIN_*}}` in a template is the flattened path of a v2 token
     (`surface.window.bg` -> `SKIN_SURFACE_WINDOW_BG`), every template expands
     for every manifest × mode, no placeholder is left unresolved, and a
     layout token (`SKIN_LAYOUT_*`) is an error in every format. CSS lengths
     render as `<n>px`, letter-spacing as `<n>em`, font-weight stays unitless;
     rasi lengths do the same while rasi paint resolves to a solid hyphenated
     palette role (never alpha, never an underscore). `conf` lengths render as
     bare kitty points (0.75 px→pt, two-decimal round-half-up, clamped), the
     font-family resolves to its first usable family and opacity stays a bare
     [0,1] decimal; every paint token in a conf template fails closed.

  5. THE TEMPLATE SET NAMES ITS FAMILY AND FORMAT. CSS targets are named
     `<configDir>.gtk.css.j2` and render `<configDir>.css`. Non-CSS artifacts
     are named `<consumer>.<format>.j2` (`rasi|conf|theme`) and render
     `<consumer>.<format>`. Any other `*.j2` suffix fails closed rather than
     being silently ignored.

  6. THIS CLASS DOES NOT OWN THE APP TARGET INVENTORY. The composition's
     app list owns which apps exist, and the installer derives one
     `<configDir>.gtk.css.j2` per app; this validator therefore checks every
     template it ACTUALLY has (name, placeholders, expansion, structure) and
     requires each non-app target the class declares in `frozen.non_app_targets`
     (`gtk3`, `gtk4`, `wlogout`) to have one. It never asserts a count or a
     hand-written app-target list, so adding an app target needs no edit here.
     `frozen.required_artifacts` still names the non-CSS consumers
     (`rofi`/`rasi`, `kitty`/`conf`) because those are class data, not the app
     inventory, and an unregistered artifact fails closed. The required
     six-role surface includes `window`; a manifest without it fails the
     vendored schema and is never populated from `panel`. The global
     GTK sheets are restricted to a conservative selector allowlist and may not
     emit layout/size properties; GTK3 rejects custom properties and
     colour-mixing; rasi rejects alpha compositing and underscore role names.
     The generated bytes, not only the template text, are scanned for those
     laws plus literal hex, structure tokens and transitions.

WHY STDLIB ONLY. A fresh clone must pass `make gates` with no virtualenv and no
network. The manifest format is TOML (`tomllib`, Python >= 3.11), the contract is
JSON, and the mini-validator below covers the exact JSON-Schema subset the
vendored canonical definitions use (`$ref`, `const`, `enum`, `type`, `minimum`,
`exclusiveMinimum`, `maximum`, `pattern`, `minLength`, `items`, `minItems`,
`uniqueItems`, `minProperties`, `required`, `properties`, `patternProperties`,
`additionalProperties`, `propertyNames`, `allOf`/`anyOf`/`oneOf`/`not`). The
fixture suite under
`skins/tests/` mirrors each negative case; `jsonschema`/`pytest` are NOT
required for this gate.

Usage: ``python3 scripts/validate-skins.py [--root REPO_ROOT]``
Exit 0 = all manifests, modes, templates and their coverage agree with v2.
Exit 1 = at least one violation, each naming the file and the reason.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import posixpath
import re
import sys
import tomllib
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

SKINS_DIR = "skins"
SCHEMA = "skins/schema.json"
MANIFESTS_DIR = "skins/manifests"
TEMPLATES_DIR = "skins/templates"
VOCABULARY = "icons/mappings/vocabulary.json"

CONTRACTS_DIR = "skins/contracts"
PIN = "skins/contracts/PIN"
VENDORED = {
    "appearance-manifest": "skins/contracts/appearance-manifest.schema.json",
    "appearance-json": "skins/contracts/appearance-json.schema.json",
    "appearance-artifact": "skins/contracts/appearance-artifact.schema.json",
    "generation-manifest": "skins/contracts/generation-manifest.schema.json",
    "skin-token": "skins/contracts/skin-token.schema.json",
    "skin-manifest": "skins/contracts/skin-manifest.schema.json",
    "skin-json": "skins/contracts/skin-json.schema.json",
}
DELEGATES = {
    "manifest": VENDORED["appearance-manifest"],
    "json": VENDORED["appearance-json"],
    "artifact": VENDORED["appearance-artifact"],
}
LEGACY = {
    VENDORED["skin-token"],
    VENDORED["skin-manifest"],
    VENDORED["skin-json"],
}
VENDORED_FILES = {posixpath.basename(rel): rel for rel in VENDORED.values()}
CANONICAL_PATHS = {
    "schemas/appearance-manifest.schema.json",
    "schemas/appearance-json.schema.json",
    "schemas/appearance-artifact.schema.json",
    "schemas/generation-manifest.schema.json",
    "schemas/skin-token.schema.json",
    "schemas/skin-manifest.schema.json",
    "schemas/skin-json.schema.json",
}
PIN_HASH = re.compile(r"^sha256\s+([0-9a-f]{64})\s+(\S+)$")
SOURCE_COMMIT = re.compile(r"^[0-9a-f]{40}$")
#: `<configDir>.gtk.css.j2`; the target config directory is the prefix.
TEMPLATE_NAME = re.compile(r"^[a-z0-9][a-z0-9_-]*\.gtk\.css\.j2$")
TEMPLATE_SUFFIX = ".gtk.css.j2"
#: Non-CSS artifact suffixes: `<consumer>.<format>.j2` -> `rasi|conf|theme`.
ARTIFACT_SUFFIXES = {
    ".rasi.j2": "rasi",
    ".conf.j2": "conf",
    ".theme.j2": "theme",
}
ARTIFACT_TEMPLATE_NAME = re.compile(
    r"^([a-z0-9](?:[a-z0-9-]*[a-z0-9])?)\.(rasi|conf|theme)\.j2$"
)
CSS_FORMAT = "css"

HEX_LITERAL = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b")
STRUCTURE_PROPERTY = re.compile(r"\b(?:structure|variant|variants|transition|animation)\s*:")
PLACEHOLDER = re.compile(r"\{\{(.*?)\}\}", re.DOTALL)
SKIN_PLACEHOLDER = re.compile(r"^SKIN_[A-Z0-9_]+$")
ROLE_REFERENCE = re.compile(r"@(?!define-color\b)([a-z][a-z0-9_]*)")
DEFINE_COLOR = re.compile(r"@define-color\s+([A-Za-z0-9_-]+)")
RASI_ALPHA = re.compile(r"\balpha\s*\(")
RASI_ROLE = re.compile(r"@([a-z0-9-]+)")
RASI_UNDERSCORE_ROLE = re.compile(r"@[A-Za-z0-9-]*_[A-Za-z0-9_-]*")
#: A conf length must be a bare kitty point number, never a CSS unit.
CONF_SUFFIX = re.compile(r"(?<![A-Za-z0-9_.-])\d+(?:\.\d+)?(?:px|pt)\b")
GTK3_FORBIDDEN = (
    ("GTK3 var()", re.compile(r"\bvar\s*\(")),
    ("GTK3 color-mix()", re.compile(r"\bcolor-mix\s*\(")),
)
#: The global GTK sheets are parsed by every GTK app, so their selector
#: surface is a frozen allowlist, not an app widget tree.
GTK_TARGETS = {"gtk3", "gtk4"}
GTK_SELECTORS = {
    "window",
    "headerbar",
    "button",
    "button:hover",
    "button:active",
    "button:focus",
    "button:checked",
    "entry",
    "entry:focus-within",
    "popover",
    ".card",
    "*:focus",
}
#: Layout/size declarations are not skin paint; the GTK global sheets may not
#: own them (padding, border-width, radius and font-weight are geometry/type).
GTK_LAYOUT_PROPERTY = re.compile(
    r"^\s*(?:min-width|min-height|max-width|max-height|width|height|"
    r"margin|margin-top|margin-right|margin-bottom|margin-left|font-size)\s*:"
)
GROUPS = ("surface", "state", "type", "ink", "layout")
CSS_GROUPS = ("surface", "state", "type", "ink")
MODES = ("dark", "light")

# ---------------------------------------------------------------------------
# Skin boundary — skin = role tokens/paint for app-declared surfaces.
#
# The v2 vocabulary is paint and rhythm: surface.{panel,card,cell,control,pill}
# fill/border/radius/padding, state.{hover,selected,focus,disabled}, type and
# ink. Everything a widget tree decides — which box exists, how big it is, where
# it sits, what its children are, whether a separator is drawn between two rows
# — belongs to the app's own CSS. A skin template may therefore declare only:
#
#   * a paint/state/type/ink declaration whose value is a palette role or a
#     {{SKIN_*}} token;
#   * a role `padding` whose value is exactly one {{SKIN_*}} padding token;
#     inner component spacing is app-owned, so a token plus any literal length
#     (or a directional padding) fails (owner decision 2026-11-13);
#   * a simple selector for the surface itself, plus `:hover`/`:focus`/
#     `:focus-visible`/`:disabled`/`.selected`/`.active`/`.checked` state
#     variants (compound, no combinator).
#
# It may not declare geometry, component type sizes/weights, structural
# borders/separators, toolkit sub-nodes (child/sibling/descendant selectors), a
# component/content subject (art tile, spinner, divider, slider trough,
# scrollbar) or a semantic signal dot. The app owns the live/playing dot and
# its behaviour with one semantic green; the skin may supply only the colour
# role, never the dot node.
#
# Enforcement is staged: `ags` is the bar surface the owner reviewed (REQ-005 /
# REQ-018 sound panel), `ags-wallpaper-selector` is the overlay surface
# reviewed for the REQ-005 overlay redesign, and `ags-clipboard` is the
# card-stage/compact overlay reviewed for REQ-042. All three are enforced now.
# The remaining five app targets are measured and reported but not failed yet,
# because the same defect is present in their long-standing extraction (owner
# decision 2026-11-13: migration-documented, not corpus-wide red). Extending
# BOUNDARY_TARGETS is the gate's migration switch, not a weakening: every
# target is checked by the same law.
# ---------------------------------------------------------------------------
BOUNDARY_TARGETS = ("ags", "ags-wallpaper-selector", "ags-clipboard")
BOUNDARY_LAYOUT_PROPERTIES = frozenset(
    {
        "min-width",
        "min-height",
        "max-width",
        "max-height",
        "width",
        "height",
        "margin",
        "margin-top",
        "margin-right",
        "margin-bottom",
        "margin-left",
        "padding-top",
        "padding-right",
        "padding-bottom",
        "padding-left",
        "inset",
        "inset-top",
        "inset-right",
        "inset-bottom",
        "inset-left",
        "top",
        "right",
        "bottom",
        "left",
        "position",
        "flex",
        "flex-grow",
        "flex-shrink",
        "flex-basis",
        "flex-direction",
        "flex-wrap",
        "grid",
        "grid-template",
        "grid-template-columns",
        "grid-template-rows",
        "grid-area",
        "grid-column",
        "grid-row",
        "order",
        "align-self",
        "align-items",
        "justify-content",
        "gap",
        "row-gap",
        "column-gap",
    }
)
BOUNDARY_STRUCTURAL_BORDERS = frozenset(
    {"border-top", "border-right", "border-bottom", "border-left"}
)
BOUNDARY_COMPONENT_TYPE = frozenset({"font-size", "font-weight", "letter-spacing"})
BOUNDARY_COMPONENT_CONTENT = frozenset({"text-transform"})
#: A selector that reaches into the widget tree is structure, not paint.
BOUNDARY_STRUCTURE_SELECTOR = re.compile(r"\s|[>+~]")
#: Semantic signal dots (`live`, `playing`, `mode`, `status`) are app-owned
#: content AND behaviour: the app decides when the dot exists and uses one
#: semantic green. The skin may supply that colour through a declared role, but
#: it must not paint the dot node or own a dot selector. Kept separate from the
#: generic component pattern so the gate names the decision.
BOUNDARY_SEMANTIC_SIGNAL = re.compile(r"\.(?:[a-z0-9-]*-)?dot$")
#: A component/content subject the skin must not own. The subject is the last
#: compound selector, so a declared surface's *state* stays allowed while a
#: separate art/dot/divider/slider node does not.
BOUNDARY_COMPONENT_SELECTOR = re.compile(
    r"\.(?:[a-z0-9-]*-)?"
    r"(?:scroll|scrollbar|slider|trough|viewport|contents|spinner|divider|"
    r"empty-art|track-art|app-tile|strip-art|art-image|track-badge)$"
)
#: A value that is exactly one {{SKIN_*}} token is a role value. The scan
#: replaces a placeholder with its bare name, so anything else (a literal, or a
#: token plus an extra length) is a component value.
BOUNDARY_TOKEN_VALUE = re.compile(r"^SKIN_[A-Z0-9_]+$")
#: The only token paths the canonical `[host]` policy may delegate. It covers
#: the outer panel plus the inner card/control/cell rectangle radii. The pill
#: radius is deliberately absent (a capsule stays a skin identity), and no
#: card/control/cell border width, padding, gap, type, paint, colour, state or
#: layout path is delegable.
HOST_INHERITABLE = (
    "surface.window.radius",
    "surface.window.border-width",
    "surface.panel.radius",
    "surface.panel.border-width",
    "surface.card.radius",
    "surface.control.radius",
    "surface.cell.radius",
)
#: Deterministic probe values the gate feeds through every `[host]` policy. They
#: are deliberately different from every skin fallback so a no-op resolution
#: cannot pass by accident.
HOST_PROBE = {
    "surface.window.radius": 17,
    "surface.window.border-width": 3,
    "surface.panel.radius": 13,
    "surface.panel.border-width": 2,
    "surface.card.radius": 14,
    "surface.control.radius": 15,
    "surface.cell.radius": 16,
}
FORBIDDEN_TOP_KEYS = {
    "structure",
    "variant",
    "variants",
    "transition",
    "animation",
    "density",
    "paint",
}

#: Patterns every manifest and template is scanned for, in addition to the
#: schema's own `frozen.forbidden_patterns`. They are the frozen spec's hard
#: bans, not a style preference: GTK 4.24 ignores transitions.
HARD_FORBIDDEN = {
    "literal hex colour": HEX_LITERAL,
    "CSS transition": re.compile(r"\btransition\s*:"),
    "CSS animation": re.compile(r"\banimation\s*:"),
    "structure/variant property": STRUCTURE_PROPERTY,
}


def _rel(path: Path, root: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def _compile(pattern: str, where: str, errors: list[str]) -> re.Pattern[str] | None:
    try:
        return re.compile(pattern)
    except re.error as exc:
        errors.append(f"{where}: invalid regex {pattern!r} ({exc})")
        return None


def _pointer(document, fragment: str, where: str, errors: list[str]):
    """Resolve a JSON Pointer fragment (`#/definitions/x`) inside a document."""
    pointer = fragment[1:] if fragment.startswith("#") else fragment
    if pointer in ("", "/"):
        return document
    if not pointer.startswith("/"):
        errors.append(f"{where}: unsupported $ref fragment {fragment!r}")
        return None
    node = document
    for raw in pointer.lstrip("/").split("/"):
        key = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(node, dict) and key in node:
            node = node[key]
        elif isinstance(node, list) and key.isdigit() and int(key) < len(node):
            node = node[int(key)]
        else:
            errors.append(f"{where}: unresolved $ref fragment {fragment!r}")
            return None
    return node


def _deref(
    spec,
    root: Path,
    current_rel: str,
    where: str,
    errors: list[str],
    stack: tuple[tuple[str, str], ...] = (),
):
    """Inline every `$ref` (local or external) so value checks need no resolver."""
    if isinstance(spec, list):
        return [
            _deref(item, root, current_rel, where, errors, stack) for item in spec
        ]
    if not isinstance(spec, dict):
        return spec
    if "$ref" not in spec:
        return {
            key: _deref(value, root, current_rel, where, errors, stack)
            for key, value in spec.items()
        }
    ref = spec["$ref"]
    if not isinstance(ref, str):
        errors.append(f"{where}: $ref must be a string, got {ref!r}")
        return {}
    file_part, _, fragment = ref.partition("#")
    target_rel = current_rel
    if file_part:
        target_rel = posixpath.normpath(
            posixpath.join(posixpath.dirname(current_rel), file_part)
        )
    target_path = root / target_rel
    try:
        document = json.loads(target_path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"{where}: cannot load $ref {ref!r} ({exc})")
        return {}
    target = _pointer(document, "#" + fragment, where, errors)
    key = (target_rel, fragment)
    if key in stack:
        errors.append(f"{where}: cyclic $ref {ref!r}")
        return {}
    resolved = _deref(target, root, target_rel, where, errors, stack + (key,))
    siblings = {k: v for k, v in spec.items() if k != "$ref"}
    if siblings:
        sibling_spec = _deref(siblings, root, current_rel, where, errors, stack)
        return {"allOf": [resolved, sibling_spec]}
    return resolved


def _matches_type(value, wanted: str) -> bool:
    if wanted == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if wanted == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if wanted == "string":
        return isinstance(value, str)
    if wanted == "object":
        return isinstance(value, dict)
    if wanted == "array":
        return isinstance(value, list)
    if wanted == "boolean":
        return isinstance(value, bool)
    if wanted == "null":
        return value is None
    return True


def _value_messages(spec: dict, value) -> list[str]:
    """Validate the JSON-Schema subset the vendored canonical set declares."""
    if not isinstance(spec, dict):
        return []
    messages: list[str] = []
    if "const" in spec and value != spec["const"]:
        messages.append(f"must be {spec['const']!r}, got {value!r}")
    if "enum" in spec and value not in spec["enum"]:
        messages.append(f"must be one of {spec['enum']!r}, got {value!r}")
    if "type" in spec:
        wanted = spec["type"]
        wanted_types = wanted if isinstance(wanted, list) else [wanted]
        if not any(_matches_type(value, item) for item in wanted_types):
            label = " or ".join(str(item) for item in wanted_types)
            messages.append(
                f"must be a {label}, got {type(value).__name__} ({value!r})"
            )
            return messages
    if isinstance(value, list):
        items = spec.get("items")
        if isinstance(items, dict):
            for index, item in enumerate(value):
                messages.extend(_value_messages(items, item))
        min_items = spec.get("minItems")
        if isinstance(min_items, int) and len(value) < min_items:
            messages.append(f"must have at least {min_items} item(s)")
        max_items = spec.get("maxItems")
        if isinstance(max_items, int) and len(value) > max_items:
            messages.append(f"must have at most {max_items} item(s)")
        if spec.get("uniqueItems") is True:
            seen: set[str] = set()
            for item in value:
                key = json.dumps(item, sort_keys=True, separators=(",", ":"))
                if key in seen:
                    messages.append("must not contain duplicate items")
                    break
                seen.add(key)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        minimum = spec.get("minimum")
        if isinstance(minimum, (int, float)) and value < minimum:
            messages.append(f"must be >= {minimum}, got {value!r}")
        exclusive_minimum = spec.get("exclusiveMinimum")
        if isinstance(exclusive_minimum, (int, float)) and value <= exclusive_minimum:
            messages.append(f"must be > {exclusive_minimum}, got {value!r}")
        maximum = spec.get("maximum")
        if isinstance(maximum, (int, float)) and value > maximum:
            messages.append(f"must be <= {maximum}, got {value!r}")
        exclusive_maximum = spec.get("exclusiveMaximum")
        if isinstance(exclusive_maximum, (int, float)) and value >= exclusive_maximum:
            messages.append(f"must be < {exclusive_maximum}, got {value!r}")
    if isinstance(value, str):
        min_length = spec.get("minLength")
        if isinstance(min_length, int) and len(value) < min_length:
            messages.append(f"must be at least {min_length} character(s)")
        pattern = spec.get("pattern")
        if isinstance(pattern, str):
            try:
                compiled = re.compile(pattern)
            except re.error as exc:
                messages.append(f"invalid schema pattern {pattern!r} ({exc})")
            else:
                if not compiled.search(value):
                    messages.append(f"{value!r} does not match {pattern}")
    if isinstance(value, dict):
        required = spec.get("required")
        if isinstance(required, list):
            for key in required:
                if key not in value:
                    messages.append(f"missing required property {key!r}")
        properties = spec.get("properties") if isinstance(spec.get("properties"), dict) else {}
        pattern_properties = (
            spec.get("patternProperties")
            if isinstance(spec.get("patternProperties"), dict)
            else {}
        )
        additional = spec.get("additionalProperties", None)
        for key, item in value.items():
            matched = False
            if key in properties:
                matched = True
                messages.extend(_value_messages(properties[key], item))
            for pattern, sub in pattern_properties.items():
                try:
                    matches = re.search(pattern, key)
                except re.error as exc:
                    messages.append(f"invalid patternProperties regex {pattern!r} ({exc})")
                    continue
                if matches:
                    matched = True
                    messages.extend(_value_messages(sub, item))
            if not matched:
                if additional is False:
                    messages.append(f"unexpected property {key!r}")
                elif isinstance(additional, dict):
                    messages.extend(_value_messages(additional, item))
            if "propertyNames" in spec:
                for message in _value_messages(spec["propertyNames"], key):
                    messages.append(f"property name {key!r}: {message}")
        min_properties = spec.get("minProperties")
        if isinstance(min_properties, int) and len(value) < min_properties:
            messages.append(f"must have at least {min_properties} property/properties")
    for sub in spec.get("allOf", []) if isinstance(spec.get("allOf"), list) else []:
        messages.extend(_value_messages(sub, value))
    if isinstance(spec.get("anyOf"), list) and spec["anyOf"]:
        branches = [_value_messages(sub, value) for sub in spec["anyOf"]]
        if all(branch for branch in branches):
            messages.append(
                "does not satisfy any allowed form "
                f"({branches[0][0] if branches[0] else 'no match'})"
            )
    if isinstance(spec.get("oneOf"), list) and spec["oneOf"]:
        branches = [_value_messages(sub, value) for sub in spec["oneOf"]]
        matches = sum(1 for branch in branches if not branch)
        if matches != 1:
            messages.append(
                f"must satisfy exactly one allowed form (matched {matches})"
            )
    if "not" in spec and isinstance(spec["not"], dict):
        if not _value_messages(spec["not"], value):
            messages.append("matches a forbidden form")
    return messages


def _validate_value(spec: dict, value, where: str, errors: list[str]) -> None:
    for message in _value_messages(spec, value):
        errors.append(f"{where}: {message}")


def _load_json(path: Path, rel: str, errors: list[str]) -> dict:
    try:
        data = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"{rel}: cannot load ({exc})")
        return {}
    if not isinstance(data, dict):
        errors.append(f"{rel}: must be a JSON object")
        return {}
    return data


def _load_contract_schema(
    root: Path, rel: str, where: str, errors: list[str]
) -> dict:
    path = root / rel
    if not path.is_file():
        errors.append(f"{rel}: missing vendored canonical schema")
        return {}
    document = _load_json(path, rel, errors)
    return _deref(document, root, rel, where, errors)


def _check_palette_roles(
    schema: dict, root: Path, errors: list[str], notes: list[str]
) -> list[str]:
    palette = schema.get("palette")
    if not isinstance(palette, dict):
        errors.append(f"{SCHEMA}: missing the `palette` role declaration")
        return []
    roles = palette.get("roles")
    if not isinstance(roles, list) or not all(isinstance(r, str) for r in roles):
        errors.append(f"{SCHEMA}: `palette.roles` must be a list of role names")
        return []
    if palette.get("role_count") != len(roles):
        errors.append(
            f"{SCHEMA}: palette.role_count {palette.get('role_count')!r} != {len(roles)} roles"
        )
    if len(set(roles)) != len(roles):
        errors.append(f"{SCHEMA}: palette roles must be unique")
    if len(roles) != 51:
        errors.append(f"{SCHEMA}: palette roles must be 51 (50 Material + on_backdrop)")

    vocabulary_path = root / VOCABULARY
    if not vocabulary_path.is_file():
        notes.append(
            f"{VOCABULARY} is absent; skipped the role-list equality check "
            f"(palette.v1 still enforced from {SCHEMA})"
        )
        return roles
    try:
        vocabulary = json.loads(vocabulary_path.read_text())
    except json.JSONDecodeError as exc:
        errors.append(f"{VOCABULARY}: invalid JSON ({exc})")
        return roles
    source_roles = vocabulary.get("roles")
    if not isinstance(source_roles, list):
        errors.append(f"{VOCABULARY}: missing `roles`")
        return roles
    missing = sorted(set(source_roles) - set(roles))
    extra = sorted(set(roles) - set(source_roles))
    if missing or extra:
        errors.append(
            f"{SCHEMA}: palette roles disagree with {VOCABULARY}; "
            f"missing={missing} extra={extra}"
        )
    else:
        notes.append(f"palette roles == {VOCABULARY} ({len(roles)} roles)")
    return roles


def _read_pin(root: Path, errors: list[str]) -> tuple[dict[str, str], dict[str, str]]:
    path = root / PIN
    if not path.is_file():
        errors.append(f"{PIN}: missing; a vendored canonical set must be pinned")
        return {}, {}
    metadata: dict[str, str] = {}
    hashes: dict[str, str] = {}
    for lineno, line in enumerate(path.read_text().splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        match = PIN_HASH.match(line)
        if match:
            digest, name = match.groups()
            if name in hashes:
                errors.append(f"{PIN}:{lineno}: duplicate sha256 entry for {name}")
            hashes[name] = digest
            continue
        if "=" in line:
            key, value = line.split("=", 1)
            metadata[key.strip()] = value.strip()
            continue
        errors.append(f"{PIN}:{lineno}: unrecognised line {line!r}")
    return metadata, hashes


def _check_canonical(schema: dict, root: Path, errors: list[str]) -> None:
    canonical = schema.get("canonical")
    if not isinstance(canonical, dict):
        errors.append(f"{SCHEMA}: missing the `canonical` pointer")
        return
    if canonical.get("repository") != "contracts":
        errors.append(f"{SCHEMA}: canonical.repository must be 'contracts'")
    paths = canonical.get("paths")
    if not isinstance(paths, list) or set(paths) != CANONICAL_PATHS:
        errors.append(
            f"{SCHEMA}: canonical.paths must be exactly {sorted(CANONICAL_PATHS)}"
        )
    vendored = canonical.get("vendored")
    tag = canonical.get("tag")
    if vendored is not True:
        errors.append(
            f"{SCHEMA}: canonical.vendored must be true; this class requires the "
            f"pinned byte copies under skins/contracts/"
        )
    if not isinstance(tag, str) or not tag:
        errors.append(f"{SCHEMA}: canonical.tag must pin the vendored contracts tag")
    vendored_paths = canonical.get("vendored_paths")
    expected_vendored = set(VENDORED.values())
    if not isinstance(vendored_paths, list) or set(vendored_paths) != expected_vendored:
        errors.append(
            f"{SCHEMA}: canonical.vendored_paths must be exactly "
            f"{sorted(expected_vendored)}"
        )
    delegates = canonical.get("delegates")
    if not isinstance(delegates, dict) or delegates != DELEGATES:
        errors.append(f"{SCHEMA}: canonical.delegates must be exactly {DELEGATES}")
    legacy = canonical.get("legacy")
    if not isinstance(legacy, dict) or set(legacy.get("frozen_v1", [])) != LEGACY:
        errors.append(
            f"{SCHEMA}: canonical.legacy.frozen_v1 must name the three vendored "
            f"v1 skin schemas"
        )
    resolved_document = canonical.get("resolved_document")
    if not isinstance(resolved_document, dict):
        errors.append(
            f"{SCHEMA}: canonical.resolved_document must name the vendored "
            f"resolved tokens.json schema"
        )
    else:
        if resolved_document.get("path") != VENDORED["appearance-json"]:
            errors.append(
                f"{SCHEMA}: canonical.resolved_document.path must be "
                f"{VENDORED['appearance-json']!r}"
            )
        if not isinstance(resolved_document.get("note"), str) or not resolved_document[
            "note"
        ].strip():
            errors.append(
                f"{SCHEMA}: canonical.resolved_document.note must describe the "
                f"runtime-emitted tokens.json"
            )
    if canonical.get("pin") != PIN:
        errors.append(f"{SCHEMA}: canonical.pin must be {PIN!r}")

    for rel in paths if isinstance(paths, list) else []:
        if not isinstance(rel, str):
            errors.append(f"{SCHEMA}: canonical.paths entries must be strings")
            continue
        if (root / rel).exists():
            errors.append(
                f"{SCHEMA}: canonical path {rel!r} exists in this repo but is not "
                f"declared as vendored; do not silently mirror a contracts path"
            )

    metadata, expected_hashes = _read_pin(root, errors)
    pin_tag = metadata.get("contracts")
    if pin_tag != tag:
        errors.append(
            f"{PIN}: contracts={pin_tag!r} disagrees with canonical.tag {tag!r}"
        )
    source_commit = metadata.get("source-commit", "")
    if not SOURCE_COMMIT.match(source_commit):
        errors.append(
            f"{PIN}: source-commit must be the 40-hex contracts commit the "
            f"vendored bytes came from, got {source_commit!r}"
        )
    if not expected_hashes:
        errors.append(f"{PIN}: no sha256 entries")
    for name, rel in VENDORED_FILES.items():
        path = root / rel
        if not path.is_file():
            errors.append(f"{rel}: missing vendored canonical schema")
            continue
        try:
            json.loads(path.read_text())
        except json.JSONDecodeError as exc:
            errors.append(f"{rel}: invalid JSON ({exc})")
            continue
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        recorded = expected_hashes.get(name)
        if recorded is None:
            errors.append(f"{PIN}: missing sha256 entry for {name}")
        elif recorded != actual:
            errors.append(f"{rel}: sha256 {actual} does not match {PIN} ({recorded})")
    extras = sorted(set(expected_hashes) - set(VENDORED_FILES))
    if extras:
        errors.append(f"{PIN}: unexpected sha256 entries {extras}")


def _check_forbidden_text(
    text: str, rel: str, errors: list[str], patterns: dict[str, re.Pattern[str]]
) -> None:
    for lineno, line in enumerate(text.splitlines(), start=1):
        for label, pattern in patterns.items():
            if pattern.search(line):
                errors.append(f"{rel}:{lineno}: {label} is forbidden -- {line.strip()!r}")


def _check_role_names(
    value: str, rel: str, where: str, roles: set[str], errors: list[str]
) -> None:
    for role in ROLE_REFERENCE.findall(value):
        if role not in roles:
            errors.append(
                f"{rel}: {where} names role {role!r}, which is not in palette.v1 "
                f"(no aliases, no carrier indices)"
            )


def _walk_strings(value, prefix: str = ""):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _walk_strings(item, f"{prefix}.{key}" if prefix else key)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _walk_strings(item, f"{prefix}[{index}]")
    elif isinstance(value, str):
        yield prefix, value


def _validate_manifest(
    path: Path,
    root: Path,
    manifest_schema: dict,
    roles: set[str],
    patterns: dict[str, re.Pattern[str]],
    errors: list[str],
) -> dict:
    rel = _rel(path, root)
    try:
        text = path.read_text()
    except OSError as exc:
        errors.append(f"{rel}: cannot read ({exc})")
        return {}
    _check_forbidden_text(text, rel, errors, patterns)
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        errors.append(f"{rel}: invalid TOML ({exc})")
        return {}
    if not isinstance(data, dict):
        errors.append(f"{rel}: manifest must be a TOML table")
        return {}

    for key in data:
        if key in FORBIDDEN_TOP_KEYS:
            errors.append(
                f"{rel}: unknown top-level key {key!r} "
                f"(structure/variant keys are forbidden by the frozen spec)"
            )
    if data.get("schemaVersion") != 2:
        errors.append(
            f"{rel}: schemaVersion must be 2 (the manifest envelope is schema_major 2), "
            f"got {data.get('schemaVersion')!r}"
        )
    if data.get("name") != path.stem:
        errors.append(
            f"{rel}: name {data.get('name')!r} must equal the file stem {path.stem!r}"
        )
    _validate_value(manifest_schema, data, rel, errors)
    for where, value in _walk_strings(data):
        _check_role_names(value, rel, where, roles, errors)
    return data


def _resolve_manifest(
    manifest: dict, mode: str, host: dict[str, object] | None = None
) -> dict:
    """Resolve base groups, the selected mode override, then the host policy.

    Precedence is `mode override > host > skin fallback`: a group replaced by
    the selected `mode.<mode>` branch keeps the override value; otherwise an
    inherited panel/card/control/cell path takes the supplied host value; a
    path not in `inherit`, or a missing host value under `fallback = "skin"`,
    keeps the skin value. `fallback = "error"` fails closed when an inherited
    value is missing.
    """
    base = manifest.get("groups", {})
    overrides = manifest.get("mode", {}).get(mode, {})
    resolved: dict = {"version": 2}
    for group in GROUPS:
        if isinstance(overrides, dict) and group in overrides:
            resolved[group] = copy.deepcopy(overrides[group])
        else:
            resolved[group] = copy.deepcopy(base.get(group))

    policy = manifest.get("host")
    if isinstance(policy, dict) and host is not None:
        inherited = policy.get("inherit") if isinstance(policy.get("inherit"), list) else []
        fallback = policy.get("fallback", "skin")
        for path in inherited:
            if path not in HOST_INHERITABLE:
                continue
            group, role, token = path.split(".")
            if isinstance(overrides, dict) and group in overrides:
                continue
            supplied = host.get(path)
            if supplied is None:
                if fallback == "error":
                    raise ValueError(
                        f"{manifest.get('name')!r}: host value {path!r} is required "
                        f"by fallback = \"error\""
                    )
                continue
            target_group = resolved.get(group)
            if not isinstance(target_group, dict):
                continue
            target_role = target_group.get(role)
            if not isinstance(target_role, dict):
                continue
            target_role[token] = supplied
    return resolved


def _leaves(value, prefix: str = ""):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _leaves(item, f"{prefix}.{key}" if prefix else key)
    else:
        yield prefix, value


def _flatten(path: str) -> str:
    return "SKIN_" + re.sub(r"[^A-Za-z0-9]+", "_", path).upper()


def _css_number(value: int | float) -> str:
    if isinstance(value, int):
        return str(value)
    return str(int(value)) if float(value).is_integer() else repr(float(value))


def _css_token_value(path: str, value) -> str:
    """Render a resolved token value in its CSS position.

    Lengths render as `<n>px`; letter-spacing as `<n>em`; font-weight is
    unitless; paints/fonts/strings render verbatim.
    """
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, (int, float)):
        number = _css_number(value)
        if path.endswith("letter-spacing"):
            return f"{number}em"
        if path.endswith("font-weight"):
            return number
        if path.endswith(("border-width", "radius", "padding", "font-size")) or path.startswith(
            "type.size-"
        ):
            return f"{number}px"
        return number
    return str(value)


def _is_paint_token(path: str) -> bool:
    """Whether a v2 token is paint (and therefore format-sensitive)."""
    group, _, leaf = path.partition(".")
    if group == "surface":
        return leaf.rsplit(".", 1)[-1] in {
            "bg",
            "border",
            "shadow",
            "blur",
            "hover-bg",
        }
    if group == "state":
        return leaf.rsplit(".", 1)[-1] in {"fill", "ink", "ring"}
    return group == "ink"


def _rasi_token_value(path: str, value) -> str:
    """Render a resolved token for rasi: solid hyphenated palette roles only."""
    text = _css_token_value(path, value)
    if not isinstance(value, str) or not _is_paint_token(path):
        return text
    text = re.sub(r"alpha\(\s*(@[a-z0-9_]+)\s*,[^)]*\)", r"\1", text)
    if "color-mix(" in text:
        raise ValueError(f"{path}: color-mix() cannot be represented in rasi")
    text = re.sub(
        r"@([a-z0-9_]+)",
        lambda match: "@" + match.group(1).replace("_", "-"),
        text,
    )
    if "#" in text:
        raise ValueError(f"{path}: literal hex paint is invalid in rasi")
    return text


#: CSS-wide families are not font names; non-portable system keywords cannot be
#: passed to kitty. Both are dropped by the conf font-family rule.
CONF_FONT_KEYWORDS = {
    "inherit",
    "initial",
    "unset",
    "revert",
    "revert-layer",
    "system-ui",
    "ui-sans-serif",
    "ui-monospace",
    "ui-serif",
}


def _round_half_up(value, places: int = 2) -> Decimal:
    """Round a number half away from zero (CSS/kitty rule), not banker's."""
    quantum = Decimal(1).scaleb(-places)
    return Decimal(str(value)).quantize(quantum, rounding=ROUND_HALF_UP)


def _bare_decimal(value: Decimal) -> str:
    """Render a decimal with trailing zeros stripped and no exponent."""
    text = format(value.normalize(), "f")
    return "0" if text in ("", "-0") else text


def _conf_font_family(value) -> str:
    """First usable CSS family per docs/113 §7.4; `monospace` if none remains."""
    for part in str(value).split(","):
        name = re.sub(r"\\(.)", r"\1", part.strip())
        if len(name) >= 2 and name[0] == name[-1] and name[0] in {"\"", "'"}:
            name = name[1:-1]
        name = name.strip()
        if not name or name.lower() in CONF_FONT_KEYWORDS:
            continue
        return name
    return "monospace"


def _conf_token_value(path: str, value) -> str:
    """Render a resolved token for kitty: bare points, family and opacity only.

    Lengths use the CSS reference pixel (1 px = 0.75 pt), round half up to two
    decimals and apply the documented presentation clamps. Opacity is already
    a [0,1] contract number and renders as a bare decimal. Paint is not
    representable without a literal colour, so it fails closed.
    """
    if _is_paint_token(path):
        raise ValueError(f"{path}: paint is not representable in conf")
    if path.endswith(".opacity"):
        return _bare_decimal(_round_half_up(value, 3))
    if path == "type.font-family":
        return _conf_font_family(value)
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, (int, float)):
        if path.endswith("font-weight"):
            return _css_number(value)
        if path.endswith("letter-spacing"):
            return _css_number(value)
        if path.endswith(("border-width", "radius", "padding", "font-size")) or path.startswith(
            "type.size-"
        ):
            points = _round_half_up(Decimal(str(value)) * Decimal("0.75"), 2)
            if path.startswith("type.size-") or path.endswith("font-size"):
                points = max(Decimal("6"), min(Decimal("36"), points))
            elif path.endswith("padding"):
                points = max(Decimal("0"), min(Decimal("32"), points))
            return _bare_decimal(points)
        return _css_number(value)
    return str(value)


def _format_token_value(path: str, value, template_format: str) -> str:
    if template_format == CSS_FORMAT:
        return _css_token_value(path, value)
    if template_format == "rasi":
        return _rasi_token_value(path, value)
    if template_format == "conf":
        return _conf_token_value(path, value)
    # theme is reserved. If a template ever names it, paint is unrepresentable
    # without a literal hex colour.
    if _is_paint_token(path):
        raise ValueError(f"{path}: paint is not representable in {template_format}")
    return _css_token_value(path, value)


def _css_paths(resolved: dict) -> dict[str, str]:
    """Flattened placeholder -> token path for every non-layout CSS token."""
    result: dict[str, str] = {}
    for group in CSS_GROUPS:
        for path, _value in _leaves(resolved.get(group, {}), group):
            result[_flatten(path)] = path
    return result


def _layout_placeholders(resolved: dict) -> set[str]:
    return {_flatten(path) for path, _value in _leaves(resolved.get("layout", {}), "layout")}


def expand_template(template: str, resolved: dict, template_format: str = CSS_FORMAT) -> str:
    """Expand flattened v2 placeholders using the resolved token values."""
    by_path = {
        _flatten(path): (path, value)
        for group in CSS_GROUPS
        for path, value in _leaves(resolved.get(group, {}), group)
    }

    def replace(match: re.Match[str]) -> str:
        name = match.group(1).strip()
        item = by_path.get(name)
        if item is None:
            return match.group(0)
        path, value = item
        return _format_token_value(path, value, template_format)

    return PLACEHOLDER.sub(replace, template)


def _strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    return re.sub(r"(?m)^\s*//.*$", "", text)


def _strip_conf_comments(text: str) -> str:
    """Kitty comments are `#`; strip them before the conf dialect laws."""
    return re.sub(r"(?m)^\s*#.*$", "", text)


def _selectors(text: str) -> list[str]:
    """Return normalized selectors from a CSS sheet (comments removed)."""
    stripped = _strip_comments(text)
    stripped = PLACEHOLDER.sub("TOKEN", stripped)
    stripped = re.sub(r"(?m)^\s*@define-color[^;]*;\s*$", "", stripped)
    result: list[str] = []
    for match in re.finditer(r"([^{}]+)\{", stripped):
        for selector in match.group(1).split(","):
            normalized = re.sub(r"\s+", " ", selector.strip())
            if normalized:
                result.append(normalized)
    return result


def _check_rendered_text(
    text: str,
    rel: str,
    template_format: str,
    consumer: str,
    roles: set[str],
    patterns: dict[str, re.Pattern[str]],
    errors: list[str],
) -> None:
    """Scan the rendered bytes, not the template, for format-specific laws."""
    _check_forbidden_text(text, rel, errors, patterns)
    code = _strip_comments(text)
    if template_format == "rasi":
        if RASI_ALPHA.search(code):
            errors.append(f"{rel}: rendered rasi contains alpha(), which rofi cannot parse")
        if RASI_UNDERSCORE_ROLE.search(code):
            errors.append(
                f"{rel}: rendered rasi contains an underscore role name; "
                f"rofi requires hyphenated palette variables"
            )
        hyphenated = {role.replace("_", "-") for role in roles}
        for role in RASI_ROLE.findall(code):
            if role not in hyphenated:
                errors.append(
                    f"{rel}: rendered rasi names @{role}, which is not a "
                    f"hyphenated palette.v1 role"
                )
    if template_format == "conf":
        conf_code = _strip_conf_comments(code)
        if CONF_SUFFIX.search(conf_code):
            errors.append(
                f"{rel}: rendered conf contains a px/pt suffix; kitty lengths "
                f"must be bare point numbers"
            )
        if ROLE_REFERENCE.search(conf_code):
            errors.append(
                f"{rel}: rendered conf names a palette role; kitty colours stay "
                f"in colors.kitty"
            )
    if template_format == CSS_FORMAT and consumer in GTK_TARGETS:
        if consumer == "gtk3":
            for label, pattern in GTK3_FORBIDDEN:
                if pattern.search(code):
                    errors.append(f"{rel}: {label} is not valid in the GTK3 dialect")
        defined = set(DEFINE_COLOR.findall(code))
        for role in ROLE_REFERENCE.findall(code):
            if role not in roles and role not in defined:
                errors.append(
                    f"{rel}: rendered GTK sheet names @{role}, which is neither "
                    f"a palette.v1 role nor a local @define-color alias"
                )
        for selector in _selectors(text):
            if selector not in GTK_SELECTORS:
                errors.append(
                    f"{rel}: selector {selector!r} is outside the conservative "
                    f"GTK allowlist {sorted(GTK_SELECTORS)}"
                )
        for lineno, line in enumerate(text.splitlines(), start=1):
            if GTK_LAYOUT_PROPERTY.match(line):
                errors.append(
                    f"{rel}:{lineno}: layout/size property is not skin paint -- "
                    f"{line.strip()!r}"
                )


def _check_expansion(
    root: Path,
    templates: list[tuple[Path, str, str, str]],
    resolved_docs: list[tuple[str, str, dict]],
    roles: set[str],
    patterns: dict[str, re.Pattern[str]],
    errors: list[str],
    notes: list[str],
    used_paths: set[str],
) -> None:
    """Expand every template for every manifest × mode and enforce the unit rule."""
    for path, family, template_format, consumer in templates:
        rel = _rel(path, root)
        text = path.read_text()
        placeholders = {raw.strip() for raw in PLACEHOLDER.findall(text)}
        for manifest_name, mode, resolved in resolved_docs:
            try:
                expanded = expand_template(text, resolved, template_format)
            except ValueError as exc:
                errors.append(
                    f"{rel}: cannot render {manifest_name!r} mode={mode}: {exc}"
                )
                continue
            leftovers = sorted(set(PLACEHOLDER.findall(expanded)))
            if leftovers:
                errors.append(
                    f"{rel}: unexpanded placeholder(s) {leftovers} after "
                    f"rendering {manifest_name!r} mode={mode}"
                )
            _check_rendered_text(
                expanded, rel, template_format, consumer, roles, patterns, errors
            )
            by_path = {
                _flatten(path_name): (path_name, value)
                for group in CSS_GROUPS
                for path_name, value in _leaves(resolved.get(group, {}), group)
            }
            for name in placeholders:
                item = by_path.get(name)
                if item is None:
                    continue
                token_path, value = item
                expected = _format_token_value(token_path, value, template_format)
                if expected not in expanded:
                    errors.append(
                        f"{rel}: {token_path} did not render as {expected!r} "
                        f"for {manifest_name!r} mode={mode}"
                    )
                used_paths.add(token_path)
        notes.append(
            f"{rel}: {family}={consumer} format={template_format} expanded for "
            f"{','.join(f'{name}:{mode}' for name, mode, _ in resolved_docs)}"
        )
    notes.append(
        f"expanded {len(resolved_docs)} manifest×mode document(s) through "
        f"{len(templates)} template(s) with the per-format unit rule "
        f"(CSS/rasi length -> <n>px, letter-spacing -> <n>em, font-weight "
        f"unitless; rasi paint -> solid hyphenated roles; conf lengths -> bare "
        f"pt via 0.75 px->pt, opacity -> bare [0,1] decimal)"
    )


def _neutralize_css(text: str) -> str:
    """Blank comments and unwrap placeholders without moving a single newline.

    The boundary report is `file:line`, so the scan text must keep the source's
    line structure. Comments become spaces (newlines survive) and
    `{{SKIN_*}}` becomes its bare name, which is what BOUNDARY_TOKEN_VALUE
    recognises and what the error message can show without the CSS braces
    breaking the rule parser.
    """

    def blank(match: re.Match[str]) -> str:
        return re.sub(r"[^\n]", " ", match.group(0))

    neutral = re.sub(r"/\*.*?\*/", blank, text, flags=re.DOTALL)
    neutral = re.sub(r"(?m)^\s*//[^\n]*$", blank, neutral)
    return PLACEHOLDER.sub(lambda m: m.group(1).strip(), neutral)


def skin_boundary_violations(text: str) -> list[tuple[str, int, str]]:
    """Return `(category, line, detail)` for every skin-boundary violation."""
    neutral = _neutralize_css(text)
    violations: list[tuple[str, int, str]] = []
    for rule in re.finditer(r"([^{}]+)\{([^{}]*)\}", neutral):
        start = rule.start(1)
        line = neutral.count("\n", 0, start) + 1
        selectors = [item.strip() for item in rule.group(1).split(",") if item.strip()]
        for selector in selectors:
            if BOUNDARY_STRUCTURE_SELECTOR.search(selector):
                violations.append(
                    (
                        "structural selector",
                        line,
                        f"{selector!r} reaches into the widget tree; the app "
                        f"owns structure, the skin names the surface itself",
                    )
                )
                continue
            subject = re.sub(r"::?[a-zA-Z-]+(?:\([^)]*\))?", "", selector)
            # A focus/focus-visible ring is declared state, not a component: the
            # skin owns `state.focus.ring`, and an app control cannot read the
            # token itself. The selector must still be a simple compound (the
            # structural check above already rejected every combinator).
            if re.search(r":focus(?:-visible)?$", selector):
                continue
            if BOUNDARY_SEMANTIC_SIGNAL.search(subject):
                violations.append(
                    (
                        "semantic signal dot",
                        line,
                        f"{selector!r} is app-owned: the app owns the dot and its "
                        f"behaviour, and uses one semantic green; the skin may "
                        f"supply only the colour role, never the node",
                    )
                )
                continue
            if BOUNDARY_COMPONENT_SELECTOR.search(subject):
                violations.append(
                    (
                        "component/content selector",
                        line,
                        f"{selector!r} is an app component/content node, not a "
                        f"declared surface role",
                    )
                )
        for declaration in rule.group(2).split(";"):
            declaration = declaration.strip()
            if not declaration:
                continue
            prop, _colon, value = declaration.partition(":")
            prop = prop.strip().lower()
            value = value.strip()
            detail = f"{', '.join(selectors)}: {declaration!r}"
            if prop in BOUNDARY_LAYOUT_PROPERTIES:
                violations.append(
                    (
                        "layout property",
                        line,
                        f"{detail} -- geometry is app-owned",
                    )
                )
            elif prop in BOUNDARY_STRUCTURAL_BORDERS:
                violations.append(
                    (
                        "structural border",
                        line,
                        f"{detail} -- a separator/divider is app structure, not "
                        f"a surface role border",
                    )
                )
            elif prop in BOUNDARY_COMPONENT_TYPE:
                if BOUNDARY_TOKEN_VALUE.fullmatch(value) is None:
                    violations.append(
                        (
                            "component type",
                            line,
                            f"{detail} -- component sizes/weights are app-owned; "
                            f"use a SKIN_TYPE_* token or leave it to the app",
                        )
                    )
            elif prop in BOUNDARY_COMPONENT_CONTENT:
                violations.append(
                    (
                        "component content",
                        line,
                        f"{detail} -- casing/text treatment is component content",
                    )
                )
            elif prop == "padding":
                if BOUNDARY_TOKEN_VALUE.fullmatch(value) is None:
                    violations.append(
                        (
                            "component padding",
                            line,
                            f"{detail} -- role padding must be exactly one "
                            f"SKIN_SURFACE_*_PADDING token; literal/asymmetric "
                            f"padding is app layout",
                        )
                    )
    return violations


def _check_skin_boundary(text: str, rel: str, errors: list[str]) -> int:
    violations = skin_boundary_violations(text)
    for category, line, detail in violations:
        errors.append(f"{rel}:{line}: skin boundary ({category}): {detail}")
    return len(violations)


def _check_template(
    path: Path,
    root: Path,
    legal_placeholders: dict[str, str],
    layout_placeholders: set[str],
    roles: set[str],
    patterns: dict[str, re.Pattern[str]],
    template_format: str,
    consumer: str,
    errors: list[str],
    notes: list[str],
) -> set[str]:
    rel = _rel(path, root)
    try:
        text = path.read_text()
    except OSError as exc:
        errors.append(f"{rel}: cannot read ({exc})")
        return set()
    _check_forbidden_text(text, rel, errors, patterns)
    code = PLACEHOLDER.sub("TOKEN", _strip_comments(text))
    if template_format == "rasi":
        if RASI_ALPHA.search(code):
            errors.append(f"{rel}: rasi template must not contain alpha()")
        if RASI_UNDERSCORE_ROLE.search(code):
            errors.append(
                f"{rel}: rasi template must use hyphenated role names, not underscores"
            )
    if template_format == "conf":
        if CONF_SUFFIX.search(_strip_conf_comments(code)):
            errors.append(
                f"{rel}: conf template must not append a px/pt suffix; the conf "
                f"renderer emits bare point numbers"
            )
    if template_format == CSS_FORMAT and consumer in GTK_TARGETS:
        if consumer == "gtk3":
            for label, pattern in GTK3_FORBIDDEN:
                if pattern.search(code):
                    errors.append(f"{rel}: {label} is forbidden in the GTK3 dialect")
        for selector in _selectors(text):
            if selector not in GTK_SELECTORS:
                errors.append(
                    f"{rel}: selector {selector!r} is outside the conservative "
                    f"GTK allowlist {sorted(GTK_SELECTORS)}"
                )
        for lineno, line in enumerate(text.splitlines(), start=1):
            if GTK_LAYOUT_PROPERTY.match(line):
                errors.append(
                    f"{rel}:{lineno}: layout/size property is not skin paint -- "
                    f"{line.strip()!r}"
                )

    if template_format == CSS_FORMAT and consumer not in GTK_TARGETS:
        if consumer in BOUNDARY_TARGETS:
            _check_skin_boundary(text, rel, errors)
        else:
            notes.append(
                f"{rel}: skin boundary measured (enforced targets: "
                f"{','.join(BOUNDARY_TARGETS)}): "
                f"{len(skin_boundary_violations(text))} violation(s)"
            )

    used: set[str] = set()
    for lineno, line in enumerate(text.splitlines(), start=1):
        for raw in PLACEHOLDER.findall(line):
            name = raw.strip()
            if not SKIN_PLACEHOLDER.match(name):
                errors.append(
                    f"{rel}:{lineno}: placeholder {{{{ {name} }}}} is not a SKIN_* token"
                )
                continue
            used.add(name)
            if name in layout_placeholders:
                errors.append(
                    f"{rel}:{lineno}: {name} is a layout token; templates MUST NOT "
                    f"expand layout.<app> into CSS"
                )
                continue
            if name not in legal_placeholders:
                errors.append(
                    f"{rel}:{lineno}: {name} is not a token in the v2 appearance "
                    f"model (expected one of {sorted(legal_placeholders)})"
                )

    defined = set(DEFINE_COLOR.findall(code))
    for role in ROLE_REFERENCE.findall(code):
        if role in defined:
            continue
        if role not in roles:
            errors.append(
                f"{rel}: names role {role!r}, which is not in palette.v1 "
                f"(no aliases, no carrier indices)"
            )

    unused = sorted(set(legal_placeholders) - used)
    if unused:
        notes.append(
            f"{rel}: {len(unused)} declared token(s) not used by this template: {unused}"
        )
    return used


def _leaf(document: dict, path: str):
    node = document
    for part in path.split("."):
        node = node[part]
    return node


def _check_host_resolution(
    manifest: dict,
    mode: str,
    resolved: dict,
    host_resolved: dict,
    errors: list[str],
    stats: dict,
) -> None:
    """Prove a supplied host value lands only on the inherited rectangle paths.

    A manifest with no `[host]` policy is immune: feeding the probe values must
    leave its resolved document byte-for-byte equal. A manifest with a policy
    changes exactly the paths the selected mode does not override, and each of
    those paths equals the supplied value (the `fallback = "skin"` branch is
    covered by the base resolution).
    """
    name = str(manifest.get("name"))
    policy = manifest.get("host")
    if not isinstance(policy, dict):
        if host_resolved != resolved:
            errors.append(
                f"{name} ({mode}): host values changed a manifest with no [host] "
                f"policy; `{name}` must stay explicit"
            )
        return

    stats["host_resolutions"] += 1
    inherited = policy.get("inherit") if isinstance(policy.get("inherit"), list) else []
    overrides = manifest.get("mode", {}).get(mode, {})
    expected: set[str] = set()
    for path in inherited:
        if path not in HOST_PROBE:
            continue
        group = path.split(".")[0]
        if isinstance(overrides, dict) and group in overrides:
            continue
        expected.add(path)
        try:
            actual = _leaf(host_resolved, path)
        except (KeyError, TypeError):
            errors.append(f"{name} ({mode}): resolved document lost {path!r}")
            continue
        if actual != HOST_PROBE[path]:
            errors.append(
                f"{name} ({mode}): inherited {path} resolved to {actual!r}, "
                f"expected host value {HOST_PROBE[path]!r}"
            )

    base_leaves = dict(_leaves(resolved))
    host_leaves = dict(_leaves(host_resolved))
    changed = {
        path for path, value in base_leaves.items() if host_leaves.get(path) != value
    }
    unexpected = sorted(changed - expected)
    missing = sorted(expected - changed)
    if unexpected:
        errors.append(
            f"{name} ({mode}): host policy changed non-inherited token(s) "
            f"{unexpected}; only {sorted(HOST_INHERITABLE)} may follow the host"
        )
    if missing:
        errors.append(
            f"{name} ({mode}): host policy did not apply inherited token(s) "
            f"{missing}"
        )


def _check_css_token_paths(
    schema: dict, resolved_docs: list[tuple[str, str, dict]], errors: list[str]
) -> None:
    frozen = schema.get("frozen") if isinstance(schema.get("frozen"), dict) else {}
    declared = frozen.get("css_token_paths")
    if not isinstance(declared, list) or not all(isinstance(item, str) for item in declared):
        errors.append(f"{SCHEMA}: frozen.css_token_paths must be a list of token paths")
        return
    derived: set[str] = set()
    for _name, _mode, resolved in resolved_docs:
        derived.update(_css_paths(resolved).values())
    if set(declared) != derived:
        errors.append(
            f"{SCHEMA}: frozen.css_token_paths disagree with the resolved v2 "
            f"vocabulary; missing={sorted(derived - set(declared))} "
            f"extra={sorted(set(declared) - derived)}"
        )


def validate(root: Path) -> tuple[list[str], list[str], dict]:
    """Validate the skins class; return (errors, notes, stats)."""
    errors: list[str] = []
    notes: list[str] = []
    stats: dict = {
        "manifests": 0,
        "templates": 0,
        "targets": [],
        "artifacts": [],
        "tokens": 0,
        "roles": 0,
        "expansions": 0,
        "host_resolutions": 0,
        "host_manifests": [],
    }

    schema_path = root / SCHEMA
    if not schema_path.is_file():
        return ([f"{SCHEMA}: missing at {schema_path}"], notes, stats)
    try:
        schema = json.loads(schema_path.read_text())
    except json.JSONDecodeError as exc:
        return ([f"{SCHEMA}: invalid JSON ({exc})"], notes, stats)
    if not isinstance(schema, dict):
        return ([f"{SCHEMA}: must be a JSON object"], notes, stats)
    if schema.get("schema_major") != 2:
        errors.append(f"{SCHEMA}: schema_major must be 2, got {schema.get('schema_major')!r}")

    _check_canonical(schema, root, errors)
    roles = _check_palette_roles(schema, root, errors, notes)
    roles_set = set(roles)
    stats["roles"] = len(roles)

    manifest_schema = _load_contract_schema(
        root, VENDORED["appearance-manifest"], "appearance manifest", errors
    )
    resolved_schema = _load_contract_schema(
        root, VENDORED["appearance-json"], "appearance tokens", errors
    )
    _load_contract_schema(
        root, VENDORED["appearance-artifact"], "appearance artifact", errors
    )

    frozen = schema.get("frozen") if isinstance(schema.get("frozen"), dict) else {}
    manifest_format = frozen.get("manifest_format")
    if manifest_format != "toml":
        errors.append(f"{SCHEMA}: only the TOML manifest format is supported")

    patterns: dict[str, re.Pattern[str]] = dict(HARD_FORBIDDEN)
    declared_patterns = frozen.get("forbidden_patterns", [])
    if not isinstance(declared_patterns, list) or not all(
        isinstance(p, str) for p in declared_patterns
    ):
        errors.append(f"{SCHEMA}: frozen.forbidden_patterns must be a list of regex strings")
        declared_patterns = []
    for pattern in declared_patterns:
        compiled = _compile(pattern, f"{SCHEMA}: frozen.forbidden_patterns", errors)
        if compiled is not None:
            patterns[f"pattern {pattern!r}"] = compiled

    manifests_dir = root / MANIFESTS_DIR
    required = set(frozen.get("required_files", [])) if isinstance(frozen, dict) else set()
    found: list[Path] = []
    manifest_data: list[dict] = []
    if not manifests_dir.is_dir():
        errors.append(f"{MANIFESTS_DIR}/: missing")
    else:
        found = sorted(manifests_dir.glob("*.toml"))
        found_stems = {p.stem for p in found}
        missing = sorted(required - found_stems)
        extra = sorted(found_stems - required)
        if missing:
            errors.append(f"{MANIFESTS_DIR}/: missing required manifest(s) {missing}")
        if extra:
            errors.append(
                f"{MANIFESTS_DIR}/: unexpected manifest(s) {extra}; the frozen set is "
                f"{sorted(required)}"
            )
        for path in found:
            data = _validate_manifest(
                path, root, manifest_schema, roles_set, patterns, errors
            )
            manifest_data.append(data)
            stats["manifests"] += 1

    resolved_docs: list[tuple[str, str, dict]] = []
    for manifest in manifest_data:
        name = str(manifest.get("name"))
        if isinstance(manifest.get("host"), dict):
            stats["host_manifests"].append(name)
        for mode in MODES:
            resolved = _resolve_manifest(manifest, mode)
            _validate_value(
                resolved_schema, resolved, f"{name} ({mode} tokens.json)", errors
            )
            host_resolved = _resolve_manifest(manifest, mode, HOST_PROBE)
            _validate_value(
                resolved_schema,
                host_resolved,
                f"{name} ({mode} tokens.json + host)",
                errors,
            )
            _check_host_resolution(
                manifest, mode, resolved, host_resolved, errors, stats
            )
            resolved_docs.append((name, mode, resolved))
    stats["host_manifests"] = sorted(stats["host_manifests"])
    if stats["host_manifests"]:
        notes.append(
            "host policy resolved for "
            f"{','.join(stats['host_manifests'])} with probe "
            f"window-radius={HOST_PROBE['surface.window.radius']} "
            f"window-border-width={HOST_PROBE['surface.window.border-width']} "
            f"panel-radius={HOST_PROBE['surface.panel.radius']} "
            f"border-width={HOST_PROBE['surface.panel.border-width']} "
            f"card-radius={HOST_PROBE['surface.card.radius']} "
            f"control-radius={HOST_PROBE['surface.control.radius']} "
            f"cell-radius={HOST_PROBE['surface.cell.radius']}; "
            "manifests without [host] stayed explicit"
        )
    stats["expansions"] = len(resolved_docs)
    if resolved_docs:
        _check_css_token_paths(schema, resolved_docs, errors)
        stats["tokens"] = len(_css_paths(resolved_docs[0][2]))

    legal_placeholders: dict[str, str] = {}
    layout_placeholders: set[str] = set()
    for _name, _mode, resolved in resolved_docs:
        legal_placeholders.update(_css_paths(resolved))
        layout_placeholders.update(_layout_placeholders(resolved))

    templates_dir = root / TEMPLATES_DIR
    templates: list[tuple[Path, str, str, str]] = []
    if not templates_dir.is_dir():
        errors.append(f"{TEMPLATES_DIR}/: missing")
    else:
        for path in sorted(p for p in templates_dir.iterdir() if p.is_file()):
            rel = _rel(path, root)
            if TEMPLATE_NAME.match(path.name):
                consumer = path.name[: -len(TEMPLATE_SUFFIX)]
                templates.append((path, "targets", CSS_FORMAT, consumer))
                stats["targets"].append(consumer)
                continue
            artifact = ARTIFACT_TEMPLATE_NAME.match(path.name)
            if artifact:
                consumer, template_format = artifact.groups()
                templates.append((path, "artifacts", template_format, consumer))
                stats["artifacts"].append(f"{consumer}:{template_format}")
                continue
            errors.append(
                f"{rel}: template name {path.name!r} matches no known suffix "
                f"({TEMPLATE_SUFFIX!r}, {sorted(ARTIFACT_SUFFIXES)}); template "
                f"discovery is fail-closed"
            )
        stats["targets"] = sorted(set(stats["targets"]))
        stats["artifacts"] = sorted(set(stats["artifacts"]))
        if not templates:
            errors.append(
                f"{TEMPLATES_DIR}/: no template named <configDir>{TEMPLATE_SUFFIX} "
                f"or <consumer>.<format>.j2"
            )

    # The APP CSS target inventory is the composition's (its app list derives
    # one `<configDir>.gtk.css.j2` per app), so this class must not carry it.
    # It declares only the fixed NON-APP targets it ships itself, as data.
    declared_non_app = frozen.get("non_app_targets")
    if (
        not isinstance(declared_non_app, list)
        or not declared_non_app
        or not all(isinstance(item, str) for item in declared_non_app)
        or not all(
            TEMPLATE_NAME.match(f"{item}{TEMPLATE_SUFFIX}")
            for item in declared_non_app
        )
        or len(set(declared_non_app)) != len(declared_non_app)
    ):
        errors.append(
            f"{SCHEMA}: frozen.non_app_targets must be a non-empty list of "
            f"unique <configDir> names matching {TEMPLATE_NAME.pattern}"
        )
    else:
        declared = set(declared_non_app)
        found = set(stats["targets"])
        missing = sorted(declared - found)
        if missing:
            errors.append(
                f"{TEMPLATES_DIR}/: missing declared non-app target(s) "
                f"{missing}; {SCHEMA} frozen.non_app_targets names "
                f"{sorted(declared)}"
            )
        notes.append(f"non-app targets: {','.join(sorted(declared))}")
        # App targets are whatever else the corpus ships; they are validated as
        # templates, not against a list owned here.
        notes.append(
            "app targets (inventory owned by the consumer's app list): "
            + (",".join(sorted(found - declared)) or "-")
        )

    declared_artifacts = frozen.get("required_artifacts")
    if (
        not isinstance(declared_artifacts, list)
        or not declared_artifacts
        or not all(
            isinstance(item, dict)
            and set(item) == {"consumer", "format"}
            and isinstance(item.get("consumer"), str)
            and isinstance(item.get("format"), str)
            and item["format"] in ARTIFACT_SUFFIXES.values()
            for item in declared_artifacts
        )
    ):
        errors.append(
            f"{SCHEMA}: frozen.required_artifacts must be a non-empty list of "
            f"{{consumer, format}} objects with format in "
            f"{sorted(set(ARTIFACT_SUFFIXES.values()))}"
        )
    else:
        required = {
            f"{item['consumer']}:{item['format']}" for item in declared_artifacts
        }
        found = set(stats["artifacts"])
        missing = sorted(required - found)
        extra = sorted(found - required)
        if missing:
            errors.append(
                f"{TEMPLATES_DIR}/: missing required artifact(s) {missing}; the "
                f"frozen artifact set is {sorted(required)}"
            )
        if extra:
            errors.append(
                f"{TEMPLATES_DIR}/: unregistered artifact(s) {extra}; add them "
                f"to {SCHEMA} frozen.required_artifacts"
            )
        notes.append(f"required artifacts: {','.join(sorted(required))}")

    used_paths: set[str] = set()
    for path, _family, template_format, consumer in templates:
        _check_template(
            path,
            root,
            legal_placeholders,
            layout_placeholders,
            roles_set,
            patterns,
            template_format,
            consumer,
            errors,
            notes,
        )
        stats["templates"] += 1
    if templates and resolved_docs:
        _check_expansion(
            root,
            templates,
            resolved_docs,
            roles_set,
            patterns,
            errors,
            notes,
            used_paths,
        )

    unused = sorted(set(legal_placeholders.values()) - used_paths)
    if unused:
        notes.append(
            f"{len(unused)} v2 CSS token(s) are not used by any template: {unused}"
        )
    for group in ("state", "type", "ink"):
        expected = {
            path
            for path in legal_placeholders.values()
            if path.startswith(group + ".")
        }
        if expected and not (expected & used_paths):
            errors.append(f"{SCHEMA}: the template set uses no {group} token")
    return errors, notes, stats


def main() -> int:
    parser = argparse.ArgumentParser(description="validate the skins class")
    parser.add_argument("--root", default=None, help="repo root (default: parent of scripts/)")
    args = parser.parse_args()
    root = Path(args.root) if args.root else Path(__file__).resolve().parent.parent

    errors, notes, stats = validate(root)
    targets = ",".join(stats["targets"]) or "-"
    artifacts = ",".join(stats["artifacts"]) or "-"
    print(
        f"validate-skins: root={root} manifests={stats['manifests']} "
        f"templates={stats['templates']} targets={targets} "
        f"artifacts={artifacts} "
        f"tokens={stats['tokens']} roles={stats['roles']} "
        f"modes={len(MODES)} expansions={stats['expansions']} "
        f"host={','.join(stats['host_manifests']) or '-'}"
    )
    for note in notes:
        print(f"validate-skins: note: {note}")
    if errors:
        print(f"validate-skins: FAIL -- {len(errors)} violation(s):")
        for error in errors:
            print(f"  - {error}")
        return 1
    print(
        "validate-skins: PASS -- vendored v0.14.0 hashes, v2 manifests, host "
        "policy, mode resolution, tokens.json schema, flattened placeholder "
        "coverage, role vocabulary, per-format unit rule and format-specific "
        "GTK3/GTK4/rasi/conf laws agree"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

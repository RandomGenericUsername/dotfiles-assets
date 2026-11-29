#!/usr/bin/env python3
"""verify-surface-styles -- byte-faithfulness for the bluetooth surface-style split.

WHAT IT PROVES (REQ-150, acceptance 4):

  1. NOTHING MOVED. Every variant that existed at `--base` and still exists under
     the same (group, name) renders to the SAME BYTES. The style axis was added to
     `bluetooth`, not applied: `state`/`style`/`surface_styles` are resolution
     data, so the renderer's output cannot change.

  2. THE BADGE IS THE PANEL'S ART. The two new rows of the `bluetooth` category
     (`bluetooth-on-badge`, `bluetooth-off-badge`) render BYTE-IDENTICALLY to the
     `settings-panel` rows they are the panel-side twin of (`bluetooth`,
     `bluetooth-off`) -- at the base ref AND at head. If the badge set ever drifts
     from the panel (a different template, a different pin), this fails.

HOW IT RENDERS: with the PINNED renderer, `icon-templates-renderer` (itr), through
its own `PlaceholderSubstitutionService` + `MappingResolutionService` -- the same
code path a consumer uses, not a re-implementation:

  PYTHONPATH=~/Development/dotfiles/icon-templates-renderer/src \
    python3 tickets/req-150-bluetooth-surface-styles/verify-surface-styles.py --base v1.0.0

The role scheme is deterministic and INJECTIVE (role -> #sha256(role)[:6]) so a
role swap cannot hide behind two role names that happen to resolve to the same
hex on today's palette.

Exit 0 = every compared row is byte-identical. Exit 1 = drift.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import MappingProxyType

try:
    from icon_templates_renderer.domain.models import ColorScheme
    from icon_templates_renderer.domain.services import (
        MappingResolutionService,
        PlaceholderSubstitutionService,
    )
except ImportError as exc:  # pragma: no cover - evidence script
    sys.exit(
        "cannot import the pinned renderer (icon-templates-renderer); run with "
        "PYTHONPATH pointing at its src/ (see the module docstring): " + str(exc)
    )

REPO = Path(__file__).resolve().parents[2]
TEMPLATES = "icons/templates"
MANIFEST = "icons/mappings/icons.yaml"
DEFAULTS = "icons/mappings/defaults.yaml"

# The badge rows of the `bluetooth` category and the panel rows they twin.
# (head group, head variant) -> (settings-panel variant at base and at head)
BADGE_TWINS = {
    ("bluetooth", "bluetooth-on-badge"): "bluetooth",
    ("bluetooth", "bluetooth-off-badge"): "bluetooth-off",
}


def load_yaml_module():
    path = REPO / "scripts/validate-icons.py"
    spec = importlib.util.spec_from_file_location("validate_icons", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def git_show(ref: str, path: str) -> str:
    return subprocess.run(
        ["git", "-C", str(REPO), "show", f"{ref}:{path}"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def scheme_for(roles: set[str]) -> ColorScheme:
    values = {role: "#" + hashlib.sha256(role.encode()).hexdigest()[:6] for role in roles}
    assert len(set(values.values())) == len(values), "role scheme collision"
    return ColorScheme(values=MappingProxyType(values))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="v1.0.0", help="git ref of the pre-REQ-150 tree")
    args = ap.parse_args()

    yaml_mod = load_yaml_module()
    base_manifest = yaml_mod.parse_yaml_subset(
        git_show(args.base, MANIFEST), f"{args.base}:{MANIFEST}"
    )
    base_defaults = yaml_mod.parse_yaml_subset(
        git_show(args.base, DEFAULTS), f"{args.base}:{DEFAULTS}"
    )["defaults"]
    head_manifest = yaml_mod.parse_yaml_subset((REPO / MANIFEST).read_text(), MANIFEST)
    head_defaults = yaml_mod.parse_yaml_subset((REPO / DEFAULTS).read_text(), DEFAULTS)[
        "defaults"
    ]

    roles = set(json.loads((REPO / "icons/mappings/vocabulary.json").read_text())["roles"])
    scheme = scheme_for(roles)

    mapping_merge = MappingResolutionService()
    substitution = PlaceholderSubstitutionService()

    def render(manifest, defaults, group, variant, template_text) -> str:
        merged = mapping_merge.merge(
            defaults,
            (manifest[group] or {}).get("color_mappings") or {},
            (variant or {}).get("color_mappings") or {},
        )
        return substitution.substitute(template_text, scheme, False, merged)

    def base_template(manifest, group: str, variant: dict) -> str:
        template_dir = manifest[group].get("template_dir", ".")
        rel = (
            f"{TEMPLATES}/{template_dir}/{variant['template']}"
            if template_dir != "."
            else f"{TEMPLATES}/{variant['template']}"
        )
        return git_show(args.base, rel)

    def head_template(manifest, group: str, variant: dict) -> str:
        template_dir = manifest[group].get("template_dir", ".")
        return (REPO / TEMPLATES / template_dir / variant["template"]).read_text()

    base_rows = {
        (group, variant["name"]): variant
        for group, entry in base_manifest.items()
        for variant in entry.get("variants", [])
    }
    head_rows = {
        (group, variant["name"]): variant
        for group, entry in head_manifest.items()
        for variant in entry.get("variants", [])
    }
    new_rows = sorted(set(head_rows) - set(base_rows))
    gone_rows = sorted(set(base_rows) - set(head_rows))

    failures: list[str] = []
    surviving = sorted(set(base_rows) & set(head_rows))
    for group, name in surviving:
        before = render(
            base_manifest,
            base_defaults,
            group,
            base_rows[(group, name)],
            base_template(base_manifest, group, base_rows[(group, name)]),
        )
        after = render(
            head_manifest,
            head_defaults,
            group,
            head_rows[(group, name)],
            head_template(head_manifest, group, head_rows[(group, name)]),
        )
        if before != after:
            failures.append(f"{group}/{name}: rendered bytes differ from {args.base}")

    twins_ok = 0
    for (group, name), panel_name in sorted(BADGE_TWINS.items()):
        if (group, name) not in head_rows:
            failures.append(f"{group}/{name}: badge row missing at head")
            continue
        if ("settings-panel", panel_name) not in head_rows:
            failures.append(f"settings-panel/{panel_name}: panel twin missing at head")
            continue
        badge = render(
            head_manifest,
            head_defaults,
            group,
            head_rows[(group, name)],
            head_template(head_manifest, group, head_rows[(group, name)]),
        )
        panel_now = render(
            head_manifest,
            head_defaults,
            "settings-panel",
            head_rows[("settings-panel", panel_name)],
            head_template(
                head_manifest, "settings-panel", head_rows[("settings-panel", panel_name)]
            ),
        )
        panel_base = render(
            base_manifest,
            base_defaults,
            "settings-panel",
            base_rows[("settings-panel", panel_name)],
            base_template(
                base_manifest, "settings-panel", base_rows[("settings-panel", panel_name)]
            ),
        )
        if badge != panel_now:
            failures.append(
                f"{group}/{name}: not byte-identical to settings-panel/{panel_name} at head"
            )
        if badge != panel_base:
            failures.append(
                f"{group}/{name}: not byte-identical to settings-panel/{panel_name} "
                f"at {args.base}"
            )
        if badge == panel_now == panel_base:
            twins_ok += 1

    print(
        f"verify-surface-styles: base={args.base} surviving={len(surviving)} rows, "
        f"new={len(new_rows)} rows ({', '.join(f'{g}/{n}' for g, n in new_rows)}), "
        f"retired={len(gone_rows)}"
    )
    print(
        f"verify-surface-styles: badge twins verified byte-identical: "
        f"{twins_ok}/{len(BADGE_TWINS)}"
    )
    if gone_rows:
        failures.append(f"rows disappeared: {gone_rows}")
    if failures:
        print(f"verify-surface-styles: FAIL -- {len(failures)} drift(s):")
        for failure in failures:
            print(f"  - {failure}")
        return 1
    print(
        "verify-surface-styles: PASS -- every surviving row renders the same bytes "
        "as at the base ref and both badge rows are the panel's own drawing"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

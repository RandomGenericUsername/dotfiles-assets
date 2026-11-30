#!/usr/bin/env python3
"""Expand the restored skins sheets with the gate's expander and prove the fix.

    python3 tickets/bug-004-skins-v0230-rule-loss/verify-render.py \
        --compare-generation ~/.local/state/dotfiles/generations/<old>

Without --compare-generation it prints the terminal-host radius counts and
asserts the previous generation's set (36/5/1). With it, every per-app sheet's
skin section is compared to that generation; only `ags-wallpaper-selector` may
differ, and only by its intentional surface.overlay/in-page settings change.

The expander, manifest loader and host resolution are the ones `make
validate-skins` runs; this is a reviewer probe, not a second implementation.
"""

from __future__ import annotations

import argparse
import difflib
import importlib.util
import sys
import tomllib
from pathlib import Path

TARGETS = (
    "ags",
    "ags-btop-studio",
    "ags-capture",
    "ags-clipboard",
    "ags-icme",
    "ags-notifications",
    "ags-wallpaper-selector",
    "gtk3",
    "gtk4",
    "wlogout",
)
# The host generation's terminal-host tokens: Hyprland supplied 0 rectangle
# radii and a 1px border, the skin supplied everything else.
HOST = {
    "surface.window.radius": 0,
    "surface.window.border-width": 1,
    "surface.panel.radius": 0,
    "surface.panel.border-width": 1,
    "surface.card.radius": 0,
    "surface.control.radius": 0,
    "surface.cell.radius": 0,
}
SKIN_MARKER = "/* appearance: skin */\n"


def load_expander(root: Path):
    spec = importlib.util.spec_from_file_location(
        "verify_skins", root / "scripts" / "validate-skins.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["verify_skins"] = module
    spec.loader.exec_module(module)
    return module


def expand(root: Path, vs, template: str, manifest: str = "terminal-host") -> str:
    data = tomllib.loads((root / "skins" / "manifests" / f"{manifest}.toml").read_text())
    tokens = vs._resolve_manifest(data, "dark", HOST)
    return vs.expand_template((root / "skins" / "templates" / template).read_text(), tokens)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=None)
    parser.add_argument("--compare-generation", default=None)
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else Path(__file__).resolve().parents[2]
    vs = load_expander(root)

    ags = expand(root, vs, "ags.gtk.css.j2")
    counts = {
        "0px": ags.count("border-radius: 0px;"),
        "2px": ags.count("border-radius: 2px;"),
        "8px": ags.count("border-radius: 8px;"),
    }
    print(f"terminal-host ags.gtk.css.j2: {counts}")
    assert counts == {"0px": 36, "2px": 5, "8px": 1}, counts

    if args.compare_generation:
        generation = Path(args.compare_generation).expanduser()
        for target in TARGETS:
            old = (generation / "appearance" / f"{target}.css").read_text()
            old = old.split(SKIN_MARKER, 1)[1]
            new = expand(root, vs, f"{target}.gtk.css.j2")
            if old == new:
                print(f"{target}: IDENTICAL")
                continue
            allowed = target == "ags-wallpaper-selector"
            print(f"{target}: DIFF{' (allowed: overlay + settings)' if allowed else ''}")
            for line in difflib.unified_diff(
                old.splitlines(), new.splitlines(), "old", "new", lineterm=""
            ):
                print(line)
            assert allowed, f"{target} drifted from the previous generation"
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

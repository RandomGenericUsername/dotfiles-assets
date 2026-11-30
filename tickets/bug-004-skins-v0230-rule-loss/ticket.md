---
id: bug-004
title: "v1.2.0 lost the v0.22.3–v0.22.6 skins rules (Wi-Fi, Bluetooth, clipboard, look-frame)"
kind: bug
status: done
lane: direct
severity: high
links:
  openspec: none
  bmad: none
worktree: .worktrees/req-152/
branch: ticket/req-152-skins-regression-restore
repro: "git diff v0.22.2..v0.23.0 --stat -- skins/ && git show v0.23.0:skins/templates/ags.gtk.css.j2 | grep -c 'Wi-Fi popover'"
observed: "The v0.23.0 lineage was cut at v0.22.2, so the REQ-007 Wi-Fi, REQ-009 Bluetooth and REQ-042 clipboard paint and the REL-041 .ws-look-frame rule never reached v0.23.0/v1.2.0; the host sheet lost 13 `border-radius: 0px` declarations."
expected: "v1.2.1 expands the same rectangle declaration set as the last good v0.22.6 generation (36 `border-radius: 0px`, 5 `border-radius: 2px`, 1 `border-radius: 8px` for terminal-host) plus the optional surface.overlay rules."
---

# v1.2.0 lost the v0.22.3–v0.22.6 skins rules

After the composition adopted `v1.2.0`, the desktop lost its terminal-host
skin geometry: components fell back to GTK's default rounded corners although
the skin declares radius 0. The regression is in the corpus, not in
`desired.json`, the manifests or the palette.

## Repro

```sh
git diff v0.22.2..v0.23.0 --stat -- skins/
git show v0.23.0:skins/templates/ags.gtk.css.j2 | grep -c 'Wi-Fi popover'
```

## Observed

- `v0.23.0` is reachable from `v0.22.2` (`80e9a95`), not from `v0.22.6`
  (`e25238c`); `git merge-base --is-ancestor v0.22.6 v1.2.0` exits 1.
- `v0.23.0:skins/templates/ags.gtk.css.j2` has 0 `Wi-Fi popover` blocks and
  ends at the tray rule; it is byte-identical to `v0.22.2`.
- The previous host generation (`01cbe6f…/appearance/ags.css`) has 36
  `border-radius: 0px`; the v1.2.0 generation (`4d12688…/appearance/ags.css`)
  has 23 — exactly the 13 rules in the removed Wi-Fi/Bluetooth blocks. The
  single missing `border-radius: 2px` is `.bt-badge`.
- `ags-clipboard.gtk.css.j2` at `v1.2.0` is the pre-REQ-042 `v0.22.2` sheet;
  `ags-wallpaper-selector.gtk.css.j2` lost `.ws-look-frame` (REL-041).

## Expected

The expanded sheets restore the lost rules while keeping the additive
`surface.overlay` role and the v2 schema. The expanded `terminal-host`
`ags.css` is byte-identical to the previous generation's skin section (the
palette prefix changes independently), and the clipboard sheet is byte-identical
too. The wallpaper sheet keeps its REQ-005 overlay control bar and restores
`.ws-look-frame`.

## Fix notes

The `surface.overlay` rework commit (`391fd9e`, tag `v0.23.0`) was written on a
branch cut before `v0.22.3`–`v0.22.6`; tagging that branch dropped six commits
(`02f6371`, `7ac2b49`, `0848b27`, `f6b9a0b`, `d2f4a50`, `18d5f1c`). `v1.0.0`–
`v1.2.0` inherited the loss.

Restored in `v1.2.1`:

- `skins/templates/ags.gtk.css.j2`: the REQ-007 Wi-Fi popover and REQ-009
  Bluetooth popover blocks (restored byte-for-byte from `v0.22.6`).
- `skins/templates/ags-clipboard.gtk.css.j2`: the REQ-042 `surface.panel`
  clipboard paint (restored byte-for-byte from `v0.22.6`).
- `skins/templates/ags-wallpaper-selector.gtk.css.j2`: `.ws-look-frame` uses
  `surface.control.radius` again, keeping the v0.23.0 overlay control bar and
  the in-page settings panel.
- `scripts/validate-skins.py`: `ags-clipboard` is back in `BOUNDARY_TARGETS`,
  with its `test_skin_boundary.py` and `test_skins.py` fixtures restored.
- Regression tests: `test_ags_expands_the_terminal_host_rectangle_set` pins the
  36/5/1 radius set and the popover selectors;
  `test_wallpaper_selector_look_frame_uses_control_radius` pins REL-041;
  the REQ-042 clipboard tests pin panel/card/control/pill geometry.

## Evidence

```text
$ python3 tickets/bug-004-skins-v0230-rule-loss/verify-render.py \
    --compare-generation ~/.local/state/dotfiles/generations/01cbe6f0…
terminal-host ags.gtk.css.j2: {'0px': 36, '2px': 5, '8px': 1}
ags: IDENTICAL
ags-btop-studio: IDENTICAL
ags-capture: IDENTICAL
ags-clipboard: IDENTICAL
ags-icme: IDENTICAL
ags-notifications: IDENTICAL
ags-wallpaper-selector: DIFF (allowed: overlay + settings)
gtk3: IDENTICAL
gtk4: IDENTICAL
wlogout: IDENTICAL
```

The `ags-wallpaper-selector` diff is only the intentional REQ-005
`surface.overlay` comment/control bar and the in-page settings background
(`surface.panel.bg`); `.ws-look-frame` is restored, so its radius set is
unchanged (11 × `0px`, 4 × `2px`).

## Acceptance

- [x] The lost `v0.22.3`–`v0.22.6` rules are restored on the `v1.2.0` line.
- [x] The optional `surface.overlay` role and contracts `v0.14.0` stay intact.
- [x] Expanded `terminal-host` `ags.css` matches the last good generation's
      36 `border-radius: 0px` set.
- [x] Regression tests bite on the `v1.2.0` bytes and pass on the fix.
- [x] `make gates` PASS (`validate-skins`, `validate-icons`, `hermetic`); the
      skins suite passes.
- [x] PATCH release `v1.2.1`; `v1.2.0` is never moved. Composition pins are
      reported, not edited.

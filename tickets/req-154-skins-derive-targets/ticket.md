---
id: req-154
title: "Stop owning the skin app-target inventory; declare only the non-app targets"
kind: requirement
status: done
lane: 2 — bounded correction
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-154/
branch: ticket/REQ-154-skins-derive
---

# Stop owning the skin app-target inventory; declare only the non-app targets

`skins/schema.json` `frozen.required_targets` is a hand-written list of the ten
CSS targets (seven AGS apps + `gtk3`/`gtk4`/`wlogout`). The same ten names are
hand-written in the engine's `verify` vars, so the corpus and the installer keep
two copies of an inventory the composition's `apps.yaml` already owns. Adding an
app (or renaming a `configDir`) fails deploy until both lists are edited by hand;
this program has already hit that twice.

## Requirement

1. `skins/schema.json` `frozen.required_targets` is deleted. The class declares
   only the fixed **non-app** CSS targets it ships itself as explicit data:
   `frozen.non_app_targets = [gtk3, gtk4, wlogout]`. No name-matching.
2. `scripts/validate-skins.py` stops comparing against a hand target list or a
   count. It validates the templates it actually has (family naming,
   placeholders, expansion, structure) and requires every declared non-app
   target to have a template. App targets are the composition's inventory; an
   extra app template is not an error here.
3. `frozen.required_artifacts` (rofi/rasi, kitty/conf) is class data, not the app
   inventory, and stays exact.
4. The fixtures prove the derivation: an eighth app target is accepted with no
   list edit; a missing declared non-app target still fails; a missing app
   target is not this class's failure.
5. Docs (`README.md`, `skins/README.md`, `catalog.yaml`, `Makefile`) describe the
   derived inventory instead of the frozen list.

## Acceptance

- [x] `grep -r required_targets skins scripts` is empty.
- [x] `make gates` green (EXIT=0; `validate-skins` PASS, `hermetic` PASS).
- [x] `make test-skins` green: `222 passed, 3 skipped, 1 deselected`; the
      deselected `test_parity.py::test_settings_net_height_matches_source_no_border`
      fails identically on `master` (it compares against the live sibling
      `ags-bar` checkout, which has drifted).
- [x] Annotated MINOR tag `v1.3.0` (`3b2749c`), `master` and tag pushed;
      consumer pins reported, not edited (composition assets pin `v1.3.0`).

## Release evidence

```text
make validate-skins -> EXIT=0
  note: non-app targets: gtk3,gtk4,wlogout
  note: app targets (inventory owned by the consumer's app list): ags,ags-btop-studio,ags-capture,ags-clipboard,ags-icme,ags-notifications,ags-wallpaper-selector
  PASS -- ... per-format unit rule and format-specific GTK3/GTK4/rasi/conf laws agree
make gates -> EXIT=0 (validate, validate-icons, validate-content, validate-templates,
  validate-configs, validate-desktop, validate-skins, lint, hermetic all PASS)
pytest skins/tests -> 222 passed, 3 skipped, 1 deselected
git tag -n1 v1.3.0 -> v1.3.0  dotfiles-assets v1.3.0: skins class stops owning the app-target inventory
```

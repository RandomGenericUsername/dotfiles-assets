---
id: req-150
title: "One bluetooth category: rune and badge styles, selected per surface"
kind: requirement
status: in-progress
lane: 2 — bounded implementation
links:
  openspec: add-icon-workbench (dotfiles-v3, capability icon-schema-v2)
  bmad: none
worktree: .worktrees/req-150/
branch: ticket/req-150-bluetooth-surface-styles
---

# One bluetooth category, several styles, chosen per surface

Owner-approved extension of the icons corpus after `v1.0.0` (`schema_major 2`).
The owner's sentence is the requirement:

> several icons under the same category, set either BT or BT badge in a
> particular part

## Why

The corpus already has the two Bluetooth drawings, but they live in **different
groups**: `bluetooth` (rune, `wallpaper` ink) in the bar, and `settings-panel`
(badge, `dark-glass` ink) in the panel. The style axis — which schema_major 2
introduced exactly for "one state vocabulary, several drawings" — is not what
carries the choice; the group name is. That makes the bar/panel pair look like
two unrelated categories to the workbench and to `ags-platform`'s
`(group, surface, key)` slot identity, and it means a panel cannot ask for the
rune or the bar for the badge without switching groups.

`network` is the pattern to copy: `styles: [default, bold, rounded]`, one state
vocabulary, a row per `state x style` cell, `bar_mappings.states` untouched.

What was missing from the contract is the last link: **which style a surface
uses**. `styles` says what exists; nothing said the bar takes `rune` and the
panel takes `badge`. That is the new optional per-group `surface_styles` map.

## Requirement

1. `icons/schema.json` (`schema_major` stays **2** — the field is additive, a
   consumer that does not know it keeps rendering exactly as today) declares an
   OPTIONAL per-group `surface_styles`: surface class -> declared style name.
   Validation: the group must declare `styles`; every key must be a surface the
   group serves (`serves`, which always contains `surface`); every value must
   be a declared style; the style a surface selects must be the style its rows
   actually render on; the group's own default `surface` resolves to the default
   style (`styles[0]`) so a bare render stays deterministic.
   Resolution semantics (stated in the contract, implemented by the consumer,
   not by this repo): `style = surface_styles[surface]` when present, else
   `styles[0]`; the row is then `(state, style)` — `bar_mappings.states` still
   resolves the state of the DEFAULT-style row and does not change.
2. `scripts/validate-icons.py` enforces every one of those rules and keeps every
   existing rule (schema_major 2, families, value space, surface-ink,
   `(state, style)` uniqueness, dead-pin, proposal coverage, XML).
3. Corpus: the `bluetooth` group holds **both** art sets as styles
   (`styles: [rune, badge]`) with a row for every state in every style:
   - `bluetooth-on`, `bluetooth-off` — the rune art, `style: rune`;
   - `bluetooth-on-badge`, `bluetooth-off-badge` — the REAL panel badge
     template (`settings-panel/bluetooth/default/icon.svg`) with the panel's
     real pins, `style: badge`, `surface: dark-glass`.
   `surface_styles: {wallpaper: rune, dark-glass: badge}` is today's behaviour,
   so **no rendered byte changes until the owner flips an entry**.
   `settings-panel` is untouched (its `bluetooth`/`bluetooth-off` rows keep
   their own ink and template).
4. Byte-faithfulness: every pre-existing row renders identically before and
   after, and the two new badge rows render byte-identically to the
   `settings-panel` rows they are the panel-side twin of. Harness committed
   under this ticket, using the pinned itr renderer.
5. Tests: validator cases for the field (valid, unknown surface, unknown style,
   group without `styles`, style/surface disagreement), plus corpus tests for
   the bluetooth grid.
6. `make gates` green; MINOR tag (additive: new variants + an additive optional
   field; `schema_major` does not move). Consumer pins reported, never edited.

## Acceptance

- [ ] `surface_styles` is in `icons/schema.json` as an optional group field with
      the four invalid cases named in the contract.
- [ ] `validate-icons` enforces it and proves it bites (negative run recorded).
- [ ] `bluetooth` declares `styles: [rune, badge]` + `surface_styles` with 4 rows
      (2 rune, 2 badge); `settings-panel` diff is empty.
- [ ] Render comparison: every surviving row byte-identical; the 2 badge rows
      byte-identical to `settings-panel/bluetooth{, -off}`.
- [ ] `make gates` PASS; `make hermetic` PASS.
- [ ] MINOR annotated tag on the close commit; pin values reported.

## Evidence

(filled at close: render comparison, negative fixtures, gate output, release)

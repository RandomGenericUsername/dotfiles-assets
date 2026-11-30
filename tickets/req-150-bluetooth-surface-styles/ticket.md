---
id: req-150
title: "One bluetooth category: rune and badge styles, selected per surface"
kind: requirement
status: done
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

- [x] `surface_styles` is in `icons/schema.json` as an optional group field with
      the four invalid cases named in the contract.
- [x] `validate-icons` enforces it and proves it bites (negative run recorded).
- [x] `bluetooth` declares `styles: [rune, badge]` + `surface_styles` with 4 rows
      (2 rune, 2 badge); `settings-panel` diff is empty.
- [x] Render comparison: every surviving row byte-identical; the 2 badge rows
      byte-identical to `settings-panel/bluetooth{, -off}`.
- [x] `make gates` PASS; `make hermetic` PASS.
- [x] MINOR annotated tag on the close commit; pin values reported.

## Rows, before and after

BEFORE (`v1.0.0`), `icons/mappings/icons.yaml:521-543` — two groups, no style
axis, no surface map:

```yaml
bluetooth:
  surface: wallpaper
  color_mappings: {COLOR_FOREGROUND: on_backdrop}
  variants:
    - {name: bluetooth-on,  template: status-bar/bluetooth/on/default/icon.svg,  output: bluetooth-on.svg}
    - {name: bluetooth-off, template: status-bar/bluetooth/off/default/icon.svg, output: bluetooth-off.svg}
  bar_mappings: {widget: bluetooth, icon_size: 24, states: {bluetooth-on: bluetooth-on, bluetooth-off: bluetooth-off}}

settings-panel:                       # the badge art, in a different category
  surface: dark-glass
  color_mappings: {COLOR_FOREGROUND: on_surface, ...}
  variants:
    - {name: bluetooth,    template: settings-panel/bluetooth/default/icon.svg, color_mappings: {COLOR_FOREGROUND: primary}}
    - {name: bluetooth-off, template: settings-panel/bluetooth/default/icon.svg}
```

AFTER — one category, two styles, a surface map (`icons/mappings/icons.yaml:511-578`):

```yaml
bluetooth:
  surface: wallpaper
  serves: [wallpaper, dark-glass]
  styles: [rune, badge]
  surface_styles:      # NEW optional field: which style a SURFACE renders
    wallpaper: rune
    dark-glass: badge
  color_mappings: {COLOR_FOREGROUND: on_backdrop}
  variants:
    - {name: bluetooth-on,        state: bluetooth-on,  style: rune,  template: status-bar/bluetooth/on/default/icon.svg,  output: bluetooth-on.svg}
    - {name: bluetooth-off,       state: bluetooth-off, style: rune,  template: status-bar/bluetooth/off/default/icon.svg, output: bluetooth-off.svg}
    - {name: bluetooth-on-badge,  state: bluetooth-on,  style: badge, surface: dark-glass,
       template: settings-panel/bluetooth/default/icon.svg, output: bluetooth-on-badge.svg,
       color_mappings: {COLOR_FOREGROUND: primary}}
    - {name: bluetooth-off-badge, state: bluetooth-off, style: badge, surface: dark-glass,
       template: settings-panel/bluetooth/default/icon.svg, output: bluetooth-off-badge.svg,
       color_mappings: {COLOR_FOREGROUND: on_surface}}
  bar_mappings: {widget: bluetooth, icon_size: 24, states: {bluetooth-on: bluetooth-on, bluetooth-off: bluetooth-off}}
```

`settings-panel` is byte-untouched: every hunk of
`git diff v1.0.0..HEAD --unified=0 -- icons/mappings/icons.yaml` falls inside the
`bluetooth` block (`@@ -513,4 +513,4 @@ settings:` is the preceding `settings`
group's closing context) and the diff adds or removes no group key at all
(`git diff v1.0.0..HEAD -- icons/mappings/icons.yaml | grep -E '^[-+][a-z-]+:$'`
→ no matches, exit 1). The badge rows point at the panel's template
instead of copying it (the same single-sourcing the corpus already uses for
`capture-tool/mic` and `settings-panel/settings`), so the two surfaces cannot
drift. The panel pins are explicit because the group pin is the bar's
`on_backdrop`; a badge row that restated it would fail the dead-pin rule.

## Evidence

### Render comparison (pinned itr, byte-level)

```text
$ PYTHONPATH=~/Development/dotfiles/icon-templates-renderer/src \
    python3 tickets/req-150-bluetooth-surface-styles/verify-surface-styles.py --base v1.0.0
verify-surface-styles: base=v1.0.0 surviving=130 rows, new=2 rows (bluetooth/bluetooth-off-badge, bluetooth/bluetooth-on-badge), retired=0
verify-surface-styles: badge twins verified byte-identical: 2/2
verify-surface-styles: PASS -- every surviving row renders the same bytes as at the base ref and both badge rows are the panel's own drawing
exit 0
```

130 of 130 pre-existing rows are byte-identical (not just geometry/paint: the
style axis is resolution data, so the renderer's input did not move), and the
two badge rows are byte-identical to `settings-panel/bluetooth` and
`settings-panel/bluetooth-off` both AT `v1.0.0` and at head — the panel keeps
rendering exactly what it rendered, whichever group a consumer names.

### Negative fixtures (the gate bites, 5 surface_styles cases + control)

```text
$ bash tickets/req-150-bluetooth-surface-styles/verify-negative.sh
PASS case 1 (surface_styles names an unserved surface): exit 1, ... `surface_styles['solid']` is not a surface the group serves ['wallpaper', 'dark-glass']
PASS case 2 (surface_styles names an undeclared style): exit 1, ... `surface_styles['wallpaper']` is 'flat'; it must be one of the declared styles ['rune', 'badge']
PASS case 3 (surface_styles on a group without styles): exit 1, ... battery: `surface_styles` is declared but the group has no `styles` axis
PASS case 4 (selected style sits on another surface): exit 1, ... selects style 'rune' on 'dark-glass', but rows of that style render on ['wallpaper']
PASS case 5 (default surface resolves to a non-default style): exit 1, ... is 'badge' but the group's default style is 'rune'
PASS case 6 (positive control): the live corpus still validates
verify-negative: PASS -- 5/5 surface_styles violations fail the gate by name, live corpus green
exit 0
```

### Corpus tests

```text
$ python3 - <<'PY' ... load icons/tests/test_icons.py, call every test_ function ...
PASS test_bluetooth_carries_rune_and_badge_as_styles_chosen_per_surface
PASS test_media_controls_carry_active_and_shape_states
PASS test_schema_major_2_retires_system_rows_and_collapses_ladders
PASS test_settings_gear_is_one_template_for_bar_and_panel
4/4 icon tests passed (pytest is not installed in this environment; the runner
calls the plain-assert functions directly)
```

### Gates

```text
$ make gates        # validate + validate-icons + content + templates + configs + desktop + skins + lint + hermetic
validate-catalog: PASS
validate-icons: ... groups=23 variants=132 svgs=106 defaults=4 roles=51 legacy_baseline=0
validate-icons: PASS -- ... styles/state are consistent, `surface_styles` agrees with the rows, ...
validate-content: PASS    validate-templates: PASS    validate-configs: PASS
validate-desktop: PASS    validate-skins: PASS
lint: compileall ... ok    lint: shellcheck -> clean
hermetic: PASS -- the corpus validates with no HOME, no XDG state and a foreign cwd
exit 0
```

The `validate-skins` "skin boundary measured" notes are pre-existing on
`master` (6 identical notes, none in this change's paths).

## Release

Rule followed (README, "Two version numbers, deliberately independent"):
**MINOR — additive only: a new icon group/variant, a new template, ...**. This
slice adds two variants (`bluetooth-on-badge`, `bluetooth-off-badge`) and one
OPTIONAL schema field; `schema_major` stays 2, no path moved, no template was
removed or retyped. So the tag is **v1.1.0** (base `v1.0.0`), annotated on the
close commit, after `make gates` exit 0. A published tag is never moved or
deleted.

## Consumer pin values this slice needs (reported, not edited)

Live values today (`dotfiles-v3/dotfiles/provisioning/`, read only):

| File | Key | Live | Needed |
| --- | --- | --- | --- |
| `assets.yaml` | `assets.tag` | `v1.0.0` | `v1.1.0` |
| `assets.yaml` | 4 checkout `source` paths (`content/wallpapers/wallpapers.tar.gz`, `icons/templates/`, `icons/mappings/`, `skins/`) | `/assets/v1.0.0/…` | `/assets/v1.1.0/…` |
| `program-tuple.yaml` | `dotfiles-assets` | `v1.0.0` | `v1.1.0` |

`program-tuple.yaml`'s `ags-platform: v1.2.0` and `contracts: v0.14.0` do not
move for this slice.

## Integration notes for the consumer chain (no other-repo edits here)

- **Field name:** `surface_styles`, on a group entry beside `styles`. Shape:
  mapping of surface class -> declared style name; optional; no `schema_major`
  bump.
- **Resolution semantics** (platform / runtime / icme must agree):
  1. `style = group.surface_styles.get(surface, group.styles[0])` when the group
     declares `styles`, else the implicit `default`;
  2. the row is the `(state, style)` cell — `bar_mappings.states` still resolves
     a state to the DEFAULT-style variant and never changes;
  3. the artifact stem stays `variant.output` (`<stem>@<surface>.svg` for a
     multi-surface group is the runtime's existing rule, unchanged);
  4. ink still derives from the surface contract; the badge rows carry explicit
     pins because their ink is the panel's, not the group's default-surface ink.
- **`ags-platform`:** `IconRef` resolution needs no new field; the `(group,
  surface, key)` chain already carries the surface. It must apply step 1 when it
  picks a style (today it picks the variant directly), so a `bluetooth` slot on
  `dark-glass` resolves to the badge and on `wallpaper` to the rune.
- **`dotfiles-runtime`:** the icons manifest producer copies group entries
  verbatim, so `surface_styles` survives if the producer's schema is permissive;
  if it validates keys explicitly, add `surface_styles` as optional.
- **`ags-icme`:** the workbench's style axis reads `styles`; the surface picker
  shows `surface_styles` (one dropdown per served surface) and writes the map.
  The badge/rune tiles already exist as rows, so a style click now swaps bytes
  within one category.
- **`ags-bar`:** no call-site change is needed for parity: `bluetooth` keeps the
  variant names `bluetooth-on`/`bluetooth-off` and the same state table, so the
  bar renders the rune exactly as before. Adopting per-surface choice is a
  platform-side resolution change (previous bullet), not a per-widget edit.

## v1.1.1 correction — the flip is legal

Owner-approved correction to the v1.1.0 contract. The owner's feature is "one
category holding several drawings; ANY served surface may choose ANY declared
style" (bar = badge, panel = rune). Two validator rules added in v1.1.0 blocked
exactly that, and the badge rows carried a row-level `surface: dark-glass` that
narrowed the style. `v1.1.0` stays published and is never moved.

### Relaxed rules

`surface_styles` validation now keeps ONLY (all other v1.1.0 rules intact):

1. the group declares `styles`;
2. the map is a non-empty mapping;
3. every key is a surface the group serves (`serves`);
4. every value is one of the group's declared `styles`.

Removed: "the style a surface selects must be the style whose rows sit on that
surface" and "the group's default surface must resolve to `styles[0]`". Any
declared style is selectable on any served surface.

`bluetooth-on-badge` / `bluetooth-off-badge` lost their `surface: dark-glass`
override and are served on every surface of the group. Their pins are unchanged
(`primary` on, `on_surface` off); row count stays 132.

### Validator

```text
$ python3 scripts/validate-icons.py
validate-icons: ... groups=23 variants=132 svgs=106 defaults=4 roles=51 legacy_baseline=0
validate-icons: PASS -- ... `surface_styles` names served surfaces and declared styles, ...
exit 0
```

### Negative fixtures + flip-positive (6 cases)

```text
$ bash tickets/req-150-bluetooth-surface-styles/verify-negative.sh
PASS case 1 (surface_styles names an unserved surface): exit 1, ... `surface_styles['solid']` is not a surface the group serves ['wallpaper', 'dark-glass']
PASS case 2 (surface_styles names an undeclared style): exit 1, ... `surface_styles['wallpaper']` is 'flat'; it must be one of the declared styles ['rune', 'badge']
PASS case 3 (surface_styles on a group without styles): exit 1, ... battery: `surface_styles` is declared but the group has no `styles` axis
PASS case 4 (surface_styles is an empty map): exit 1, ... `surface_styles` is empty -- omit the field when the group does not vary by surface
PASS case 5 (flipped surface_styles validates (wallpaper: badge, dark-glass: rune)): exit 0, validate-icons: PASS ...
PASS case 6 (positive control): the live corpus still validates
verify-negative: PASS -- 4/4 surface_styles violations fail the gate by name, the style flip validates, live corpus green
exit 0
```

### Render comparison

```text
$ PYTHONPATH=~/Development/dotfiles/icon-templates-renderer/src \
    python3 tickets/req-150-bluetooth-surface-styles/verify-surface-styles.py --base v1.0.0
verify-surface-styles: base=v1.0.0 surviving=130 rows, new=2 rows (bluetooth/bluetooth-off-badge, bluetooth/bluetooth-on-badge), retired=0
verify-surface-styles: badge twins verified byte-identical: 2/2
verify-surface-styles: PASS -- every surviving row renders the same bytes as at the base ref and both badge rows are the panel's own drawing
exit 0

$ ... verify-surface-styles.py --base v1.1.0
verify-surface-styles: base=v1.1.0 surviving=132 rows, new=0 rows (), retired=0
verify-surface-styles: badge twins verified byte-identical: 2/2
verify-surface-styles: PASS -- every surviving row renders the same bytes as at the base ref and both badge rows are the panel's own drawing
exit 0
```

The second run proves the correction itself moved no rendered byte relative to
`v1.1.0`; the first proves the 130 v1.0.0 rows still match and both badge rows
still equal the `settings-panel` twins.

### Gates

```text
$ make gates
validate-catalog: ... tag=v1.1.1 ... PASS
validate-icons: ... variants=132 ... PASS
validate-content: PASS   validate-templates: PASS   validate-configs: PASS
validate-desktop: PASS   validate-skins: PASS
lint: compileall ... ok   lint: shellcheck -> clean
hermetic: PASS -- the corpus validates with no HOME, no XDG state and a foreign cwd
exit 0
```

### Corpus tests

```text
$ python3 - <<'PY' ... call every test_ function in icons/tests/test_icons.py ...
PASS test_bluetooth_carries_rune_and_badge_as_styles_chosen_per_surface
PASS test_media_controls_carry_active_and_shape_states
PASS test_schema_major_2_retires_system_rows_and_collapses_ladders
PASS test_settings_gear_is_one_template_for_bar_and_panel
4/4 icon tests passed
exit 0
```

### Release

**PATCH** (corrective): paths unchanged (no file added/removed, no template
retyped), `schema_major` stays 2, row count stays 132, so the tag is **v1.1.1**
(base `v1.1.0`), annotated on the close commit. `v1.1.0` is not moved.

Consumer pins this correction needs (reported, not edited):

| File | Key | Live | Needed |
| --- | --- | --- | --- |
| `assets.yaml` | `assets.tag` | `v1.0.0` | `v1.1.1` |
| `assets.yaml` | 4 checkout `source` paths (`content/wallpapers/wallpapers.tar.gz`, `icons/templates/`, `icons/mappings/`, `skins/`) | `/assets/v1.0.0/…` | `/assets/v1.1.1/…` |
| `program-tuple.yaml` | `dotfiles-assets` | `v1.0.0` | `v1.1.1` |

Deviations: none.

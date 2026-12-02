# icons — family-shaped SVG corpus, one group map, one vocabulary, one taxonomy

This class holds the icon corpus. It is addressed by consumers as data; nothing here
is generated and nothing here names a deployment destination (spine AD-2/AD-6).

```text
templates/   111 SVGs, one row-owned file per mapping row, in 27 group directories
             (canonical: <group>/<state>/<style>/icon.svg; the rendered artwork)
mappings/    icons.yaml (the ONE group map) + defaults.yaml (the COLOR_* vocabulary)
             + categories.yaml (the display taxonomy) + vocabulary.json (the declared
             roles) + ROLE-MIGRATION.md (the role proposal)
schema.json  the contract: schema_major 2, token families, surfaces, styles,
             group -> color_mappings -> variants, template resolution
```

## One manifest, one vocabulary, one taxonomy

`mappings/` holds exactly three **mapping-level** files:

- `icons.yaml` — the group map: group name → `surface`/`serves`/`styles` →
  `color_mappings` → `variants`.
- `defaults.yaml` — the group-independent `COLOR_*` vocabulary. It is **not** a
  group map and it renders nothing.
- `categories.yaml` — the display taxonomy: `category -> [group]`. It is **not** a
  mapping and the consumer does not load it as one. Every group appears in exactly
  one category; `Legacy · unassigned` is the reviewed shelf for dead-but-kept art.

Two companions sit beside them and are not mappings: `vocabulary.json` declares the
roles a COLOR_* value may name (the 50 Material roles + `on_backdrop`) and
`ROLE-MIGRATION.md` is the reviewed group/variant → role proposal. A consumer loads
neither.

Per-group splitting is deliberately **not supported**. A consumer loads **one**
mapping file, so several group-map files are several sources of truth that drift by
construction. `make validate-icons` fails if any other `*.yaml` appears under
`mappings/`.

The six legacy per-concern files (`battery.yaml`, `email-client.yaml`,
`network.yaml`, `power-menu.yaml`, `wallpaper-selector.yaml`, `wlogout.yaml`) were
retired in `v0.2.0`. They duplicated groups owned by `icons.yaml`, and
`network.yaml` had drifted so far that it referenced 12 templates deleted when the
network group was reworked. Nothing loaded them: the ITR loader takes a single YAML
path, and the runtime and `sync-icons-manifest` read `icons.yaml` only.

## Token families (schema_major 2)

The only two families; the name carries the family and the value space follows:

| Token | Value |
| --- | --- |
| `{{COLOR_*}}` | a role declared in `vocabulary.json` |
| `{{OPACITY_*}}` | a numeric literal in `[0, 1]` (`1` = fully present, `0` = removed) |

Any other token name is invalid, and a value outside its family's value space (a
role as an opacity, a number as a colour, a literal `#rrggbb`) fails the gate.
`OPACITY_*` is a *render parameter*, never a state language of its own: adjacent bar
states differ by shape, and the level families dim strips that are always drawn.

Every token is satisfied by the merge, lowest priority first: `defaults.yaml` → the
group's `color_mappings` → the variant's `color_mappings`. Both families live in
that one map; the name disambiguates them. No defaults, filters or whitespace inside
a token. A rendered SVG is never committed here (spine AD-11).

## The surface owns the ink

`COLOR_FOREGROUND` / `COLOR_JOIN` are **never pinned** at group or variant level.
`defaults.yaml` declares `COLOR_FOREGROUND` so every template that draws a glyph can
name it, and the runtime substitutes the surface's role per render:
`wallpaper → on_backdrop`, `dark-glass`/`solid → on_surface`. The gate rejects a
group or variant ink pin (and any literal `#rrggbb` mapping value). Other `COLOR_*`
roles are the icon author's paint: badges, crosses, accents and self-painted
containers stay role-only.

`app-icons` is the one brand-art exception: its templates carry their own literal
paint so a recognisable app mark is not recoloured. It maps no role and its
`color_mappings` is empty.

## Surfaces, styles and rows

- `surface` (required per group) is the group's default layer: `wallpaper`,
  `dark-glass` or `solid`.
- `serves` (optional) lists every surface the group renders on, defaulting to
  `[surface]`. One row serves the bar and the dark-glass panel; the surface selects
  the ink at render time.
- `styles` (optional) declares a style axis (`[bare, badge]`, `[rune, badge]`,
  `[bare, filled]`, `[bare]`). A row is one `state x style` cell; every declared
  style must own at least one row; `bar_mappings.states` stays the fixed state →
  variant table, resolving to the default-style row.
- `surface_styles` (optional) is the surface → style resolution: which of the
  group's styles a **surface** renders, e.g. `{wallpaper: bare, dark-glass: badge}`.
  It is what lets ONE group carry several drawings — the bar's bare glyph and the
  panel's badge — instead of one group per drawing. Rules: legal only on a group
  that declares `styles`; the map is non-empty; every key is a surface the group
  serves; every value is a declared style; and the selected style must draw every
  state the bar table addresses. It is a render-time choice, so **any declared style
  may be selected on any served surface**. A surface the map does not mention
  resolves to `styles[0]`. The consumer resolves
  `style = surface_styles[surface] or styles[0]` and then looks up `(state, style)`.
- a variant row carries `name`, `state`, `style`, `template`, `output` and its own
  token map. Every row owns its template at the canonical path
  `<group>/<state>/<style>/icon.svg` (`style` is `default` when the group has no
  style axis); a drawing shared by several rows is materialized as byte-identical
  copies, not one path named twice. A variant pin that restates the value it already
  inherits is dead data and fails the gate — pins are reserved for genuine tints and
  params, never for ink.
- `output` is an explicit bare file-name stem. For a group serving more than one
  surface the runtime derives `<stem>@<surface>.svg`; that artifact-naming rule is a
  runtime concern, not a row here.

## The families (v1.5.0)

| Family | States | Styles | Serves | Notes |
| --- | --- | --- | --- | --- |
| `wifi` | `full`, `high`, `medium`, `low` | `bare`, `badge` | wallpaper, dark-glass | `surface_styles {wallpaper: bare, dark-glass: badge}`; every badge background is `surface_container_high`; the bar's `high` and the panel's old `good` unify on `high` |
| `ethernet` | `connected`, `no-internet`, `not-connected` | `bare` | wallpaper | its own family; the cross/warning roles stay author paint |
| `wifi-status` | `no-internet`, `not-connected` | `bare` | wallpaper | bar-only status glyphs |
| `wifi-radio` | `wifi`, `wifi-off` | `badge` | dark-glass | the panel's on/off round glyph; a badge-only family because there is no bare radio drawing |
| `bluetooth` | `bluetooth-on`, `bluetooth-off` | `rune`, `badge` | wallpaper, dark-glass | `surface_styles {wallpaper: rune, dark-glass: badge}`; the old `settings-panel/bluetooth*` rows are the badge style |
| `bluetooth-signal` | `full`, `good`, `medium`, `low` | `badge` | dark-glass | its own strength family; every badge background is `surface_container_high` |
| `media` | `shuffle`, `shuffle-active`, `repeat`, `repeat-once`, `repeat-off`, `previous`, `next`, `play`, `pause` | `bare`, `filled` | wallpaper, dark-glass | merged from `media-controls` + `media-transport` + `media-transport-panel`; the slot chooses the style, so there is no `surface_styles`; `play`/`pause` have both |
| `settings` | `default` | — | wallpaper, dark-glass | one gear drawing; the bar and the panel use the same group |
| `info` | `info-caution` | — | dark-glass | the caution info glyph (author paint `tertiary` removed with the ink pin) |
| `password` | `password-show`, `password-hide` | — | dark-glass | the Wi-Fi prompt eye pair |
| `hyprmod` | `hyprmod` | — | dark-glass | stateless action glyph |

The remaining groups keep their semantics (`battery`, `brightness`, `btop`,
`capture-tool`, `email-client`, `power-menu`, `power-mode`, `thunderbird`, `tray`,
`ui`, `volume`, `wallpaper-progress`, `wallpaper-selector`, `wlogout`, `app-icons`).

`settings-panel` no longer exists: `settings` is the shared gear, `wifi` absorbs the
signal badges, `wifi-radio` holds the panel on/off glyph, `bluetooth` absorbs the
badge rows, `bluetooth-signal` stays its own family, and `info`/`password`/`hyprmod`
are their own small families. The dead `signal-*` rows and the network
`bold`/`rounded` styles are retired.

## How a `template` path resolves

`variants[].template` is relative to the **group's template root**:

```text
templates_root / (group.template_dir or ".") / variants[].template
```

`template_dir` is optional and defaults to `"."`, so with no `template_dir` the path
is relative to `templates/` itself. The canonical hierarchy makes the group name the
first path segment: every row is exactly
`<group>/<state>/<style>/icon.svg` — e.g. `battery/discharging-0/default/icon.svg`
or `wifi/high/badge/icon.svg`. A group **is** its directory; a file outside a group
directory, or a path shared by two rows, fails the gate.

## Canonical art history (REQ-149)

v1.4.0 materialized one file per row at `<group>/<variant>/<style>/icon.svg`. The
v1.5.0 family migration keeps that one-row-one-file rule but renames the second
segment to the **state** and retires the rows that were only duplicates or dead
styles: 132 rows → 111 rows, 111 files, 27 group directories. The collapse of the
level ladders (one drawing + `OPACITY_*` params) is unchanged; `volume/{medium,max}`
and `ui/image` vs `wallpaper-progress/picture` remain byte-identical drawing copies
under distinct row-owned files.

## Gate

```bash
make validate-icons
```

fails the release, naming the file, when a mapping `template:` does not resolve or is
not at its canonical `<group>/<state>/<style>/icon.svg` path, when two rows share a
template path, when an SVG sits outside a group directory, when a token used by a
template is declared for neither the group nor the vocabulary, when a token name is
outside the two families or its value breaks the family's value space (a non-role
colour, a literal `#rrggbb`, an opacity outside 0..1), when a group or variant pins
`COLOR_FOREGROUND`/`COLOR_JOIN`, when a mapping value is not a role declared in
`vocabulary.json` (legacy `colorN` carriers and aliases are rejected; the shrink-only
`phase_a_legacy_baseline` is empty since REQ-008 Phase B), when a declared surface is
invalid or a `serves` list omits the default surface, when a styled group's row
omits `style`, when a declared style owns no row, when
`styles`/`state`/`bar_mappings.states` disagree (including an unstyled
table-addressed row whose effective `state` differs from its key), when
`surface_styles` names a surface the group does not serve or a style the group did
not declare, sits on a group with no `styles` at all, or selects a style that has no
row for a state the table addresses, when a variant pin restates its inherited
value, when an SVG is not well-formed XML, when an `output` is not a bare file name
or is not unique within the group / across the map, when a group, variant or
`bar_mappings` entry carries an unknown key, when `bar_mappings.widget` is not a
non-empty string or `icon_size` is not a positive integer, when a second mapping file
appears beside the three declared ones, or when `categories.yaml` is not a partition
of the group map. It also fails when the `wlogout` stylesheet does not name exactly
the `wlogout` group's variant `output` files in both directions, or when that group
stops being single-surface (the stylesheet names bare `<stem>.svg`, while a
multi-surface group renders `<stem>@<surface>.svg`). It also fails when a group or
variant in `icons.yaml` is missing from `ROLE-MIGRATION.md`. It reports (without
failing) an unused declared token, an unreferenced template, a `(state, style)` cell
the corpus does not draw, and a served surface `surface_styles` does not mention (it
resolves to `styles[0]`).

`make gates` runs this validator **and** `make test-icons` (the pytest suite under
`icons/tests/`), which proves the canonical path ownership and drives every negative
fixture above through the validator itself.

The contract itself is `schema.json`; the corpus checks it describes are the ones
above, so a change to the shape and a change to the checker land together, and the
checker asserts `schema_major 2` so the two cannot drift.

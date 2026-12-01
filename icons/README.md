# icons — SVG templates, one group map, the role vocabulary, and the typed token grammar

This class holds the icon corpus. It is addressed by consumers as data; nothing here
is generated and nothing here names a deployment destination (spine AD-2/AD-6).

```text
templates/   132 SVGs, one row-owned file per mapping row, in 23 group directories
             (canonical: <group>/<variant>/<style>/icon.svg; the rendered artwork)
mappings/    icons.yaml (the ONE group map) + defaults.yaml (the COLOR_* vocabulary)
             + vocabulary.json (the declared roles) + ROLE-MIGRATION.md (the role proposal)
schema.json  the contract: schema_major 2, token families, surfaces, styles,
             group -> color_mappings -> variants, template resolution
```

## One manifest, one vocabulary

`mappings/` holds exactly two **mapping** files:

- `icons.yaml` — the group map: group name → `surface`/`serves`/`styles` →
  `color_mappings` → `variants`.
- `defaults.yaml` — the group-independent `COLOR_*` vocabulary. It is **not** a
  group map and it renders nothing.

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
| `{{COLOR_*}}` | a role declared in `vocabulary.json`, or a `#rrggbb` literal |
| `{{OPACITY_*}}` | a numeric literal in `[0, 1]` (`1` = fully present, `0` = removed) |

Any other token name is invalid, and a value outside its family's value space (a
role as an opacity, a number as a colour) fails the gate. `OPACITY_*` is a *render
parameter*, never a state language of its own: adjacent bar states differ by shape,
and the level families dim strips that are always drawn.

Every token is satisfied by the merge, lowest priority first: `defaults.yaml` → the
group's `color_mappings` → the variant's `color_mappings`. Both families live in
that one map; the name disambiguates them. No defaults, filters or whitespace inside
a token. A rendered SVG is never committed here (spine AD-11).

## Surfaces, styles and rows

- `surface` (required per group) is the group's default layer: `wallpaper`,
  `dark-glass` or `solid`. The ink contract is `wallpaper → on_backdrop`,
  `dark-glass`/`solid → the on-surface family`.
- `serves` (optional) lists every surface the group renders on, defaulting to
  `[surface]`. This is what retires the `system-*` rows: one row serves the bar and
  the dark-glass panel, and the surface selects the ink at render time.
- `styles` (optional) declares a style axis (`[default, bold, rounded]`). A row is
  one `state x style` cell; `bar_mappings.states` stays the fixed state → variant
  table, resolving to the default-style row.
- `surface_styles` (optional) is the surface → style resolution: which of the
  group's styles a **surface** renders, e.g. `{wallpaper: rune, dark-glass: badge}`.
  It is what lets ONE category carry several drawings — the bar's rune and the
  panel's badge — instead of one group per drawing. Rules: legal only on a group
  that declares `styles`; the map is non-empty; every key is a surface the group
  serves; every value is a declared style. It is a render-time choice, so **any
  declared style may be selected on any served surface** — the styles' rows are not
  tied to the surface that selects them, and the group's default `surface` does not
  have to resolve to `styles[0]`. A surface the map does not mention resolves to
  `styles[0]`. The consumer resolves
  `style = surface_styles[surface] or styles[0]` and then looks up `(state, style)`;
  `bar_mappings.states` is untouched by it.
- a variant row carries `name`, `state`, `style`, `template`, `output` and its own
  token map. Every row owns its template at the canonical path
  `<group>/<variant>/<style>/icon.svg`; a drawing shared by several rows (one
  canonical drawing with different `OPACITY_*` params, or the same art re-exported
  under another row) is materialized as byte-identical copies, not one path named
  twice. A variant pin that restates the value it already inherits is dead data and
  fails the gate — pins are reserved for genuine tints and params.
- `output` is an explicit bare file-name stem. For a group serving more than one
  surface the runtime derives `<stem>@<surface>.svg`; that artifact-naming rule is a
  runtime concern, not a row here.

## One category, two drawings (`bluetooth`, REQ-150)

Bluetooth ships both of its drawings under **one** group instead of one group per
drawing:

| Style | Served on | Rows | Art |
| --- | --- | --- | --- |
| `rune` | any served surface (default: `wallpaper`, bar) | `bluetooth-on`, `bluetooth-off` | `bluetooth/bluetooth-on/rune/icon.svg`, `bluetooth/bluetooth-off/rune/icon.svg` |
| `badge` | any served surface (default: `dark-glass`, panel) | `bluetooth-on-badge`, `bluetooth-off-badge` | `bluetooth/bluetooth-on-badge/badge/icon.svg`, `bluetooth/bluetooth-off-badge/badge/icon.svg` (the panel drawing materialized per row) |

`surface_styles: {wallpaper: rune, dark-glass: badge}` is today's behaviour, so the
split changed no rendered bytes; flipping an entry is what moves the bar to the
badge or the panel to the rune. Neither style carries a row-level `surface`: both
are selectable on every surface the group serves, and the selected style must draw
every state the state table addresses. The badge rows carry the panel's own ink as
explicit pins (`primary` on, `on_surface` off) because the group pin is the bar's
`on_backdrop`; `settings-panel` keeps its `bluetooth`/`bluetooth-off` rows and ink
untouched.

## Canonical art (REQ-149 slice 3)

Measured against `icon-architecture.md` §10: 9 collapsible groups / 26 files. The
collapse reduced 123 drawings to 106; v1.4.0 then materialized one file per row,
so the tree is **132 files for 132 rows**.

| Family | Before | After |
| --- | --- | --- |
| `settings-panel/signal` | 4 files, one `fill-opacity="0.5"` step each | one drawing + `OPACITY_BAR_1..4` |
| `settings-panel/wifi-signal-*` | 4 files | one drawing + `OPACITY_ARC_1..4` |
| `settings-panel/bluetooth-signal-*` | 4 files | one drawing + `OPACITY_BAR_1..4` |
| `status-bar/network/wifi-{high,medium,low}/{default,rounded}` | 6 files | one drawing (per style) + `OPACITY_ARC_*` |
| `volume/{medium,max}` | 2 files | one drawing + `OPACITY_ARC_1` |
| `ethernet-connected/{bold,rounded}` | byte-identical | one drawing, two row-owned copies |
| `settings-panel/settings` vs `status-bar/settings` | byte-identical | one drawing, two row-owned copies |
| `wallpaper-progress/picture` vs `ui/image` | byte-identical | one drawing, two row-owned copies |

The `bold` network art and the `muted`/`low`/`lowest` volume art differ in geometry
and keep their own drawings. The state language is unchanged: every level state
draws all strips and dims the outer ones, outside-in. The before/after render
comparison is `tickets/req-149-icon-schema-v2/verify-collapse.py` (itr-rendered,
geometry + effective paint identical for all rows).

## How a `template` path resolves

`variants[].template` is relative to the **group's template root**:

```text
templates_root / (group.template_dir or ".") / variants[].template
```

`template_dir` is optional and defaults to `"."`, so with no `template_dir` the path
is relative to `templates/` itself. The canonical hierarchy makes the group name the
first path segment: every row is exactly
`<group>/<variant>/<style>/icon.svg` — e.g. `battery/battery-0/default/icon.svg`.
A group **is** its directory; a file outside a group directory, or a path shared by
two rows, fails the gate.

## Gate

```bash
make validate-icons
```

fails the release, naming the file, when a mapping `template:` does not resolve or is
not at its canonical `<group>/<variant>/<style>/icon.svg` path, when an SVG sits
outside a group directory, when a token used by a template is declared for neither
the group nor the vocabulary, when a token name is outside the two families or its
value breaks the family's value space (a non-role colour, an opacity outside 0..1),
when a mapping value is not a role declared in `vocabulary.json` (legacy `colorN`
carriers and aliases are rejected; the shrink-only `phase_a_legacy_baseline` is empty
since REQ-008 Phase B), when a declared surface is invalid or a `serves` list omits
the default surface, when a row's surface ink breaks the surface-ink contract, when a
styled group's row omits `style`, when `styles`/`state`/`bar_mappings.states`
disagree (including an unstyled table-addressed row whose effective `state` differs
from its key), when `surface_styles` names a surface the group does not serve or a
style the group did not declare, sits on a group with no `styles` at all, or selects
a style that has no row for a state the table addresses, when a variant pin restates
its inherited value, when an SVG is not well-formed XML, when an `output` is not a
bare file name or is not unique within the group / across the map, when a group,
variant or `bar_mappings` entry carries an unknown key, when `bar_mappings.widget`
is not a non-empty string or `icon_size` is not a positive integer, or when a second
group-map file appears beside `icons.yaml`. It also fails when the `wlogout`
stylesheet does not name exactly the `wlogout` group's variant `output` files in
both directions, or when that group stops being single-surface (the stylesheet
names bare `<stem>.svg`, while a multi-surface group renders
`<stem>@<surface>.svg`). It also fails when a group or variant in `icons.yaml` is
missing from `ROLE-MIGRATION.md`. It reports (without failing) an
unused declared token, an unreferenced template, a `(state, style)` cell the corpus
does not draw, and a served surface `surface_styles` does not mention (it resolves
to `styles[0]`).

`make gates` runs this validator **and** `make test-icons` (the pytest suite under
`icons/tests/`), which proves the canonical path ownership and drives every negative
fixture above through the validator itself.

The contract itself is `schema.json`; the corpus checks it describes are the ones
above, so a change to the shape and a change to the checker land together, and the
checker asserts `schema_major 2` so the two cannot drift.

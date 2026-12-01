---
id: req-149-hygiene
title: "Icons corpus hygiene: one canonical template hierarchy and the gate gaps that let it drift"
kind: requirement
status: done
lane: 2 — bounded implementation
links:
  parent: req-149
worktree: .worktrees/REQ-149-HYGIENE/
branch: ticket/REQ-149-HYGIENE-canonical-icons-v14
---

# Icons corpus hygiene (REQ-149 follow-on, v1.4.0)

The parent slice landed `schema_major 2` and the canonical-art collapse. This
slice makes the *path* hierarchy canonical and closes the gate gaps that let the
contract text, counts and template placement drift.

## Decision (owner-approved)

Full migration to one canonical template hierarchy, keeping all dead art so the
consumer's workbench can show it as Unassigned.

## Requirement

1. Every template lives at
   `icons/templates/<group>/<variant>/<style>/icon.svg`. Shared drawings are
   materialized (one file per row), old directories are removed only after every
   `template:` points at its canonical path, and `icons.yaml` changes only its
   `template:` values.
2. `validate-icons` rejects: duplicate `output` within a group or across the map;
   malformed `bar_mappings` (`widget`/`icon_size`/state keys); unknown keys at
   group/variant/`bar_mappings` level; a styled row with no `style`; a
   `surface_styles` selection with a state hole; and state-key/variant-state
   disagreement on unstyled groups. Unused tokens and orphan templates stay
   notes.
3. Counts are derived: the icon tests no longer hardcode 132/106/13, and
   `catalog.yaml` carries machine-readable `derived_counts` validated by
   `validate-catalog.py`.
4. The icon pytest suite runs in `make gates` (new `test-icons` target, wired
   through `GATES`, `hermetic` and CI).
5. `icons/schema.json`, `icons/README.md` and `ROLE-MIGRATION.md` match the
   enforced rules and the real counts; the false `BluetoothContent.tsx` comment
   is removed (the variants stay as Unassigned art).
6. The skins `.settings-net` parity test no longer reads a live sibling
   `ags-bar` checkout; it reads a pinned reviewed excerpt.

## Release rule

MINOR: paths moved (consumers read `template` literally) and gates were added,
but no `schema_major` change. Annotated tag `v1.4.0`; `v1.3.0` is never moved.

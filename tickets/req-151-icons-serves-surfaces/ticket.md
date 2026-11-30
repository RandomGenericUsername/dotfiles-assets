---
id: req-151
title: "Declare every surface the brightness and media groups paint on"
kind: requirement
status: in-progress
lane: 2 — bounded correction
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-151/
branch: ticket/REQ-151-icons-serves-surfaces
---

# Declare every surface the brightness and media groups paint on

A corpus correction found by the `ags-bar` surface-aware migration (REQ-028 in
that repo, `v0.6.38`). Three group declarations do not match where the glyphs
actually paint, so the resolution chain blanks real icons instead of drawing
them — the dead-widget class `schema_major 2` exists to remove.

## Requirement

1. `icons/mappings/icons.yaml`: `brightness` gains
   `serves: [wallpaper, dark-glass]` (its default `surface` stays `wallpaper`).
   Its only call site is the dark-glass settings panel, while the group
   declares only the wallpaper layer.
2. `media-controls`, `media-transport` and `media-transport-panel` gain
   `wallpaper` in `serves` (keeping `dark-glass` as the default `surface`). The
   bar's media strip paints the same transport row over the wallpaper, but the
   groups declare only the dark-glass panel.
3. No row, template, token or ink changes. Rows keep their names, templates,
   outputs and pins, so every render stays byte-identical; the only output change
   is the consumer's mechanical `<stem>@<surface>.svg` naming for a multi-surface
   group.
4. No other group's surface set changes. Single-surface groups stay
   single-surface; `serves` is widened only where a real paint site exists.

## Evidence

Consumer call sites, `ags-bar` at tag `v0.6.38`:

- `components/sliders/BrightnessSlider.tsx:76-82` — the settings panel resolves
  `brightness` with `BAR_ICON_SURFACE` because the group has no panel surface;
  the comment names this corpus gap.
- `audio/ui/controls.tsx:417-427` — `TransportRow` says the three media groups
  are published on `dark-glass` only and are resolved on the panel surface even
  when the bar strip renders the row.
- `bar/widgets/media.tsx:118-128` — the bar strip's `TransportRow` is the
  caller that paints over the wallpaper (`surface="strip"`).
- `bar/icon-provider.ts:40-43` — `wallpaper` is the bar surface and `dark-glass`
  the panel surface; `ags-platform/ports/icon-source.ts:230-242` derives
  `<stem>@<surface>.svg` exactly when a group serves more than one surface.

## Acceptance

- [ ] The four groups declare every surface they are painted on.
- [ ] Every unhanged row renders byte-identically at the base tag; no template,
      row, output or token changed.
- [ ] The set of multi-surface groups changes only by those four; all other
      groups keep their surface set.
- [ ] `make gates` green (`validate-icons` PASS); icon tests cover the surface
      sets.
- [ ] Release: CHANGELOG + catalog tag, annotated MINOR tag (`v1.2.0`), master
      and tag pushed, consumer pins reported and not edited.

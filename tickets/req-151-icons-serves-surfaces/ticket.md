---
id: req-151
title: "Declare every surface the brightness and media groups paint on"
kind: requirement
status: done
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

- [x] The four groups declare every surface they are painted on.
- [x] Every unchanged row renders byte-identically at the base tag; no template,
      row, output or token changed.
- [x] The set of multi-surface groups changes only by those four; all other
      groups keep their surface set.
- [x] `make gates` green (`validate-icons` PASS); icon tests cover the surface
      sets.
- [x] Release: CHANGELOG + catalog tag, annotated MINOR tag (`v1.2.0`), master
      and tag pushed, consumer pins reported and not edited.

## Serves before/after

| Group | Default `surface` | `serves` before | `serves` after |
| --- | --- | --- | --- |
| `brightness` | `wallpaper` | `[wallpaper]` (implicit) | `[wallpaper, dark-glass]` |
| `media-controls` | `dark-glass` | `[dark-glass]` (implicit) | `[wallpaper, dark-glass]` |
| `media-transport` | `dark-glass` | `[dark-glass]` (implicit) | `[wallpaper, dark-glass]` |
| `media-transport-panel` | `dark-glass` | `[dark-glass]` (implicit) | `[wallpaper, dark-glass]` |

No other group changed. Multi-surface set: `battery`, `power-menu`, `bluetooth`,
`volume`, `microphone` → the same five plus these four; nothing left it.

## Render evidence

```text
$ PYTHONPATH=.../icon-templates-renderer/src \
    python3 tickets/req-150-bluetooth-surface-styles/verify-surface-styles.py --base v1.1.1
verify-surface-styles: base=v1.1.1 surviving=132 rows, new=0 rows (), retired=0
verify-surface-styles: badge twins verified byte-identical: 2/2
verify-surface-styles: PASS -- every surviving row renders the same bytes as at the base ref and both badge rows are the panel's own drawing
exit 0
```

The harness renders each row with the pinned itr substitution/resolution
services; `serves` is not a render input, so the 132 rows are unchanged. The
only consumer-visible change is `iconArtifactName` deriving
`<stem>@<surface>.svg` for the four now-multi-surface groups
(`ags-platform/ports/icon-source.ts:230-242`).

## Gates

```text
$ make gates
validate-icons: ... groups=23 variants=132 ... PASS
validate-content: PASS   validate-templates: PASS   validate-configs: PASS
validate-desktop: PASS   validate-skins: PASS
lint: compileall ... ok   lint: shellcheck -> clean
hermetic: PASS -- the corpus validates with no HOME, no XDG state and a foreign cwd
exit 0
```

```text
$ .venv/bin/pytest icons/tests -q
5 passed in 0.19s
exit 0
```

## Release

**MINOR** (additive `serves` entries; no path, row, template, token or
`schema_major` change — `schema_major` stays 2), so the tag is **v1.2.0**
(base `v1.1.1`), annotated on the close commit. `v1.1.1` is not moved.

Consumer pins this correction needs (reported, not edited):

| File | Key | Live | Needed |
| --- | --- | --- | --- |
| `dotfiles/provisioning/assets.yaml` | `assets.tag` | `v1.0.0` | `v1.2.0` |
| `dotfiles/provisioning/assets.yaml` | 4 checkout `source` paths (`content/wallpapers/wallpapers.tar.gz`, `icons/templates/`, `icons/mappings/`, `skins/`) | `/assets/v1.0.0/…` | `/assets/v1.2.0/…` |
| `dotfiles/provisioning/program-tuple.yaml` | `dotfiles-assets` | `v1.0.0` | `v1.2.0` |

Deviations: none.

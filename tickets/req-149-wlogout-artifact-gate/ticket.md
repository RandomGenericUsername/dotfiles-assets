---
id: req-149-wlogout
title: "Gate the wlogout stylesheet's icon artifact names against the wlogout group"
kind: bug
status: done
lane: 2 — bounded implementation
links:
  parent: req-149
worktree: .worktrees/REQ-149-WLOGOUT/
branch: ticket/REQ-149-WLOGOUT-wlogout-artifact-gate
---

# wlogout artifact-name gate (v1.4.1)

`templates/wlogout/style.css.tpl:31-52` addresses six rendered files by name
(`current/icons/{lock,logout,suspend,hibernate,shutdown,reboot}.svg`). Nothing
tied those names to the `wlogout` icon group:

- a renamed/removed variant leaves a dead URL (button blanks, no gate failure);
- adding a second `serves` surface makes the runtime write
  `<stem>@<surface>.svg` while the stylesheet still names `<stem>.svg` (every
  button blanks, no gate failure).

## Requirement

`validate-icons` parses the stylesheet's `current/icons/<name>.svg` references and
fails when:

1. a referenced name is not the `output` of a `wlogout` group variant;
2. a `wlogout` variant `output` is not referenced;
3. the `wlogout` group is multi-surface (the message tells the author to move
   the stylesheet to the suffixed names).

Negative fixtures live in `icons/tests/test_icons.py`; the current corpus pair is
the positive case. PATCH release: no template, mapping or artifact moved.

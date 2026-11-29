#!/usr/bin/env bash
# verify-negative.sh — prove the `surface_styles` gate bites (REQ-150).
#
# Each case copies the live `icons/` class into a throwaway tree, makes ONE
# contract-breaking edit, and runs the real validator against it. The case passes
# only when the validator exits non-zero AND names the expected rule. Nothing in
# the repository is modified. The last check is the positive control: the live
# tree must still PASS, so a case cannot "bite" because the baseline is broken.
#
#   bash tickets/req-150-bluetooth-surface-styles/verify-negative.sh
set -eu

REPO="$(cd "$(dirname "$0")/../.." && pwd)"
VALIDATOR="$REPO/scripts/validate-icons.py"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT INT TERM

fail=0
case_no=0

run_case() {
  local title="$1" expect="$2" mutate="$3"
  case_no=$((case_no + 1))
  local root="$TMP/case$case_no"
  mkdir -p "$root"
  cp -a "$REPO/icons" "$root/icons"
  ( cd "$root" && eval "$mutate" )
  local out rc=0
  out="$(python3 "$VALIDATOR" --root "$root" 2>&1)" || rc=$?
  if [ "$rc" -eq 0 ]; then
    echo "FAIL case $case_no ($title): validator exited 0"
    fail=1
    return
  fi
  if ! printf '%s\n' "$out" | grep -q "$expect"; then
    echo "FAIL case $case_no ($title): exit $rc but the output does not name: $expect"
    printf '%s\n' "$out" | sed 's/^/    /' | head -6
    fail=1
    return
  fi
  echo "PASS case $case_no ($title): exit $rc, $(printf '%s\n' "$out" | grep -m1 "$expect" | sed 's/^ *- //' | cut -c1-150)"
}

# 1. A surface the group does not serve cannot select a style.
run_case "surface_styles names an unserved surface" \
  "is not a surface the group serves" \
  "python3 - <<'PY'
from pathlib import Path
p = Path('icons/mappings/icons.yaml')
text = p.read_text()
text = text.replace('''  surface_styles:
    wallpaper: rune
    dark-glass: badge
''', '''  surface_styles:
    wallpaper: rune
    dark-glass: badge
    solid: rune
''', 1)
p.write_text(text)
PY"

# 2. A style the group never declared cannot be selected.
run_case "surface_styles names an undeclared style" \
  "must be one of the declared styles" \
  "python3 - <<'PY'
from pathlib import Path
p = Path('icons/mappings/icons.yaml')
text = p.read_text()
text = text.replace('''  surface_styles:
    wallpaper: rune
    dark-glass: badge
''', '''  surface_styles:
    wallpaper: flat
    dark-glass: badge
''', 1)
p.write_text(text)
PY"

# 3. A group with one implicit style has no style axis to vary by surface.
run_case "surface_styles on a group without styles" \
  "has no \`styles\` axis" \
  "python3 - <<'PY'
from pathlib import Path
p = Path('icons/mappings/icons.yaml')
text = p.read_text()
text = text.replace('''battery:
  surface: wallpaper
''', '''battery:
  surface: wallpaper
  surface_styles:
    wallpaper: rune
''', 1)
p.write_text(text)
PY"

# 4. The style a surface selects must be the style its rows sit on.
run_case "selected style sits on another surface" \
  "the surface that selects a style is the surface its rows sit on" \
  "python3 - <<'PY'
from pathlib import Path
p = Path('icons/mappings/icons.yaml')
text = p.read_text()
text = text.replace('''  surface_styles:
    wallpaper: rune
    dark-glass: badge
''', '''  surface_styles:
    wallpaper: rune
    dark-glass: rune
''', 1)
p.write_text(text)
PY"

# 5. The group's default surface must resolve to the default style: a bare render
#    has no other way to pick a drawing.
run_case "default surface resolves to a non-default style" \
  "the group's default style" \
  "python3 - <<'PY'
from pathlib import Path
p = Path('icons/mappings/icons.yaml')
text = p.read_text()
text = text.replace('''  surface_styles:
    wallpaper: rune
''', '''  surface_styles:
    wallpaper: badge
''', 1)
p.write_text(text)
PY"

# 6. Positive control: the unmodified live tree still passes.
if out="$(python3 "$VALIDATOR" --root "$REPO" 2>&1)"; then
  echo "PASS case 6 (positive control): the live corpus still validates ($(printf '%s\n' "$out" | sed -n '1p' | cut -c1-110))"
else
  echo "FAIL case 6 (positive control): the live corpus does not validate"
  printf '%s\n' "$out" | sed 's/^/    /' | head -6
  fail=1
fi

if [ "$fail" -ne 0 ]; then
  echo "verify-negative: FAIL -- at least one case did not bite"
  exit 1
fi
echo "verify-negative: PASS -- 5/5 surface_styles violations fail the gate by name, live corpus green"

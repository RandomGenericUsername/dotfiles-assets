#!/usr/bin/env bash
# verify-negative.sh — prove the `surface_styles` gate bites (REQ-150).
#
# Each case copies the live `icons/` class into a throwaway tree, makes ONE edit,
# and runs the real validator against it. A negative case passes only when the
# validator exits non-zero AND names the expected rule; the flip case passes only
# when the validator exits 0 AND prints PASS. Nothing in the repository is
# modified. The last check is the positive control: the live tree must still PASS,
# so a case cannot "bite" because the baseline is broken.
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

run_positive() {
  local title="$1" expect="$2" mutate="$3"
  case_no=$((case_no + 1))
  local root="$TMP/case$case_no"
  mkdir -p "$root"
  cp -a "$REPO/icons" "$root/icons"
  ( cd "$root" && eval "$mutate" )
  local out rc=0
  out="$(python3 "$VALIDATOR" --root "$root" 2>&1)" || rc=$?
  if [ "$rc" -ne 0 ]; then
    echo "FAIL case $case_no ($title): validator exited $rc"
    printf '%s\n' "$out" | sed 's/^/    /' | head -6
    fail=1
    return
  fi
  if ! printf '%s\n' "$out" | grep -q "$expect"; then
    echo "FAIL case $case_no ($title): exit 0 but the output lacks: $expect"
    printf '%s\n' "$out" | sed 's/^/    /' | head -6
    fail=1
    return
  fi
  echo "PASS case $case_no ($title): exit 0, $(printf '%s\n' "$out" | grep -m1 "$expect" | cut -c1-150)"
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

# 4. An empty map says nothing; omit the field instead.
run_case "surface_styles is an empty map" \
  "is empty -- omit the field" \
  "python3 - <<'PY'
from pathlib import Path
p = Path('icons/mappings/icons.yaml')
text = p.read_text()
text = text.replace('''  surface_styles:
    wallpaper: rune
    dark-glass: badge
''', '''  surface_styles: {}
''', 1)
p.write_text(text)
PY"

# 5. POSITIVE: the owner's flip must be legal. Any declared style is selectable
#    on any served surface -- swapping rune and badge across the two surfaces is a
#    valid render choice, not a contract break.
run_positive "flipped surface_styles validates (wallpaper: badge, dark-glass: rune)" \
  "validate-icons: PASS" \
  "python3 - <<'PY'
from pathlib import Path
p = Path('icons/mappings/icons.yaml')
text = p.read_text()
text = text.replace('''  surface_styles:
    wallpaper: rune
    dark-glass: badge
''', '''  surface_styles:
    wallpaper: badge
    dark-glass: rune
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
echo "verify-negative: PASS -- 4/4 surface_styles violations fail the gate by name, the style flip validates, live corpus green"

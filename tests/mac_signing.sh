#!/bin/bash
# Exercise the installer in a temporary directory, without registering or launching test apps.
set -euo pipefail
: "${VTP_SIGNING_TEAM:?Set VTP_SIGNING_TEAM to your Developer ID team}"
python="${UV_PROJECT_ENVIRONMENT:-.venv}/bin/python"
export QT_QPA_PLATFORM=offscreen
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
app="$work/Voice to Prompt.app"
cp -R scripts voice_to_prompt "$work/"

build() {
    "$python" - "$work" <<'PY'
from pathlib import Path
import sys
from scripts.build_mac import replace_app

root = Path(sys.argv[1])
replace_app(root / "Voice to Prompt.app", root, Path(sys.base_prefix) / "lib/libpython3.12.dylib", True)
PY
}

hash_of_app() {
    codesign -dv -vv "$app" 2>&1 | sed -n 's/^CDHash=//p'
}

team=$VTP_SIGNING_TEAM
unset VTP_SIGNING_TEAM
build
codesign -dv "$app" 2>&1 | grep -Fx 'Signature=adhoc'
VTP_SIGNING_TEAM=$team build
codesign -dv --verbose=2 "$app" 2>&1 | grep -Fx "TeamIdentifier=$team"
codesign -dv --verbose=2 "$app" 2>&1 | grep '^Timestamp='
first=$(hash_of_app)
requirement=$(codesign -dr - "$app" 2>&1 | sed -n 's/^designated => //p')
test -n "$requirement"
echo "PASS migrated to Developer ID ($first)"
echo "$requirement"

# The next update has different sealed resources and no explicit team selection.
echo '# Updated version' >> "$work/voice_to_prompt/__init__.py"
build
second=$(hash_of_app)
test -n "$first" && test -n "$second" && test "$first" != "$second" || exit 1
codesign --verify --strict "-R=$requirement" "$app"
echo "PASS updated build ($second) satisfies the original requirement"

if VTP_SIGNING_TEAM=INVALID build; then
    echo 'Unexpectedly allowed a different team' >&2
    exit 1
fi
test "$second" = "$(hash_of_app)"
codesign --verify --strict "-R=$requirement" "$app"
echo "PASS team change blocked and previous app preserved"

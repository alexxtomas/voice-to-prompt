#!/bin/bash
# Smoke-check only our own offscreen launch. Leave the user's session alone.
set -euo pipefail
app="$HOME/Applications/Voice to Prompt.app"
codesign -v --strict --verbose=2 "$app"
# Spotlight can briefly drop the old entry while indexing the replacement.
for i in {1..20}; do
    if mdfind 'kMDItemDisplayName == "Voice to Prompt*"cd && kMDItemContentType == "com.apple.application-bundle"' | grep -Fx "$app"; then
        break
    fi
    if [[ $i == 20 ]]; then
        echo 'Spotlight did not index the installed app.' >&2
        exit 1
    fi
    sleep 1
done
export QT_QPA_PLATFORM=offscreen HF_HUB_OFFLINE=1
"$app/Contents/MacOS/Voice to Prompt" &
launcher=$!
trap 'kill "$launcher" 2>/dev/null || true' EXIT
for i in {1..80}; do
    kill -0 "$launcher"
    if pgrep -P "$launcher" -f 'voice_to_prompt.engine' >/dev/null; then
        sleep 4
        pgrep -lf -P "$launcher" 'voice_to_prompt.engine'
        codesign -v --strict --verbose=2 "$app"
        echo 'PASS signed app, Spotlight, offline worker and unchanged bundle'
        exit 0
    fi
    sleep .25
done
echo 'The installed app did not launch its worker.' >&2
exit 1

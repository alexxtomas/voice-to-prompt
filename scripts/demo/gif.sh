#!/usr/bin/env bash
# Add captions to the recording from scripts/demo/record.sh and write docs/demo.gif.
# Needs ffmpeg, python3 and Google Chrome. Usage: bash scripts/demo/gif.sh .artifacts/demo
set -euo pipefail
dir=${1:?Pass the folder that holds demo.mkv and timeline.json}
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

read -r keydown keyup ready end < <(python3 -c '
import json, sys
t = json.load(open(sys.argv[1]))["timeline"]
print(t["keydown"], t["keyup"], t["ready"], t["end"])' "$dir/timeline.json")

caption() {
    local name=$1 html=$2
    sed "s|CONTENT|$html|" "$here/caption.html" > "$work/$name.html"
    google-chrome --headless=new --disable-gpu --hide-scrollbars --no-sandbox --window-size=1024,90 \
        --force-device-scale-factor=1 --default-background-color=00000000 --virtual-time-budget=6000 \
        --screenshot="$work/$name.png" "file://$work/$name.html" >/dev/null 2>&1
}
caption intro 'Click into any text box'
caption hold 'Hold <kbd>Ctrl</kbd><kbd>Alt</kbd><kbd>Space</kbd> and talk'
caption busy 'Release. Transcribing on this computer…'
caption done '<b class="ok">✓</b> Pasted. No cloud, no account.'

ffmpeg -loglevel error -y -i "$dir/demo.mkv" \
    -i "$work/intro.png" -i "$work/hold.png" -i "$work/busy.png" -i "$work/done.png" \
    -filter_complex "\
[0][1]overlay=0:0:enable='lt(t,$keydown)'[a];\
[a][2]overlay=0:0:enable='between(t,$keydown,$keyup)'[b];\
[b][3]overlay=0:0:enable='between(t,$keyup,$ready)'[c];\
[c][4]overlay=0:0:enable='gte(t,$ready)'[d];\
[d]trim=0:$end,fps=15,split[s0][s1];[s0]palettegen=max_colors=160:stats_mode=diff[p];\
[s1][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle" \
    "$here/../../docs/demo.gif"
ls -la "$here/../../docs/demo.gif"

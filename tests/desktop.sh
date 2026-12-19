#!/usr/bin/env bash
set -euo pipefail
out=${WORKFLOW_AUDIT_ARTIFACTS:?}
exec > >(tee "$out/desktop.log") 2>&1
sudo apt-get update -qq
sudo env NEEDRESTART_MODE=l DEBIAN_FRONTEND=noninteractive apt-get install -qq -y libxcb-cursor0 libportaudio2 libasound2-plugins libxkbcommon-x11-0 xvfb openbox x11-apps imagemagick libpython3.12t64 > /dev/null
source .venv/bin/activate
export DISPLAY=:98
Xvfb :98 -screen 0 1630x960x24 -ac &
sleep .5
openbox > /tmp/openbox.log 2>&1 &
pactl load-module module-null-sink sink_name=voice rate=48000
pactl set-default-source voice.monitor
cat > ~/.asoundrc <<'ALSA'
pcm.!default { type pulse }
ctl.!default { type pulse }
ALSA
python -m sounddevice
curl -fsSL "https://huggingface.co/datasets/hf-internal-testing/dummy-audio-samples/resolve/main/fleurs_en_us_test_0346.wav" -o sample.wav
ffmpeg -loglevel error -i sample.wav -t 7 short.wav
python -m tests.desktop
# Launch through the same embedded Python entry point as the Mac app.
cc scripts/launcher.c -o /tmp/launcher -ldl "-DPROJECT=\"$PWD\"" "-DPYTHON=\"$PWD/.venv/bin/python\"" '-DPYTHON_LIBRARY="libpython3.12.so.1.0"'
HF_HUB_OFFLINE=1 /tmp/launcher &
launcher=$!
timeout 15 xdotool search --sync --onlyvisible --name "Voice to Prompt" | head -1
sleep 9
xwd -root -silent -out /tmp/launcher.xwd
convert /tmp/launcher.xwd "$out/reopened.png"
kill "$launcher"

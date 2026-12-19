#!/usr/bin/env bash
# Record the README demo on a disposable Ubuntu 24.04 machine.
# It installs packages, replaces ~/.asoundrc and ~/.config/fontconfig/fonts.conf,
# and changes the default audio source. Run it from the project root after `uv sync --frozen`:
#   WORKFLOW_AUDIT_ARTIFACTS="$PWD/.artifacts/demo" bash scripts/demo/record.sh
# Then build the GIF on any machine with ffmpeg and Chrome: bash scripts/demo/gif.sh .artifacts/demo
set -euo pipefail
out=${WORKFLOW_AUDIT_ARTIFACTS:?}
exec > >(tee "$out/record.log") 2>&1
root=$PWD
text="Refactor the checkout service so failed payments retry with exponential backoff, and keep the public API unchanged."

sudo apt-get update -qq
sudo env NEEDRESTART_MODE=l DEBIAN_FRONTEND=noninteractive apt-get install -qq -y \
    xvfb openbox xcompmgr xdotool ffmpeg pulseaudio-utils espeak-ng wget \
    libportaudio2 libasound2-plugins libxcb-cursor0 libxkbcommon-x11-0 libgl1 libegl1 \
    fonts-inter fonts-jetbrains-mono >/dev/null
wget -q -O /tmp/chrome.deb https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb
sudo env NEEDRESTART_MODE=l DEBIAN_FRONTEND=noninteractive apt-get install -qq -y /tmp/chrome.deb >/dev/null

# Inter and JetBrains Mono stand in for the Mac system fonts in the overlay.
mkdir -p ~/.config/fontconfig
cat > ~/.config/fontconfig/fonts.conf <<'XML'
<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<fontconfig>
  <alias><family>sans-serif</family><prefer><family>Inter</family></prefer></alias>
  <alias><family>Sans Serif</family><prefer><family>Inter</family></prefer></alias>
  <alias><family>monospace</family><prefer><family>JetBrains Mono</family></prefer></alias>
</fontconfig>
XML
fc-cache -f >/dev/null
fc-match sans-serif

# A null sink whose monitor acts as the microphone.
if ! pactl info >/dev/null 2>&1; then
    sudo env DEBIAN_FRONTEND=noninteractive apt-get install -qq -y pulseaudio >/dev/null
    pulseaudio --start --exit-idle-time=-1
fi
pactl load-module module-null-sink sink_name=voice rate=48000
pactl set-default-source voice.monitor
cat > ~/.asoundrc <<'ALSA'
pcm.!default { type pulse }
ctl.!default { type pulse }
ALSA

# Speak the prompt with Piper, or espeak-ng if Piper is unavailable.
voices=/tmp/piper-voices
mkdir -p "$voices"
if uv run --no-project --quiet --with piper-tts python -m piper.download_voices --data-dir "$voices" en_US-lessac-high \
    && uv run --no-project --quiet --with piper-tts python -m piper --data-dir "$voices" -m en_US-lessac-high \
        -f /tmp/speech-raw.wav -- "$text"; then
    echo "Speech: Piper en_US-lessac-high"
else
    espeak-ng -v en-us -s 150 -w /tmp/speech-raw.wav "$text"
    echo "Speech: espeak-ng"
fi
ffmpeg -loglevel error -y -i /tmp/speech-raw.wav -af "apad=pad_dur=0.2" -ar 48000 -ac 1 /tmp/speech.wav
cp /tmp/speech.wav "$out/speech.wav"

# Cache Transcribe 2 Nano so the app loads it at start.
HF_HUB_DISABLE_TELEMETRY=1 .venv/bin/python -m voice_to_prompt.engine nano --download </dev/null | tail -1

size=1024x640
export DISPLAY=:99
Xvfb :99 -screen 0 "${size}x24" -ac >/tmp/xvfb.log 2>&1 &
sleep 1
openbox >/tmp/openbox.log 2>&1 &
xcompmgr -n >/tmp/xcompmgr.log 2>&1 &
google-chrome --kiosk --no-first-run --no-default-browser-check --disable-gpu --password-store=basic \
    --user-data-dir=/tmp/chrome-demo --disable-features=Translate,MediaRouter --hide-crash-restore-bubble \
    "file://$root/scripts/demo/prompt.html" >/tmp/chrome.log 2>&1 &
sleep 4
.venv/bin/python -m sounddevice | grep -i pulse
DEMO_SIZE=$size HF_HUB_OFFLINE=1 .venv/bin/python -u -m scripts.demo.driver /tmp/speech.wav

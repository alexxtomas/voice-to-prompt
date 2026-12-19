#!/usr/bin/env bash
# Install or update Voice to Prompt with one command:
#
#   curl -fsSL https://raw.githubusercontent.com/alexxtomas/voice-to-prompt/main/install.sh | bash
#
# Supports Apple silicon Macs with macOS 14 or later and x86-64 Linux.
# Run the same command again to update. Read docs/install.md for each step.
set -euo pipefail

ARCHIVE="${VTP_ARCHIVE:-https://github.com/alexxtomas/voice-to-prompt/archive/refs/heads/main.tar.gz}"

if [ -t 1 ]; then
    bold=$(printf '\033[1m') red=$(printf '\033[31m') yellow=$(printf '\033[33m') reset=$(printf '\033[0m')
else
    bold="" red="" yellow="" reset=""
fi

say() { printf '%s==>%s %s\n' "$bold" "$reset" "$*"; }
warn() { printf '%swarning:%s %s\n' "$yellow" "$reset" "$*" >&2; }
fail() { printf '%serror:%s %s\n' "$red" "$reset" "$*" >&2; exit 1; }

ensure_uv() {
    export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
    if command -v uv >/dev/null 2>&1; then
        return
    fi
    say "Installing uv, the Python manager (https://docs.astral.sh/uv)"
    curl -LsSf https://astral.sh/uv/install.sh | sh
    command -v uv >/dev/null 2>&1 || fail "uv is installed but not on PATH. Open a new terminal and run the installer again."
}

fetch() {
    say "Downloading the latest Voice to Prompt"
    mkdir -p "$1"
    curl -fsSL "$ARCHIVE" | tar -xz -C "$1" --strip-components=1
    [ -f "$1/pyproject.toml" ] || fail "The download does not contain the project. Try again in a minute."
}

refuse_if_running() {
    if pgrep -f "$1" >/dev/null 2>&1; then
        fail "Voice to Prompt is running. Choose Quit from its menu bar or tray icon, then run the installer again."
    fi
}

install_mac() {
    [ "$(uname -m)" = arm64 ] || fail "Voice to Prompt needs an Apple silicon Mac (M1 or later)."
    local version app
    version=$(sw_vers -productVersion)
    [ "${version%%.*}" -ge 14 ] || fail "Voice to Prompt needs macOS 14 or later. This Mac runs macOS $version."
    if ! xcode-select -p >/dev/null 2>&1; then
        xcode-select --install >/dev/null 2>&1 || true
        fail "Install the Xcode Command Line Tools from the macOS dialog, then run the installer again."
    fi
    app="$HOME/Applications/Voice to Prompt.app"
    refuse_if_running "$app/Contents/MacOS/"
    ensure_uv
    workdir=$(mktemp -d)
    trap 'rm -rf "$workdir"' EXIT
    fetch "$workdir/source"
    say "Building Voice to Prompt.app. The first build installs about 850 MB of dependencies."
    "$workdir/source/Install.command"
    say "${bold}Done.${reset} Opening Voice to Prompt from $app"
    open "$app"
}

install_libraries() {
    local packages=(libportaudio2 libasound2-plugins libxcb-cursor0 libxkbcommon-x11-0 libgl1 libegl1)
    local missing=() package sudo=""
    if ! command -v apt-get >/dev/null 2>&1; then
        warn "Install PortAudio, the ALSA plugins, libxcb-cursor, xkbcommon-x11, OpenGL and EGL with your package manager."
        return
    fi
    for package in "${packages[@]}"; do
        dpkg-query -W -f='${Status}' "$package" 2>/dev/null | grep -q "ok installed" || missing+=("$package")
    done
    [ ${#missing[@]} -eq 0 ] && return
    [ "$(id -u)" -eq 0 ] || sudo="sudo"
    say "Installing system libraries: ${missing[*]}"
    $sudo apt-get update -qq
    $sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "${missing[@]}" >/dev/null
}

install_linux() {
    [ "$(uname -m)" = x86_64 ] || fail "On Linux, Voice to Prompt supports x86-64 processors."
    local data="${XDG_DATA_HOME:-$HOME/.local/share}"
    local prefix="$data/voice-to-prompt" bin="$HOME/.local/bin"
    local launcher="$bin/voice-to-prompt"
    refuse_if_running "$prefix/venv/bin/python -m voice_to_prompt"
    if [ "${XDG_SESSION_TYPE:-x11}" = wayland ]; then
        warn "The global shortcut needs an X11 session. Choose an Xorg session at the login screen to dictate into other apps."
    fi
    install_libraries
    ensure_uv
    rm -rf "$prefix/app.new"
    fetch "$prefix/app.new"
    say "Installing Python 3.12 and the dependencies. The first run installs about 1.2 GB."
    UV_PROJECT_ENVIRONMENT="$prefix/venv" uv sync --frozen --managed-python --project "$prefix/app.new"
    rm -rf "$prefix/app"
    mv "$prefix/app.new" "$prefix/app"

    mkdir -p "$bin" "$data/applications"
    cat > "$launcher" <<EOF
#!/bin/sh
cd "$prefix/app" || exit 1
exec "$prefix/venv/bin/python" -m voice_to_prompt "\$@"
EOF
    chmod +x "$launcher"
    cat > "$data/applications/voice-to-prompt.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Voice to Prompt
Comment=Private, offline dictation into any app
Exec="$launcher"
Icon=$prefix/app/voice_to_prompt/assets/app-icon.png
Terminal=false
Categories=Utility;Accessibility;
Keywords=dictation;speech;voice;transcription;
EOF
    command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q "$data/applications" || true

    say "${bold}Done.${reset} Open Voice to Prompt from your app menu or run: $launcher"
    if [ -n "${DISPLAY:-}" ]; then
        nohup "$launcher" > "$prefix/last-run.log" 2>&1 &
    fi
}

main() {
    case "$(uname -s)" in
        Darwin) install_mac ;;
        Linux) install_linux ;;
        *) fail "Voice to Prompt runs on Apple silicon Macs and x86-64 Linux." ;;
    esac
}

main "$@"

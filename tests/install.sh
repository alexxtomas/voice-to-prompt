#!/usr/bin/env bash
# Run install.sh as a brand-new Ubuntu user, the way `curl ... | bash` does.
# Disposable machines only: it creates a user, removes two libraries and installs packages.
# Usage: bash tests/install.sh [local|github]
#   local  (default) installs this checkout. github installs the published main branch.
set -uo pipefail
out=${WORKFLOW_AUDIT_ARTIFACTS:?}
source_kind=${1:-local}
exec > >(tee "$out/install.log") 2>&1
src=$PWD
results=()
check() { results+=("$1 $2"); echo "$1 $2"; }

head -2 /etc/os-release
git -C "$src" rev-parse HEAD 2>/dev/null || true
sudo env DEBIAN_FRONTEND=noninteractive apt-get update -qq
sudo env DEBIAN_FRONTEND=noninteractive apt-get install -qq -y xvfb xdotool imagemagick desktop-file-utils >/dev/null
# The installer has to add these back.
sudo env DEBIAN_FRONTEND=noninteractive apt-get remove -qq -y libportaudio2 libxcb-cursor0 >/dev/null 2>&1 || true

archive=""
if [ "$source_kind" = local ]; then
    name=$(basename "$src")
    tar -C "$(dirname "$src")" -czf /tmp/vtp-src.tar.gz \
        --exclude="$name/.venv" --exclude="$name/.artifacts" --exclude="$name/.git" "$name"
    chmod 644 /tmp/vtp-src.tar.gz
    archive=file:///tmp/vtp-src.tar.gz
    install_command="cat /tmp/vtp-install.sh | bash"
    cp "$src/install.sh" /tmp/vtp-install.sh && chmod 644 /tmp/vtp-install.sh
else
    install_command="curl -fsSL https://raw.githubusercontent.com/alexxtomas/voice-to-prompt/main/install.sh | bash"
fi

sudo useradd -m -s /bin/bash fresh
echo 'fresh ALL=(ALL) NOPASSWD:ALL' | sudo tee /etc/sudoers.d/fresh >/dev/null
# Hide a preinstalled uv so the installer fetches its own.
for tool in uv uvx; do
    [ -x "/usr/local/bin/$tool" ] && sudo mv "/usr/local/bin/$tool" "/usr/local/bin/$tool.hidden"
done

as_fresh() {
    sudo -u fresh -H env -i HOME=/home/fresh USER=fresh LANG=C.UTF-8 \
        PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
        XDG_SESSION_TYPE=x11 DISPLAY=:99 ${archive:+VTP_ARCHIVE=$archive} "$@"
}
window() { as_fresh timeout 60 xdotool search --sync --onlyvisible --name "Voice to Prompt" >/dev/null; }
screenshot() { as_fresh import -window root "/tmp/$1.png" && sudo cp "/tmp/$1.png" "$out/" && sudo chmod 644 "$out/$1.png"; }
quit_app() { sudo pkill -u fresh -f voice_to_prompt; sleep 2; }

sudo -u fresh Xvfb :99 -screen 0 1400x900x24 -ac >/tmp/xvfb.log 2>&1 &
sleep 1

echo "=== First install: $install_command"
as_fresh bash -c "$install_command"
[ $? -eq 0 ] && check PASS "first install" || { check FAIL "first install"; exit 1; }
dpkg-query -W -f='${Status}\n' libportaudio2 libxcb-cursor0 | grep -c "ok installed" | grep -qx 2 \
    && check PASS "system libraries installed" || check FAIL "system libraries installed"
as_fresh test -x /home/fresh/.local/bin/uv && check PASS "uv installed for the user" || check FAIL "uv installed for the user"
sudo desktop-file-validate /home/fresh/.local/share/applications/voice-to-prompt.desktop \
    && check PASS "desktop entry valid" || check FAIL "desktop entry valid"
window && check PASS "window opened after install" || check FAIL "window opened after install"
sleep 6
screenshot first-launch

echo "=== Update while the app runs"
as_fresh bash -c "$install_command"
[ $? -ne 0 ] && check PASS "update refused while running" || check FAIL "update refused while running"

echo "=== Update after quitting"
quit_app
as_fresh bash -c "$install_command"
[ $? -eq 0 ] && check PASS "update" || check FAIL "update"
window && check PASS "window opened after update" || check FAIL "window opened after update"

echo "=== Launch from the app menu entry"
quit_app
launcher=$(sudo grep '^Exec=' /home/fresh/.local/share/applications/voice-to-prompt.desktop | cut -d= -f2- | tr -d '"')
as_fresh bash -c "nohup '$launcher' >/dev/null 2>&1 &"
window && check PASS "app menu entry launch" || check FAIL "app menu entry launch"
quit_app

printf '%s\n' "${results[@]}" > "$out/summary.txt"
! grep -q FAIL "$out/summary.txt"

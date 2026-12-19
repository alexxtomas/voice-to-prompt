# Install Voice to Prompt

[README](../README.md) · [Troubleshooting](troubleshooting.md) · [Update or remove](maintenance.md)

## Before you start

You need a microphone, an internet connection for the first setup, and a supported desktop. The download sizes cover the default model weights. Allow extra space for Python and the app dependencies.

| Desktop | Default model | Model download | Default shortcut |
| --- | --- | ---: | --- |
| Apple silicon Mac (M1 or later) with macOS 14 or later | Transcribe 2B | 2.57 GB | `Command+Shift+Space` |
| x86-64 Linux with an X11 session | Transcribe 2 Nano | 912 MB | `Ctrl+Alt+Space` |

The project does not support Intel Macs, Windows, or native Wayland shortcuts. The Linux steps target Ubuntu 24.04 Desktop.

## One-command install

Open **Terminal** on a Mac, or a terminal in your Linux desktop session, and run:

```sh
curl -fsSL https://raw.githubusercontent.com/alexxtomas/voice-to-prompt/main/install.sh | bash
```

Run the same command again to update. Quit Voice to Prompt first: the installer stops if the app is running.

[install.sh](../install.sh) is short. Read it before you run it if you prefer. It does the following:

| Step | macOS | Linux |
| --- | --- | --- |
| Check the system | Apple silicon, macOS 14 or later, Xcode Command Line Tools. If the tools are missing, it opens the macOS installer dialog and asks you to run the command again. | x86-64. Warns on Wayland. On Debian and Ubuntu, installs missing audio and Qt libraries with `sudo apt-get`. |
| Get Python | Installs [uv](https://docs.astral.sh/uv/) in `~/.local/bin` if it is missing. uv installs Python 3.12. | Same. |
| Get the code | Downloads the latest `main` from GitHub into a temporary folder. | Downloads it into `~/.local/share/voice-to-prompt/app`. |
| Install | Runs [Install.command](../Install.command). It builds **Voice to Prompt.app** in `~/Applications` and keeps its Python environment in `~/Library/Application Support/Voice to Prompt`. | Creates the environment in `~/.local/share/voice-to-prompt/venv`, the `~/.local/bin/voice-to-prompt` command and an app menu entry. |
| Start | Opens the app. | Opens the app when a display is available. |

The installer does not download a speech model. The app asks you to download one the first time you open it.

If you use a Developer ID certificate, set `VTP_SIGNING_TEAM` before the command to [keep Mac permissions across updates](maintenance.md#keep-mac-permissions-across-updates).

Continue with [your first dictation](../README.md#your-first-dictation).

## Install from source on macOS

Use these steps to build a Git checkout, for example to test a change.

1. Open **Terminal**. If you have not installed the Xcode Command Line Tools, run this command.

   ```sh
   xcode-select --install
   ```

   Finish the installation in the macOS dialog. The tools include Git and the C compiler. If macOS says the tools are already installed, continue.

2. If you do not have `uv`, run the [official installer](https://docs.astral.sh/uv/getting-started/installation/#standalone-installer).

   ```sh
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

   Open a new Terminal window. Run `uv --version` to check that the shell can find `uv`.

3. Get the source code.

   ```sh
   git clone https://github.com/alexxtomas/voice-to-prompt.git
   cd voice-to-prompt
   ```

4. Double-click **Install.command** in Finder, or run it from the project folder.

   ```sh
   ./Install.command
   ```

   The installer builds **Voice to Prompt.app** in your **Applications** folder and registers it with macOS. The app includes its code and artwork. Its Python environment stays in `~/Library/Application Support/Voice to Prompt`. Keep that folder and the Python installation managed by `uv`. You can move or remove the source folder.

   The default install uses an ad hoc signature, so macOS may ask for permissions again after a rebuild. With a Developer ID Application certificate, you can [keep the same signing identity across updates](maintenance.md#keep-mac-permissions-across-updates).

5. Press `Command+Space` and search for **Voice to Prompt**. If indexing is still in progress, open the app directly.

   ```sh
   open "$HOME/Applications/Voice to Prompt.app"
   ```

   Click the Dock icon to bring back the window after closing it. To keep the icon there, use **Options → Keep in Dock**.

## Install from source on Linux

1. Open a terminal in your desktop session. Check the processor and the session type.

   ```sh
   uname -m
   echo "$XDG_SESSION_TYPE"
   ```

   Expect `x86_64` and `x11`. If you see `wayland`, sign out and choose an Xorg session at the login screen.

2. On Ubuntu 24.04, install Git, curl, the audio libraries, and the Qt display libraries.

   ```sh
   sudo apt-get update
   sudo apt-get install -y git curl libportaudio2 libasound2-plugins \
       libxcb-cursor0 libxkbcommon-x11-0 libgl1 libegl1
   ```

3. If you do not have `uv`, run the [official installer](https://docs.astral.sh/uv/getting-started/installation/#standalone-installer).

   ```sh
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

   Open a new terminal. Run `uv --version` to check the installation.

4. Get the source code.

   ```sh
   git clone https://github.com/alexxtomas/voice-to-prompt.git
   cd voice-to-prompt
   ```

5. Start the app from the folder that contains `pyproject.toml`.

   ```sh
   uv run --frozen python -m voice_to_prompt
   ```

   On the first run, `uv` creates `.venv` and installs the dependencies. The **Dictation** screen opens. Keep the terminal open while you dictate. Use the same command for later launches.

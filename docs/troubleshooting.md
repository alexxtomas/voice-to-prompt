# Troubleshoot Voice to Prompt

## The terminal cannot find uv

1. Open a new terminal after you install `uv`.
2. Run `uv --version`.
3. If the shell still reports `command not found`, try `"$HOME/.local/bin/uv" --version`.
4. If that command works, run `export PATH="$HOME/.local/bin:$PATH"` in the current terminal. Otherwise, follow the [uv installation instructions](https://docs.astral.sh/uv/getting-started/installation/).

## The build cannot find the project

Run `ls pyproject.toml uv.lock scripts/build_mac.py` in the terminal. If a file is missing, open the folder that contains the complete source code. Run the [one-command installer](install.md#one-command-install) again, or repeat the [source installation steps](install.md#install-from-source-on-macos) for your system.

## The Mac launcher cannot find Python

The installer records the paths to the Python environment and library. If you removed the environment or replaced Python, [rebuild the launcher](maintenance.md#rebuild-the-mac-launcher).

## Spotlight or the Dock cannot open the window

Open `~/Applications/Voice to Prompt.app` in Finder. If an old copy is running, choose **Show Voice to Prompt** from its menu bar icon to recover any unsaved text. Choose **Quit** before launching the new copy. Replace an outdated Dock shortcut by dragging the installed app to the Dock.

## Linux reports a Qt platform error

1. Run `echo "$XDG_SESSION_TYPE"` in a terminal on the desktop. For global shortcuts, use an X11 session.
2. If the message mentions `xcb`, install the [Ubuntu runtime libraries](install.md#install-from-source-on-linux).
3. Start the app again in the same desktop session.

## The model download stops

1. Check your internet connection and the available disk space. Leave room for the [model weights](reference.md#models) and the supporting files.
2. If you set `HF_HUB_OFFLINE` in your shell, run `unset HF_HUB_OFFLINE` before you start the download.
3. On **Dictation**, click **Retry** or **Download model**.
4. If the app stops while it loads the model, select **Transcribe 2 Nano** under **Settings** and **Cohere model**.

## The app cannot hear you

1. Connect the microphone before you open Voice to Prompt.
2. On macOS, open **System Settings**, then **Privacy & Security**, then **Microphone**. Allow **Voice to Prompt**.
3. In the app, open **Settings**. Select the input under **Microphone**.
4. Return to **Dictation**. Click **Start dictation** and speak. Check that the waveform moves.
5. If the waveform stays flat, check the input level and mute switch in your system sound settings.

## Short phrases appear in the wrong language

Under **Settings**, change **Language** to the language you speak. Try the phrase again. Return to **Auto-detect** when you want to switch languages between recordings.

## The shortcut does not work

1. Wait until the app shows **Start dictation**.
2. Click the pencil next to **Shortcut**. If the app reports a conflict, try a different combination.
3. On a Mac, select **Fn** or **⌥ Option** directly to use one key. Hold the key until **Listening** appears, or double-tap it for hands-free dictation.
4. If the Globe key changes the input language or opens the emoji picker, open **System Settings**, then **Keyboard**. Set the [Globe key action](https://support.apple.com/en-kz/guide/mac-help/-kbdm162/mac) to **Do Nothing**.
5. If a Mac shortcut works only inside Voice to Prompt, click **Enable in other apps**. Grant **Accessibility** access to **Voice to Prompt**.

## Text does not appear in the other app

1. Click the intended field and press `Command+V` on macOS or `Ctrl+V` on Linux. Some editors use a different paste shortcut.
2. If the clipboard has changed, choose **Copy latest transcript** from the menu bar or tray icon. For an older entry, open **Recent dictations** and click **Copy transcript**.
3. On macOS, check **System Settings**, then **Privacy & Security**, then **Accessibility**. Confirm that **Voice to Prompt** has access.
4. Try again in a blank document. Keep the cursor in the same field until the text appears.

Avoid password fields. On Linux, switching fields within one window can send text to the wrong field.

On Mac, **No text field at start** or **No text field at finish** means the app could not confirm an editable field at that point. **Focus changed** means the destination changed. **Paste sent** means the app sent Command+V, though the receiving editor may still ignore it.

To check the installed Mac app without recording or sending keys, run this command in Terminal and click the intended editor within five seconds.

```sh
sleep 5 && "$HOME/Applications/Voice to Prompt.app/Contents/MacOS/Voice to Prompt" --check-focus
```

Look for `Match: True`. The check prints timing, field detection and the macOS role, without reading the text in the editor.

If the problem continues, [report a reproducible issue](../CONTRIBUTING.md#report-a-bug).

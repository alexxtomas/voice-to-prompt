# Update or remove Voice to Prompt

## Quit the app

1. Copy any transcripts you want to keep. The app clears the list when you quit.
2. If the menu bar or system tray shows Voice to Prompt, choose **Quit** from its menu. Otherwise, close the app window.

## Update with the installer

If you installed with the [one-command installer](install.md#one-command-install), [quit the app](#quit-the-app) and run the same command again.

```sh
curl -fsSL https://raw.githubusercontent.com/alexxtomas/voice-to-prompt/main/install.sh | bash
```

The installer downloads the latest `main`, reuses the cached dependencies and replaces the app. Your settings, insights and downloaded models stay in place. With the default ad hoc signature, macOS may ask for Microphone and Accessibility access again. To avoid that, [keep Mac permissions across updates](#keep-mac-permissions-across-updates).

## Update a Git checkout

1. [Quit the app](#quit-the-app).
2. Open a terminal in the folder that contains `pyproject.toml`.
3. If you have local changes, save them before you update. Run the following command to get the latest commit.

   ```sh
   git pull --ff-only
   ```

4. On macOS, [rebuild the launcher](#rebuild-the-mac-launcher). On Linux, run `uv run --frozen python -m voice_to_prompt`.

## Update a ZIP installation

1. [Quit the app](#quit-the-app).
2. Extract the new source archive into a separate folder.
3. Follow the [source installation steps](install.md#install-from-source-on-macos) in the new folder. Skip the clone step.
4. Test a dictation before you remove the old folder. Keep a copy of any files you changed.

## Rebuild the Mac launcher

1. Open Terminal in the project folder.
2. Run the build command.

   ```sh
   ./Install.command
   open "$HOME/Applications/Voice to Prompt.app"
   ```

3. If macOS asks for permissions again, [check the microphone and Accessibility settings](troubleshooting.md).

## Keep Mac permissions across updates

If you have a **Developer ID Application** certificate and its private key in your Mac login keychain, sign the first installation or migrate an existing ad hoc installation. Run these commands in Terminal on the Mac. Replace `YOURTEAMID` with the ten-character team ID in parentheses on the **Developer ID Application** line.

```sh
security find-identity -v -p codesigning
VTP_SIGNING_TEAM=YOURTEAMID ./Install.command
```

With the one-command installer, pass the team to `bash` instead.

```sh
curl -fsSL https://raw.githubusercontent.com/alexxtomas/voice-to-prompt/main/install.sh | VTP_SIGNING_TEAM=YOURTEAMID bash
```

Signing needs internet access for Apple's secure timestamp. The first switch from an ad hoc signature may require you to grant Microphone and Accessibility again. If automatic paste still fails, remove the old entry in **System Settings → Privacy & Security → Accessibility**, add `~/Applications/Voice to Prompt.app` and enable it.

For later updates, leave the installed app in place and run `./Install.command` or the one-command installer as usual. The installer reads the team from the existing app and checks that the new build satisfies its signing requirement before replacing it. You can renew the certificate under the same team. If signing fails, check your keychain and network connection, then retry. If you remove the app completely, specify the team again on the next installation.

## Remove the app

1. [Quit the app](#quit-the-app).
2. On macOS, remove Voice to Prompt from **Accessibility** in **System Settings** under **Privacy & Security**.
3. On macOS, move `~/Applications/Voice to Prompt.app` and `~/Library/Application Support/Voice to Prompt` to the Trash.
4. On Linux, if you used the one-command installer, remove its files.

   ```sh
   rm -rf ~/.local/share/voice-to-prompt ~/.local/bin/voice-to-prompt \
       ~/.local/share/applications/voice-to-prompt.desktop
   ```

5. If you installed from source, back up files you changed in the project folder. Move the folder to the Trash. The folder includes the virtual environment and any launcher you built there.
6. To reclaim space, review the [Hugging Face cache](https://huggingface.co/docs/huggingface_hub/guides/manage-cache). Remove only [models](reference.md#models) that you no longer need. Other applications can share the same cache.

These steps leave the system preferences, `uv`, and its Python installation in place.

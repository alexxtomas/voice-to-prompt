# Contribute to Voice to Prompt

## Report a bug

1. Check the [troubleshooting guide](docs/troubleshooting.md).
2. Reproduce the problem with a short, nonprivate phrase in a blank document.
3. [Open an issue](https://github.com/alexxtomas/voice-to-prompt/issues/new). Include your operating system, processor, model, language setting, and steps to reproduce the problem.
4. Describe what you expected and what happened. For shortcut bugs, include the keys and the app that had focus. On Linux, include the output of `echo "$XDG_SESSION_TYPE"`.

Remove private text, account names, and file paths from screenshots and logs before you share them.

## Test a change

1. Fork the [repository](https://github.com/alexxtomas/voice-to-prompt) and clone your fork.
2. Follow the [source installation steps](docs/install.md#install-from-source-on-macos) for your system in your checkout. Skip the clone step.
3. Create a branch with `git switch -c my-change`.
4. Run `uv run --frozen python -m voice_to_prompt` to test the interface. On macOS, use the built launcher to test microphone and Accessibility permissions.
5. Check [dictation in a separate editor](README.md#dictate-into-any-app). Test the affected workflow below.

### Check Mac shortcuts and Spanish dictation

Download **Transcribe 2B** in the app first. Run these commands from the project root.

```sh
uv sync --managed-python --frozen
QT_QPA_PLATFORM=offscreen HF_HUB_OFFLINE=1 \
	.venv/bin/python -u -m tests.mac_shortcuts .artifacts/mac-shortcuts
```

Look for `PASS` lines for both shortcuts after restart. Inspect the screenshots in `.artifacts/mac-shortcuts`. The test uses private preferences and simulated keyboard events. It downloads a [public Spanish sample](https://huggingface.co/datasets/hf-internal-testing/dummy-audio-samples) on the first run. It does not record your microphone or type into another app.

### Check the Mac installation and long dictations

After running `./Install.command`, run `bash tests/mac_install.sh` to check the signature, Spotlight indexing and offline worker. Run `.venv/bin/python -m tests.mac_reopen .artifacts/reopen.json` to exercise the native Cocoa reopen event with an offscreen widget. Create the output directory first.

To check [Developer ID signing](docs/maintenance.md#keep-mac-permissions-across-updates), run `VTP_SIGNING_TEAM=YOURTEAMID bash tests/mac_signing.sh` with your team ID and a synced Python environment. The script builds temporary copies, migrates an ad hoc signature, verifies an update with changed resources and checks that an attempt to switch teams leaves the app intact. Save the output with the two code hashes and the signing requirement.

Follow the [long dictation replay](benchmarks/long-dictation.md) to check held and double-tapped shortcuts, cancellation, clipboard delivery and timing. The replay compares complete transcripts with the same model processing the entire recording at once.

To check Smart, cache both models on the Mac and use the same public clips as the long dictation replay. Run the following command with a fresh output directory.

```sh
QT_QPA_PLATFORM=offscreen HF_HUB_OFFLINE=1 \
    .venv/bin/python -u -m tests.mac_dictation .artifacts/fleurs .artifacts/smart --smart
```

The test simulates memory pressure and advances the recovery interval. It uses both MLX models, a private clipboard and a six-second Spanish recording. Check the printed process memory readings, `timing.jsonl` and `smart.png`. The first dictation after each switch deliberately overlaps model loading.

### Check English and Spanish on Linux

Install `curl` and `ffmpeg` first. The script downloads public speech samples and model files. It then restarts the transcription process offline.

```sh
uv sync --frozen
mkdir -p .artifacts/speech
WORKFLOW_AUDIT_ARTIFACTS="$PWD/.artifacts/speech" bash tests/speech.sh nano
```

Check `.artifacts/speech/speech.log` for `PASS nano offline`. Inspect the transcripts in `.artifacts/speech/responses.jsonl`. To test the larger model, replace `nano` with `full` and use a separate output folder.

### Check the one-command installer

[tests/install.sh](tests/install.sh) runs [install.sh](install.sh) as a new user on Ubuntu, the way `curl | bash` does. It checks the system libraries, uv, the app menu entry, the first window, an update while the app runs, an update after quitting and a launch from the menu entry. Use a disposable machine: the script creates a user, removes two libraries and installs packages.

```sh
mkdir -p .artifacts/install
WORKFLOW_AUDIT_ARTIFACTS="$PWD/.artifacts/install" bash tests/install.sh local
```

Pass `github` instead of `local` to install the published `main` branch. Check `summary.txt` and `first-launch.png` in the output folder.

Run [the full X11 desktop script](tests/desktop.sh) only in a disposable Ubuntu environment. The script installs system packages, replaces `~/.asoundrc`, and changes the default audio source.

### Record the README demo

[scripts/demo](scripts/demo) records the GIF at the top of the README with the real app, shortcut, model and paste. A PulseAudio monitor plays a spoken prompt as the microphone. Run `record.sh` on a disposable Ubuntu 24.04 machine, because it installs packages and changes audio and font settings. Then build the GIF on any machine with ffmpeg and Google Chrome.

```sh
mkdir -p .artifacts/demo
WORKFLOW_AUDIT_ARTIFACTS="$PWD/.artifacts/demo" bash scripts/demo/record.sh
bash scripts/demo/gif.sh .artifacts/demo
```

`record.sh` fails unless the transcript reaches the browser. Check `timeline.json` for the transcript and timings.

### Repeat the Apple M4 benchmark

On an Apple silicon Mac, download both models in the app. Quit the app to release the memory that the model uses. Run these commands from the project root.

```sh
uv run --frozen python -m scripts.fleurs .artifacts/fleurs
uv run --frozen python -m scripts.compare .artifacts/fleurs .artifacts/m4
```

Compare the summaries in `.artifacts/m4/full.json` and `.artifacts/m4/nano.json` with the [published results](benchmarks/apple-m4.md). The matching `.jsonl` files contain the measurements for each recording.

## Submit a change

1. Review the diff. Exclude recordings, model downloads, and personal transcripts.
2. Push the branch to your fork.
3. Open a pull request against `main`. Describe the problem, your change, and the checks you ran. Include a screenshot for visible changes.

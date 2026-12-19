# Dictation reference

[README](../README.md) · [Install](install.md) · [Troubleshooting](troubleshooting.md)

## Settings

Voice to Prompt saves the following settings between sessions.

| Control | Default | Behavior |
| --- | --- | --- |
| **Microphone** | **System default** | Captures one channel of audio from the selected input. |
| **Language** | **Auto-detect** | Detects the language for each recording. A fixed language helps with clips shorter than four seconds. |
| **Cohere model** | **Transcribe 2B** on macOS, **Transcribe 2 Nano** on Linux | Loads one model at a time. The previous download stays in the cache. |
| **Start tone** (Mac) | On | Plays a brief cue when the microphone starts. |
| **Pace history** | On | Saves numeric summaries for 30 days on this device. |
| **Transcript style** | **Clean** | **Clean** removes fillers and repetitions. **Verbatim** keeps them. |

The language menu includes Arabic, Mandarin Chinese, Dutch, English, French, German, Greek, Italian, Japanese, Korean, Polish, Portuguese, Spanish, and Vietnamese.

## Models

The links open the model cards on Hugging Face. Sizes refer to the weights. Tokenizers and configuration files require additional space.

| System | Model | Weights | Inference |
| --- | --- | ---: | --- |
| macOS | [Transcribe 2B](https://huggingface.co/mlx-community/cohere-transcribe-2.0-8bit) | 2.57 GB | MLX, 8-bit |
| macOS | [Transcribe 2 Nano](https://huggingface.co/mlx-community/cohere-transcribe-2.0-nano-8bit) | 565 MB | MLX, 8-bit |
| Linux | [Transcribe 2](https://huggingface.co/CohereLabs/cohere-transcribe-2.0) | 4.3 GB | PyTorch on the CPU |
| Linux | [Transcribe 2 Nano](https://huggingface.co/CohereLabs/cohere-transcribe-2.0-nano) | 912 MB | PyTorch on the CPU |

On the [Apple M4 benchmark](../benchmarks/apple-m4.md), 2B made fewer word errors in English and Spanish. Nano returned text sooner. The benchmark excludes microphone capture, model startup, and paste time.

On macOS, download each model once, then choose **Settings → Cohere model → Smart · 2B or Nano**. Smart uses 2B under normal memory pressure and switches to Nano when macOS reports a warning or critical pressure. The app checks every ten seconds between dictations. It waits for three minutes of normal pressure without a dictation before switching back to 2B. The sidebar shows which model is active. Selecting either model directly turns off switching.

Smart only uses local downloads. With one available model, it uses that model. A dictation started while a model is loading can take longer. If you prefer consistent speed, select **Transcribe 2 Nano**.

Hover over the model name in the sidebar to see the last successful dictation's audio length and time spent finishing capture, waiting for text and delivering it. Delivery ends when the app sends the paste command or finishes copying. It excludes time the receiving app takes to display the text. These timings stay in memory until you quit.

On macOS, the app transcribes long recordings while you speak. It uses the same model and searches for a quiet 100 ms interval between 30 and 35 seconds into each segment. Only the completed transcript is copied.

The [model definitions](../voice_to_prompt/models.py) pin each download to a specific revision. The app checks for the required files and the expected weight file size before it loads a model.

## Shortcut

Hold the shortcut to record and release to finish. Two quick taps start hands-free recording. Tap once to finish. A single short tap while idle does nothing. The window buttons still start and finish a recording with one click each. A recording ends automatically after five minutes.

| Action | macOS | Linux on X11 |
| --- | --- | --- |
| Default shortcut | `Command+Shift+Space` | `Ctrl+Alt+Space` |
| Single modifier | `Fn` or either `Option` key | Unsupported |
| Combination | `Command`, `Option`, or `Control` with a key | `Ctrl`, `Alt`, or `Super` with a key |
| Cancel an edit or a recording in the active app window | `Esc` | `Esc` |
| Reserved for paste | `Command+V` | `Ctrl+V` |

Holding Fn for about 120 ms starts recording. Other shortcuts use about 165 ms. The Mac app also registers Escape during external recording when the key is available. If another app owns it, use **Cancel recording** in the menu bar. For hands-free mode, press again within 350 ms of the first release. Using a modifier in a combination before recording starts cancels that tap. The shortcut editor also accepts function keys `F1` through `F19` if the system makes them available.

The app can run in the background when a system tray is available. The tray menu includes **Show Voice to Prompt**, **Copy latest transcript**, **Cancel recording**, and **Quit**.

## Recent dictations

The newest transcript appears first. **Search transcripts** filters the list by text. Each transcript supports direct edits, **Copy transcript**, and **Delete transcript**.

**This session** counts the original words, speaking time, and completed dictations. Editing or deleting a transcript leaves the totals unchanged.

## Insights

The app estimates words per minute using the original transcript and time from the first to the last audible activity, including internal pauses. It looks for quiet intervals of at least 0.7 seconds in 20 ms frames. Background noise, automatic cleanup of the text and microphone gain can affect the estimate. The chart excludes recordings with audio loss, fewer than five words, less than ten seconds between audible endpoints or Chinese and Japanese script.

The chart shows up to 30 recent eligible dictations from the past 30 calendar days, oldest first. Hover over a bar for its date, pace and pause count. The dashed line marks the median of the displayed bars. The percentage counts all earlier eligible dictations in the period with a strictly lower rounded pace than the latest. It appears after five earlier samples. Different languages and tasks share the same personal history.

**One-minute practice** uses the current model in Verbatim mode, independent of the normal transcript style. It looks for common hesitation sounds such as “eh”, “um” and “mmm”. The estimate depends on what the model transcribes. It does not interpret context, score the quality of an explanation or count every discourse marker as a filler. You can finish early or press Esc in the window to discard the attempt.

## Privacy and storage

| Data | Where it goes |
| --- | --- |
| Audio | The app sends mono audio at 16 kHz to a local process in memory. The app does not upload audio or save recordings. |
| Transcripts | The session holds the text in memory until you delete the entry or quit. Closing the window can leave the app running. |
| Clipboard | Copy actions and all completed dictations in other apps replace the clipboard, even when automatic paste is skipped. Clipboard managers and device sync can retain the text after you quit. |
| Preferences | Qt saves the shortcut and settings in the operating system's preference store. |
| Insights | Local preferences store a day, word count, estimated duration and pause count for each eligible dictation. Old entries are pruned on load, viewing or recording. Disabling collection leaves current entries available. Choose **Clear history** and confirm to remove them. Practice results stay in memory only. |
| Model files | The Hugging Face cache retains downloads across sessions. Other apps can share the same files. |

On macOS, **Microphone** permits recording. **Accessibility** permits global modifier taps and automatic paste. The app checks the focused element and skips fields that macOS identifies as secure.

On X11, the app checks the focused window. It cannot detect a change between fields in the same window. Automatic paste uses the standard paste shortcut of the operating system.

## Third-party licenses

The [MIT license](../LICENSE) covers the project code. The bundled Phosphor icons retain their [MIT notice](../voice_to_prompt/assets/phosphor/LICENSE). The [model cards](#models) list Apache License 2.0 for the separately downloaded weights. The packages in [uv.lock](../uv.lock) retain their own licenses.

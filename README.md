<div align="center">

<img src="docs/logo.png" width="104" alt="Voice to Prompt app icon">

# Voice to Prompt

### Talk instead of typing. In any app. 100% on your computer.

Hold a key, speak, release. Your words appear wherever your cursor is: ChatGPT, Claude, Cursor, Slack, Gmail, your editor or your terminal.<br>
Free and open source, powered by [Cohere Transcribe 2](https://huggingface.co/collections/CohereLabs/cohere-transcribe-20) running locally on your Mac or Linux PC.<br>
**No cloud. No account. No subscription.**

[![MIT license](https://img.shields.io/badge/license-MIT-c8603b?style=flat-square)](LICENSE)
[![macOS 14+ on Apple silicon](https://img.shields.io/badge/macOS-14%2B%20·%20Apple%20silicon-282522?style=flat-square&logo=apple&logoColor=white)](docs/install.md)
[![Linux x86-64](https://img.shields.io/badge/Linux-x86--64%20·%20X11-282522?style=flat-square&logo=linux&logoColor=white)](docs/install.md)
[![Works offline](https://img.shields.io/badge/works-100%25%20offline-3f8a5a?style=flat-square)](#private-by-design)
[![GitHub stars](https://img.shields.io/github/stars/alexxtomas/voice-to-prompt?style=flat-square&color=c8603b&logo=github)](https://github.com/alexxtomas/voice-to-prompt/stargazers)

[**Install**](#install-in-one-line) · [How it works](#how-it-works) · [Compare](#how-it-compares) · [Benchmarks](#benchmarks) · [Privacy](#private-by-design) · [FAQ](#faq)

<br>

<img src="docs/demo.gif" alt="Holding Ctrl+Alt+Space, a spoken prompt is transcribed on the computer and pasted into a browser text box about one second after release" width="100%">

<sub>Real recording, in real time: the app transcribes a spoken prompt with Transcribe 2 Nano on a Linux CPU and pastes it into a browser text box. The voice is text-to-speech played into a virtual microphone. <a href="scripts/demo">Recording scripts</a>.</sub>

</div>

<br>

## Install in one line

Open **Terminal** and paste:

```sh
curl -fsSL https://raw.githubusercontent.com/alexxtomas/voice-to-prompt/main/install.sh | bash
```

That's it. The script sets up Python with [uv](https://docs.astral.sh/uv/), installs the app and opens it. Run it again any time to update.

| | Requirements | Default model |
| --- | --- | --- |
| 💻 **macOS** | Apple silicon (M1 or later), macOS 14+ | Transcribe 2B · 2.57 GB |
| 🐧 **Linux** | x86-64, X11 session (Ubuntu 24.04 tested) | Transcribe 2 Nano · 912 MB |

> [!TIP]
> On a brand-new Mac, the installer first asks you to install Apple's free Command Line Tools. Click **Install** in the dialog, then run the command again.

[What the installer does](docs/install.md#one-command-install) · [Install from source](docs/install.md#install-from-source-on-macos) · [Update or uninstall](docs/maintenance.md)

## Why Voice to Prompt

You talk much faster than you type, and AI tools give better answers when you give them context. Typing three paragraphs of context is a chore. Saying them takes a minute.

<table>
<tr>
<td width="33%" valign="top">

### 🔒 Private by design
Your voice never leaves your computer. The app does not upload audio, save recordings, ask for an account or send telemetry.

</td>
<td width="33%" valign="top">

### ⚡ Fast, even for long rambles
**325 ms** median from audio to text on an Apple M4. On a Mac, three minutes of speech pastes **0.57 s** after you let go, because the app transcribes while you talk.

</td>
<td width="33%" valign="top">

### 💸 Free forever
MIT license. No subscription, no word limits, no trial, no API key. Fork it, ship it, change it.

</td>
</tr>
<tr>
<td valign="top">

### 🎯 Top-tier accuracy
[Cohere Transcribe 2](https://huggingface.co/CohereLabs/cohere-transcribe-2.0) ranks among the most accurate open speech models. **3.1%** word error rate in English and **1.6%** in Spanish in our tests.

</td>
<td valign="top">

### 🧹 Clean text, 14 languages
**Clean** mode drops the "um", "uh" and false starts, so your prompt reads like you typed it. Auto-detects English, Spanish, French, German, Japanese, Chinese and 8 more.

</td>
<td valign="top">

### 📈 Know your pace
**Insights** charts your words per minute and pauses. A one-minute practice mode helps you explain things more clearly.

</td>
</tr>
</table>

## How it works

<img src="docs/how-it-works.png" alt="Hold your shortcut, speak, the audio is transcribed on your computer by Cohere Transcribe 2, and the text is pasted where your cursor is" width="100%">

| Gesture | What happens |
| --- | --- |
| **Hold** the shortcut | Records while you hold it. Release to paste. |
| **Double-tap** the shortcut | Hands-free recording. Tap once to finish. |
| **Esc** | Cancels the recording. On Linux, only while the app window has focus. |

The default shortcut is `Command+Shift+Space` on macOS and `Ctrl+Alt+Space` on Linux. On a Mac you can use a single key such as **Fn** or **⌥ Option**.

Under the hood, Apple silicon Macs run 8-bit [MLX](https://github.com/ml-explore/mlx) builds of the model, and Linux runs it with PyTorch on the CPU. On macOS, the app transcribes long recordings in segments of about 30 seconds while you speak. Optional **Smart** mode switches from Transcribe 2B to Nano when macOS reports memory pressure, and back again when it eases.

## How it compares

|  | **Voice to Prompt** | Wispr Flow | Superwhisper | Willow | Aqua Voice | macOS Dictation |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Price** | **Free** | $15/mo | $8.49/mo for Pro | $15/mo for Pro | $12/mo after 2,000 words | Free |
| **Your voice stays on your computer** | ✅ Always | ❌ Cloud only | ⚠️ With local models | ⚠️ Cloud by default | ❌ Cloud only | ⚠️ Some languages |
| **Works offline** | ✅ | ❌ | ✅ Local models | ⚠️ Offline Mode | ❌ | ⚠️ Some languages |
| **No account needed** | ✅ | ❌ | ✅ | ❌ | ❌ | ✅ |
| **Open source** | ✅ MIT | ❌ | ❌ | ❌ | ❌ | ❌ |
| **Unlimited dictation, free** | ✅ | ❌ Weekly limit | ⚠️ Local Whisper only | ⚠️ Lighter model only | ❌ | ✅ |
| **Speech model** | Cohere Transcribe 2, open weights | Canto-2, closed | Whisper, Parakeet or cloud | Frontier, closed | Avalon, closed | Apple |

Wispr Flow says its ["transcription always occurs on the cloud"](https://wisprflow.ai/data-controls). With Voice to Prompt, nothing you say leaves your computer, because there is no server to send it to.

Cohere Transcribe 2 is the most accurate open-weight model that isn't an ensemble on the [Hugging Face Open ASR Leaderboard](https://huggingface.co/spaces/hf-audio/open_asr_leaderboard) (December 18, 2026). Its weights are Apache 2.0.

<sub>Checked on December 19, 2026 against each vendor's site: [Wispr Flow](https://wisprflow.ai/pricing), [Superwhisper](https://superwhisper.com/docs/billing/plans.md), [Willow](https://willowvoice.com/pricing), [Aqua Voice](https://aquavoice.com/pricing), [Apple](https://support.apple.com/guide/mac-help/use-dictation-mh40584/mac). Prices are monthly billing in USD. Something out of date? [Open an issue](https://github.com/alexxtomas/voice-to-prompt/issues/new).</sub>

## Benchmarks

Measured on a 10-core Apple M4 with 16 GB of memory, using 200 English and Spanish clips from [Google FLEURS](https://huggingface.co/datasets/google/fleurs). Lower error rates and times are better.

| Model | English WER | Spanish WER | Median time to text | Audio transcribed per second |
| --- | ---: | ---: | ---: | ---: |
| **Transcribe 2B** (Mac default) | **3.09%** | **1.57%** | 325 ms | 29.9 s |
| **Transcribe 2 Nano** | 4.25% | 2.27% | **117 ms** | **84.2 s** |

On macOS, long dictations stay fast because the app transcribes while you talk:

| Speech length | Wait after release, without streaming | **Wait after release, Voice to Prompt** |
| --- | ---: | ---: |
| 2 minutes (249 words) | 4.95 s | **0.91 s** |
| 3 minutes (376 words) | 6.46 s | **0.57 s** |

[Full method and raw data](benchmarks/apple-m4.md) · [Long dictation test](benchmarks/long-dictation.md)

## Private by design

| | What happens |
| --- | --- |
| 🎙️ **Audio** | Sent to a local process in memory. Never uploaded, never saved to disk. |
| 📝 **Transcripts** | Kept in memory until you delete them or quit. |
| 🔐 **Password fields** | Skipped. On macOS the app won't paste into fields the system marks as secure. |
| 📊 **Insights** | Only numbers (date, word count, duration, pauses) for 30 days. Clear them any time. |
| 🌐 **Network** | Used once to download the model from Hugging Face, pinned to a specific revision. After that the app runs offline. |

[Everything the app stores](docs/reference.md#privacy-and-storage)

## Your first dictation

1. Open **Voice to Prompt** and click **Download model**. It's a one-time download.
2. Click **Start dictation**, allow microphone access, and say something.
3. Click **Finish dictation**. Your text appears under **Recent dictations**.

<p align="center">
<img src="docs/dictation.png" width="49%" alt="Dictation screen with the shortcut, session stats and recent dictations">
<img src="docs/insights.png" width="49%" alt="Insights screen with words per minute and a one-minute practice">
</p>

## Dictate into any app

1. On macOS, click **Enable in other apps** and turn on **Voice to Prompt** under **System Settings → Privacy & Security → Accessibility**.
2. Click into any text field: a chat box, an email, your code editor.
3. Hold your shortcut, speak, and release. The text is pasted where your cursor is.

<p align="center"><img src="docs/listening.png" width="440" alt="Listening overlay with elapsed time, live microphone level and the release hint"></p>

Dictating into another app replaces your clipboard, so the latest transcript is always one paste away. If nothing appears, see [troubleshooting](docs/troubleshooting.md#text-does-not-appear-in-the-other-app).

## FAQ

<details>
<summary><b>Is it really free? What's the catch?</b></summary>

There is none. The code is MIT-licensed, and the Cohere Transcribe 2 weights are released under Apache 2.0. Nothing is metered because nothing runs on a server.
</details>

<details>
<summary><b>Does it work without internet?</b></summary>

Yes. You need a connection to install the app and download a model once. After that, dictation works offline, on a plane or behind a firewall.
</details>

<details>
<summary><b>Which apps does it work with?</b></summary>

Any app where you can paste text: ChatGPT, Claude, Cursor, VS Code, Slack, Notion, Gmail, Google Docs, your terminal. The app copies the transcript and sends the standard paste shortcut.
</details>

<details>
<summary><b>How much disk space and memory does it need?</b></summary>

On a Mac, plan for about 850 MB of app dependencies plus 2.57 GB for Transcribe 2B or 565 MB for Nano. On Linux, about 1.2 GB of dependencies plus 912 MB for Nano. The benchmarks ran on a 16 GB Apple M4. On a Mac with 8 GB, **Transcribe 2 Nano** or **Smart** in **Settings** leaves more memory for your other apps.
</details>

<details>
<summary><b>How is it different from Handy or VoiceInk?</b></summary>

They're great open-source projects too, and both can run Cohere Transcribe 2. Voice to Prompt focuses on dictating prompts: on a Mac it starts transcribing while you're still talking, so long dictations paste almost as soon as you let go. It also has **Insights** to track your speaking pace and a one-minute practice mode. **Smart** mode switches models under memory pressure, and every model download is pinned and checked. It's MIT-licensed with no paid build.
</details>

<details>
<summary><b>Windows? Intel Macs? Wayland?</b></summary>

Not yet. The app supports Apple silicon Macs and x86-64 Linux. On Wayland the window works, but the global shortcut needs an X11 session. Contributions are welcome.
</details>

<details>
<summary><b>How do I update or uninstall?</b></summary>

Run the install command again to update. To uninstall, follow [these steps](docs/maintenance.md#remove-the-app).
</details>

<details>
<summary><b>Something doesn't work.</b></summary>

Check the [troubleshooting guide](docs/troubleshooting.md), then [open an issue](https://github.com/alexxtomas/voice-to-prompt/issues/new) with your system, model and steps to reproduce.
</details>

## Contributing

Bug reports, fixes and new platforms are welcome. Start with [CONTRIBUTING.md](CONTRIBUTING.md). It explains how to run the app from source and repeat the benchmarks.

If Voice to Prompt saves you some typing, **[give it a ⭐](https://github.com/alexxtomas/voice-to-prompt/stargazers)** so more people can find it.

## Acknowledgements

[Cohere Labs](https://huggingface.co/CohereLabs) for Transcribe 2 · [MLX](https://github.com/ml-explore/mlx) and [mlx-audio](https://github.com/Blaizzy/mlx-audio) · [PySide6](https://doc.qt.io/qtforpython-6/) · [uv](https://github.com/astral-sh/uv) · [Phosphor Icons](https://phosphoricons.com)

## License

[MIT](LICENSE). Use it, change it, ship it. The [model weights, icons and dependencies](docs/reference.md#third-party-licenses) keep their own licenses.

# Time to text after a long dictation

On December 14, 2026, we replayed two Spanish recordings four times each on an Apple M4 running macOS 26.5.1. Both paths used the resident Cohere Transcribe 2B model with the same 8-bit MLX weights, **Auto-detect** and **Clean**. The resulting text matched byte for byte in all eight comparisons.

| Audio | Words | Full request, median | Release to clipboard, median | Release range |
| --- | ---: | ---: | ---: | ---: |
| 2 minutes | 249 | 4.946 s | 0.907 s | 0.878–1.221 s |
| 3 minutes | 376 | 6.458 s | 0.570 s | 0.560–0.671 s |

[Raw timings](long-dictation.json) · [Replay script](../tests/mac_dictation.py)

The baseline starts when the app submits a single 16 kHz recording. The streaming measurement starts when the test releases Fn. Both end when the app returns to ready. The streaming path also writes to a private Qt clipboard. The app transcribes complete segments during capture. The length of the unfinished segment and any outstanding work determine the remaining delay, so a longer recording can finish sooner.

The test concatenates the first 22 Spanish FLEURS clips selected by the project's data script, trims to the requested length, and feeds the same audio at eight times normal speed. It runs the real worker and app event loop, with simulated key events and a memory input in place of a physical microphone. It excludes model startup and insertion into another Mac app. The recordings overlap and the timings describe this workload only. Exact agreement on these clips does not establish accuracy on other speech.

## Repeat on a Mac

Install the development dependencies and cache the full model first. Use a fresh output folder per run. The first run used three repetitions and the final installation check used one.

```sh
uv run --managed-python --frozen python -m scripts.fleurs .artifacts/fleurs 22
QT_QPA_PLATFORM=offscreen HF_HUB_OFFLINE=1 .venv/bin/python -u -m tests.mac_dictation .artifacts/fleurs .artifacts/replay 3
QT_QPA_PLATFORM=offscreen HF_HUB_OFFLINE=1 .venv/bin/python -u -m tests.mac_dictation .artifacts/fleurs .artifacts/recheck 1
```

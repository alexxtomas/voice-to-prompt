# English and Spanish dictation on Apple M4

On this sample, Transcribe 2B made 100 word errors and Nano made 140. Nano returned text 208 milliseconds sooner at the median. The Mac app defaults to 2B.

## Results

Word error rate (WER) counts substitutions, insertions, and deletions relative to the reference word count. Lower values mean fewer errors. Median and 95th percentile times measure the delay after the worker receives the audio.

| Model | English WER | Spanish WER | Pooled WER | Median | 95th percentile | Audio per second |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [2B](https://huggingface.co/mlx-community/cohere-transcribe-2.0-8bit) | 3.09% | 1.57% | 2.29% | 325 ms | 466 ms | 29.9 s |
| [Nano](https://huggingface.co/mlx-community/cohere-transcribe-2.0-nano-8bit) | 4.25% | 2.27% | 3.21% | 117 ms | 168 ms | 84.2 s |

[Measurements for each recording](apple-m4.csv) · [Instructions to repeat the benchmark](../CONTRIBUTING.md#repeat-the-apple-m4-benchmark)

## Test conditions

The test ran on December 13, 2026, on a 10-core Apple M4 with 16 GB of unified memory. The system used macOS 26.5.1, Python 3.12.13, MLX 0.32.5, and mlx-audio 0.6.10. Both models used 8-bit weights, **Clean**, and **Auto-detect**.

The [sample selection script](../scripts/fleurs.py) took the first 100 distinct sentence IDs per language in [Google FLEURS](https://huggingface.co/datasets/google/fleurs) test archive order. Each clip lasted 4 to 15 seconds. The recordings totaled 1,989.36 seconds. US English contributed 2,071 reference words and Latin American Spanish contributed 2,291.

The [comparison script](../scripts/compare.py) ran Nano first and 2B second. Each model received four warm-up requests before the timed test. Both runs alternated the same English and Spanish clips.

## Measurement limits

The timer starts when the client sends 16 kHz audio and stops when the client receives text. It excludes microphone capture, resampling, automatic paste, and startup. With cached weights, 2B took 1.33 seconds to load and Nano took 0.95 seconds.

The scoring script ignores case, keeps accents, and splits words at punctuation. Different spellings of numbers and abbreviations can count as errors. The recordings contain read speech. Short commands, background noise, and language changes within a sentence can affect results.

[Whisper Notes](https://whispernotes.app/blog/cohere-transcribe-2-nano-vs-parakeet-whisper) and [Typd](https://gettypd.app/benchmarks/) informed the model selection. Their tests used different audio and runtimes. The table contains only the two local measurements.

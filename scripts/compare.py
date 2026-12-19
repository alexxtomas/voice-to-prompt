"""Measure resident dictation workers on paired public speech clips, offline."""
import json
import math
import os
from pathlib import Path
import platform
import re
import statistics
import subprocess
import sys
import time
import unicodedata

from scipy.io import wavfile

from voice_to_prompt.models import MODELS


def words(text):
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFC", text).casefold())


def edits(reference, hypothesis):
    row = list(range(len(hypothesis) + 1))
    for i, word in enumerate(reference):
        prev, row = row, [i + 1]
        for j, candidate in enumerate(hypothesis):
            row.append(min(row[-1] + 1, prev[j + 1] + 1, prev[j] + (word != candidate)))
    return row[-1]


def summary(rows):
    latency = sorted(r["ms"] for r in rows)
    return {
        "clips": len(rows),
        "seconds": round(sum(r["seconds"] for r in rows), 2),
        "words": sum(r["words"] for r in rows),
        "errors": sum(r["errors"] for r in rows),
        "wer_percent": round(100 * sum(r["errors"] for r in rows) / sum(r["words"] for r in rows), 2),
        "median_ms": round(statistics.median(latency), 1),
        "p95_ms": round(latency[math.ceil(0.95 * len(latency)) - 1], 1),
        "realtime_multiple": round(1000 * sum(r["seconds"] for r in rows) / sum(latency), 1),
    }


def response(worker):
    while line := worker.stdout.readline():
        event = json.loads(line)
        if "loading" not in event:
            return event
    raise RuntimeError("Engine stopped unexpectedly")


def evaluate(variant, folder, out):
    clips = json.loads((folder / "clips.json").read_text())
    rows = []
    started = time.perf_counter()
    with subprocess.Popen(
        [sys.executable, "-m", "voice_to_prompt.engine", variant],
        env=dict(os.environ, HF_HUB_OFFLINE="1"),
        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
    ) as worker, (out / f"{variant}.jsonl").open("w") as log:
        event = response(worker)
        if "ready" not in event:
            raise RuntimeError(event)
        startup = time.perf_counter() - started
        print(variant, event, f"{startup:.2f} s to ready", flush=True)
        for index, clip in enumerate(clips[:4] + clips):
            rate, audio = wavfile.read(folder / clip["file"])
            assert rate == 16000 and audio.ndim == 1 and audio.dtype == "float32"
            data = audio.tobytes()
            header = dict(bytes=len(data), language="auto", style="clean")
            start = time.perf_counter()
            worker.stdin.write(json.dumps(header).encode() + b"\n")
            worker.stdin.write(data)
            worker.stdin.flush()
            answer = response(worker)
            elapsed = (time.perf_counter() - start) * 1000
            if "text" not in answer:
                raise RuntimeError(answer)
            if index < 4:
                continue
            reference = words(clip["reference"])
            record = dict(file=clip["file"], language=clip["language"], seconds=len(audio) / rate,
                          ms=round(elapsed, 2), words=len(reference),
                          errors=edits(reference, words(answer["text"])))
            rows.append(record)
            print(json.dumps(record), file=log, flush=True)
            if len(rows) % 40 == 0:
                print(variant, summary(rows), flush=True)
    stats = {lang: summary([r for r in rows if r["language"] == lang]) for lang in ("en_us", "es_419")}
    stats["all"] = summary(rows)
    stats.update(model=MODELS[variant].repo, revision=MODELS[variant].revision,
                 backend=event["ready"], startup_s=round(startup, 2))
    (out / f"{variant}.json").write_text(json.dumps(stats, indent=2) + "\n")
    print(stats, flush=True)


if __name__ == "__main__":
    folder, out = map(Path, sys.argv[1:3])
    out.mkdir(exist_ok=True, parents=True)
    print(platform.system(), platform.mac_ver()[0], platform.machine(), flush=True)
    for name in sys.argv[3:] or ("nano", "full"):
        evaluate(name, folder, out)

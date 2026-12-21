import os
import sys
from pathlib import Path
import time
import wave

import numpy as np


def query_devices(device=None, kind=None):
    mic = dict(name="Test input", index=0, max_input_channels=1, default_samplerate=16000)
    return mic if kind else [mic]


def stall(operation):
    marker = Path(os.environ["VTP_TEST_DIR"]) / operation
    if marker.exists():
        marker.unlink()
        print(f"Blocked microphone {operation}", file=sys.stderr, flush=True)
        time.sleep(60)


class InputStream:
    active = True

    def __init__(self, **options):
        stall("open")
        sample = Path(os.environ["VTP_TEST_DIR"]) / "speech.wav"
        self.source = wave.open(str(sample)) if sample.exists() else None

    def __enter__(self):
        return self.start()

    def __exit__(self, *exc):
        self.stop()
        self.close()

    def start(self):
        return self

    def read(self, frames):
        time.sleep(frames / 16000)
        if self.source:
            data = self.source.readframes(frames)
            if not data:
                time.sleep(60)
            return np.frombuffer(data, dtype="<i2").astype("float32") / 32768, False
        return np.full((frames, 1), 0.125, dtype="float32"), False

    def stop(self):
        self.active = False

    def close(self):
        stall("close")

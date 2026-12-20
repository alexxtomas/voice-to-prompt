import sys
from collections import deque
from threading import Thread
from time import monotonic

import numpy as np
import sounddevice as sd
import soxr


def devices():
    return {device["name"]: device["index"] for device in sd.query_devices()
            if device["max_input_channels"] > 0}


class Recording:
    """Resample continuously. Keep the original 16 kHz audio for a retry."""
    def __init__(self, rate):
        self.converter = soxr.ResampleStream(rate, 16000, 1)
        self.data = bytearray()
        self.offset = 0

    def append(self, samples, last=False):
        self.data.extend(self.converter.resample_chunk(samples, last=last).tobytes())

    def segment(self):
        # Match mlx-audio 0.6.10's Cohere v2 quiet boundary exactly. Wait
        # until we have the full search interval and at least one more sample.
        end = self.offset + 35 * 16000 * 4
        if len(self.data) <= end:
            return None
        start = end - 5 * 16000 * 4
        windows = np.frombuffer(self.data, dtype="<f4", count=49 * 1600, offset=start).reshape(49, 1600)
        boundary = start + int(np.argmin(np.mean(windows ** 2, axis=1))) * 1600 * 4
        old, self.offset = self.offset, boundary
        return bytes(self.data[old:boundary])

    def finish(self):
        audio = np.frombuffer(self.data, dtype="<f4")
        if not len(audio):
            raise RuntimeError("No audio received. Check microphone access.")
        if len(audio) < 4800 or np.max(np.abs(audio)) < 0.001:
            raise RuntimeError("No speech heard. Check the input and try again.")
        return bytes(self.data[self.offset:])


class Microphone:
    overflow = False
    stream = None
    level = 0

    def __init__(self):
        self.closing = []

    def start(self, name):
        self.blocks = blocks = deque()
        self.level = 0
        self.overflow = False

        def capture(data, frames, timing, status):
            # A late callback belongs only to the stream that created it.
            if blocks is not self.blocks:
                raise sd.CallbackAbort
            if status.input_overflow:
                self.overflow = True
            blocks.append(data[:, 0].copy())

        try:
            for attempt in range(2):
                device = devices().get(name) if name else None
                if name and device is None:
                    raise RuntimeError("Microphone disconnected. Choose another input.")
                rate = int(sd.query_devices(device, "input")["default_samplerate"])
                try:
                    self.stream = sd.InputStream(
                        device=device, samplerate=rate, channels=1, dtype="float32",
                        callback=capture,
                    )
                    break
                except sd.PortAudioError as error:
                    # Core Audio can retire a device ID cached by PortAudio.
                    if sys.platform != "darwin" or attempt or error.args[1:2] != (-9986,):
                        raise
                    if any(worker.is_alive() for worker in self.closing):
                        raise
                    sd._terminate()
                    sd._initialize()
            self.recording = Recording(rate)
            self.stream.start()
        except Exception:
            self.close()
            raise

    def drain(self, last=False):
        pending = self.blocks
        if last:
            # Freeze the input before flushing the resampler.
            self.blocks = deque()
        blocks = [pending.popleft() for _ in range(len(pending))]
        if blocks and not last:
            self.level = float(np.sqrt(np.mean(blocks[-1] ** 2)))
        if blocks or last:
            samples = np.concatenate(blocks) if blocks else np.empty(0, dtype=np.float32)
            self.recording.append(samples, last)

    def close(self):
        stream, self.stream = self.stream, None
        self.recording = None
        self.blocks = deque()
        if stream is not None:
            # PortAudio closes an active input by aborting it. Device teardown
            # can block, so never wait for it on the Qt event loop.
            worker = Thread(target=stream.close, name="Close microphone", daemon=True)
            self.closing = [t for t in self.closing if t.is_alive()]
            worker.start()
            self.closing.append(worker)

    def shutdown(self):
        self.close()
        # Give pending closes time to finish before sounddevice terminates
        # PortAudio at process exit, even if the user quit while recording.
        deadline = monotonic() + 1
        for worker in self.closing:
            worker.join(max(0, deadline - monotonic()))

    def finish(self):
        self.drain(last=True)
        return self.recording.finish()

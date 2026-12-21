"""One disposable Core Audio owner. The Qt thread only exchanges pipe messages."""
import base64
from collections import deque
import json
import os
import select
import sys

import numpy as np
from PySide6.QtCore import QProcess, QTimer

from . import audio


def capture():
    # Buffered readline could hide an immediately following stop from select.
    with os.fdopen(0, "rb", buffering=0) as commands:
        for command in commands:
            if command == b"\n":
                print("closed", flush=True)
                continue
            try:
                stream, rate = audio.open_input(json.loads(command))
                with stream:
                    while not select.select([commands], [], [], 0)[0]:
                        data, overflow = stream.read(round(rate / 50))
                        samples = base64.b64encode(data).decode("ascii")
                        print(json.dumps([rate, overflow, samples]), flush=True)
            except Exception as error:
                print(json.dumps(str(error)), flush=True)


class Microphone(audio.Microphone):
    """Wait for close acknowledgement before opening the next input."""
    process = None
    closing = False

    def __init__(self):
        self.watchdog = QTimer(singleShot=True, interval=3000)
        self.watchdog.timeout.connect(self.timeout)
        self.launch()

    def launch(self):
        self.process = process = QProcess(self.watchdog)
        process.setProcessChannelMode(QProcess.ForwardedErrorChannel)
        process.readyReadStandardOutput.connect(self.receive)
        process.errorOccurred.connect(self.failed)
        process.start(sys.executable, ["-m", "voice_to_prompt.mac_audio"])

    def start(self, name):
        self.name = name
        self.blocks = deque()
        self.level = 0
        self.overflow = False
        self.error = None
        self.recording = None
        self.stream = self
        self.active = True
        if not self.closing:
            self.open()

    def open(self):
        if not self.process:
            self.launch()
        self.watchdog.start()
        self.process.write(json.dumps(self.name).encode() + b"\n")

    def receive(self):
        while self.process.canReadLine():
            line = bytes(self.process.readLine())
            if line == b"closed\n":
                self.watchdog.stop()
                self.closing = False
                if self.stream:
                    self.open()
            elif self.stream and not self.closing:
                message = json.loads(line)
                if isinstance(message, str):
                    self.error = message
                    self.active = False
                    self.watchdog.stop()
                    continue
                self.watchdog.start()
                rate, overflow, data = message
                if self.recording is None:
                    self.recording = audio.Recording(rate)
                self.overflow |= overflow
                self.blocks.append(np.frombuffer(base64.b64decode(data), dtype=np.float32))

    def finish(self):
        if self.error:
            raise RuntimeError(self.error)
        if self.recording is None:
            raise RuntimeError("No audio received. Check microphone access.")
        return super().finish()

    def close(self):
        if self.stream and self.process and not self.closing:
            self.closing = True
            self.watchdog.start()
            self.process.write(b"\n")
        self.stream = None
        self.recording = None
        self.blocks = deque()

    def retire(self):
        self.watchdog.stop()
        self.closing = False
        process, self.process = self.process, None
        if process:
            process.readyReadStandardOutput.disconnect()
            process.errorOccurred.disconnect()
            if process.state() == QProcess.NotRunning:
                process.deleteLater()
            else:
                process.finished.connect(process.deleteLater)
                process.kill()
        return process

    def failed(self, _):
        self.retire()
        self.error = "Microphone stopped. Try again."
        self.active = False

    def timeout(self):
        closing = self.closing
        self.retire()
        self.launch()
        if not closing:
            self.error = "Microphone timed out. Try again."
            self.active = False
        elif self.stream:
            self.open()

    def shutdown(self):
        process = self.retire()
        if process:
            process.waitForFinished(1000)


if __name__ == "__main__":
    capture()

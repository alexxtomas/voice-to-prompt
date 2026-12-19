"""Record the README demo: hold the shortcut, speak into a virtual microphone, release to paste.

Run through scripts/demo/record.sh on a disposable X11 display. The real app, global
shortcut, model and paste are used. Only the microphone is a PulseAudio monitor fed by a
speech file.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from voice_to_prompt.__main__ import App
from voice_to_prompt.ui import CSS

out = Path(os.environ["WORKFLOW_AUDIT_ARTIFACTS"])
speech = sys.argv[1]
size = os.environ.get("DEMO_SIZE", "1024x640")
SHORTCUT = "ctrl+alt+space"

settings = QSettings(str(out / "demo-settings.ini"), QSettings.IniFormat)
settings.setValue("mic", "pulse")
settings.setValue("language", "en")
settings.setValue("style", "clean")
settings.sync()

application = QApplication([])
application.setStyle("Fusion")
application.setStyleSheet(CSS)
controller = App(settings)
timeline = {}
start = None


def wait(condition, timeout=10):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        application.processEvents()
        if condition():
            return
        time.sleep(.01)
    raise AssertionError(f"Timed out in state {controller.state}: {controller.ui.panel.note.text()}")


def pause(seconds):
    deadline = time.monotonic() + seconds
    wait(lambda: time.monotonic() >= deadline, seconds + 2)


def mark(name):
    timeline[name] = round(time.monotonic() - start, 3)
    print(f"{timeline[name]:7.3f}s {name}", flush=True)


def xdo(*args):
    return subprocess.run(["xdotool", *args], check=True, capture_output=True, text=True).stdout.strip()


wait(lambda: controller.state == "ready", 300)
print("App ready with", controller.model.label, flush=True)
browser = xdo("search", "--sync", "--onlyvisible", "--class", "google-chrome").splitlines()[-1]
xdo("windowactivate", "--sync", browser)
pause(1.5)
xdo("mousemove", "512", "330", "click", "1", "mousemove", "1023", "639")
pause(1)

recorder = subprocess.Popen(
    ["ffmpeg", "-loglevel", "error", "-y", "-f", "x11grab", "-draw_mouse", "0",
     "-framerate", "30", "-video_size", size, "-i", os.environ["DISPLAY"],
     "-c:v", "libx264", "-preset", "ultrafast", "-crf", "6", "-pix_fmt", "yuv444p",
     str(out / "demo.mkv")],
    stdin=subprocess.PIPE,
)
start = time.monotonic()
pause(2.2)

xdo("keydown", SHORTCUT)
mark("keydown")
wait(lambda: controller.state == "recording", 5)
mark("recording")
pause(.35)
player = subprocess.Popen(["paplay", "--device=voice", speech])
mark("speech_start")
wait(lambda: player.poll() is not None, 60)
mark("speech_end")
pause(.35)
xdo("keyup", SHORTCUT)
mark("keyup")
wait(lambda: controller.state == "ready", 60)
mark("ready")
pause(3.5)
mark("end")
recorder.communicate(b"q", timeout=20)

transcript = controller.ui.session.items[0].text.toPlainText() if controller.ui.session.items else ""
title = xdo("getwindowname", browser)
result = {
    "timeline": timeline,
    "transcript": transcript,
    "browser_title": title,
    "pasted": bool(transcript) and title.startswith("Pasted: ") and transcript[:40] in title,
    "note": controller.ui.panel.note.text(),
    "model": controller.model.label,
}
controller.stop_engine()
(out / "timeline.json").write_text(json.dumps(result, indent=2))
print(json.dumps(result, indent=2), flush=True)
sys.exit(0 if result["pasted"] else 1)

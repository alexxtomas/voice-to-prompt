import os
from pathlib import Path
import subprocess
import tempfile
import time

import AppKit as ns
from PySide6.QtCore import QSettings
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
import sounddevice

from voice_to_prompt.__main__ import App


def wait(condition, seconds=8):
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, (app.state, app.ui.panel.note.text())
        QTest.qWait(20)


def option(down):
    event = ns.NSEvent.keyEventWithType_location_modifierFlags_timestamp_windowNumber_context_characters_charactersIgnoringModifiers_isARepeat_keyCode_(
        ns.NSEventTypeFlagsChanged, (0, 0), ns.NSEventModifierFlagOption if down else 0,
        time.monotonic(), 0, None, "", "", False, 58)
    native.sendEvent_(event)
    QTest.qWait(250 if down else 20)


def capture():
    option(True)
    wait(lambda: app.state == "recording" and app.recorder.level > 0)
    started = time.monotonic()
    app.cancel()
    assert time.monotonic() - started < 2, "Cancel froze the event loop"
    option(False)
    assert app.state == "ready"


assert os.environ["QT_QPA_PLATFORM"] == "offscreen"
assert Path(sounddevice.__file__).parent == Path(__file__).parent / "stalled_input"
native = ns.NSApplication.sharedApplication()
native.setActivationPolicy_(ns.NSApplicationActivationPolicyProhibited)
qt = QApplication([])
with tempfile.TemporaryDirectory() as folder:
    os.environ["VTP_TEST_DIR"] = folder
    settings = QSettings(folder + "/prefs.plist", QSettings.NativeFormat)
    settings.setValue("shortcut", "Option")
    app = App(settings)
    try:
        wait(lambda: app.state == "ready", 45)
        marker = Path(folder) / "open"
        marker.touch()
        started = time.monotonic()
        option(True)
        assert time.monotonic() - started < 2, "Option froze the event loop"
        wait(lambda: not marker.exists() and app.state == "ready")
        option(False)
        capture()
        print("PASS Option recorded after stalled open", flush=True)
        marker = Path(folder) / "close"
        marker.touch()
        capture()
        wait(lambda: not marker.exists())
        capture()
        print("PASS Option recorded after stalled close", flush=True)

        subprocess.run(["say", "-o", folder + "/speech.wav", "--data-format=LEI16@16000",
                        "This is a test of microphone recovery."], check=True)
        app.ui.hide()
        option(True)
        wait(lambda: app.state == "recording" and app.recorder.level > 0)
        wait(lambda: app.state != "recording", 15)
        option(False)
        wait(lambda: app.state == "ready", 30)
        assert "Copied for review" in app.ui.panel.note.text(), app.ui.panel.note.text()
        assert "test" in qt.clipboard().text().lower()
        print("PASS interrupted dictation kept for review", flush=True)
    finally:
        app.shutdown()

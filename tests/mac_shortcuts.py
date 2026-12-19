"""Offscreen macOS app workflow. Send events only to this private NSApplication."""
import os
from pathlib import Path
import subprocess
import sys
import time

if __name__ == "__main__" and len(sys.argv) == 2:
    destination = Path(sys.argv[1]).absolute()
    destination.mkdir(parents=True, exist_ok=True)
    for phase in ["capture", "restart-fn", "restart-option"]:
        subprocess.run([sys.executable, "-m", "tests.mac_shortcuts", str(destination), phase], check=True)
    sys.exit()

import AppKit as ns
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

from voice_to_prompt.__main__ import App
from voice_to_prompt.ui import CSS

folder = Path(sys.argv[1])
phase = sys.argv[2]
assert os.environ.get("QT_QPA_PLATFORM") == "offscreen"
native = ns.NSApplication.sharedApplication()
native.setActivationPolicy_(ns.NSApplicationActivationPolicyProhibited)
app = QApplication([])
app.setStyle("Fusion")
app.setStyleSheet(CSS)
settings = QSettings(str(folder / "test.plist"), QSettings.NativeFormat)
if phase == "capture":
    settings.clear()
    settings.setValue("shortcut", "Option")

controller = App(settings)
ui = controller.ui


def snap(name):
    QTest.qWait(80)
    assert ui.grab().save(str(folder / (name + ".png")))


def click(widget):
    QTest.mouseClick(widget, Qt.LeftButton)
    QTest.qWait(50)


def send(code, flags, kind=ns.NSEventTypeFlagsChanged):
    event = ns.NSEvent.keyEventWithType_location_modifierFlags_timestamp_windowNumber_context_characters_charactersIgnoringModifiers_isARepeat_keyCode_(
        kind, (0, 0), flags, time.monotonic(), 0, None, "", "", False, code)
    native.sendEvent_(event)
    QTest.qWait(20)


def tap(key):
    send(key, ns.NSEventModifierFlagFunction if key == 63 else ns.NSEventModifierFlagOption)
    send(key, 0)


def saved(name):
    assert not ui.shortcut.isChecked()
    assert controller.bound and ui.shortcut.value == controller.desktop.shortcut == settings.value("shortcut") == name, (
        ui.shortcut.value, ui.feedback.text(), controller.desktop.shortcut, settings.value("shortcut"))
    print("PASS", phase, name, flush=True)


try:
    until = time.monotonic() + 40
    while controller.state == "loading" and time.monotonic() < until:
        QTest.qWait(50)
    assert controller.state == "ready", (controller.state, ui.panel.note.text())
    if phase == "capture":
        snap("home")
        click(ui.navigation.button(1))
        snap("settings")
        click(ui.back)
        for choice, name in zip(ui.choices.findChildren(QPushButton), ("Fn", "Option"), strict=True):
            click(ui.shortcut)
            assert choice.isVisible()
            click(choice)
            saved(name)
        click(ui.edit)
        snap("capture")
        tap(63)
        saved("Fn")
        click(ui.shortcut)
        tap(58)
        saved("Option")
        click(ui.shortcut)
        QTest.keyClick(ui.shortcut, Qt.Key_D, Qt.ControlModifier | Qt.ShiftModifier | Qt.AltModifier)
        saved("Ctrl+Alt+Shift+D")
        click(ui.shortcut)
        QTest.keyClick(ui.shortcut, Qt.Key_Escape)
        saved("Ctrl+Alt+Shift+D")
        click(ui.shortcut)
        tap(63)
        saved("Fn")
        snap("saved")
        ui.resize(955, 600)
        snap("compact")
        click(ui.navigation.button(2))
        snap("help")
        click(ui.navigation.button(0))
        ui.resize(1165, 725)
        import json
        import wave
        import numpy as np
        import urllib.request
        sample = folder / "sample.wav"
        if not sample.exists():
            urllib.request.urlretrieve(
                "https://huggingface.co/datasets/hf-internal-testing/dummy-audio-samples/resolve/main/fleur_es_sample.wav",
                sample,
            )
        with wave.open(str(sample)) as source:
            assert source.getframerate() == 16000 and source.getsampwidth() == 2 and source.getnchannels() == 1
            samples = np.frombuffer(source.readframes(source.getnframes()), dtype="<i2")
        data = (samples.astype("<f4") / 32768).tobytes()
        controller.seconds = len(samples) / 16000
        controller.set_state("busy")
        controller.process.write(json.dumps(dict(bytes=len(data), language="auto", style="clean")).encode() + b"\n" + data)
        until = time.monotonic() + 25
        while controller.state == "busy" and time.monotonic() < until:
            QTest.qWait(50)
        assert controller.state == "ready", ui.panel.note.text()
        assert "tener sentido" in ui.session.items[0].text.toPlainText().lower()
        snap("transcript")
        print("PASS Spanish MLX dictation displayed")
        click(ui.session.items[0].text)
        click(ui.shortcut)
        tap(58)
        saved("Option")
        click(ui.shortcut)
        tap(63)
        saved("Fn")
    else:
        saved("Fn" if phase == "restart-fn" else "Option")
        # Hide the window and use the registered tap to reveal it in the idle state.
        # This exercises the real hotkey callback without opening a microphone.
        controller.stop_engine()
        controller.set_state("idle")
        ui.hide()
        QTest.qWait(30)
        code, flag = ((58, ns.NSEventModifierFlagOption) if phase == "restart-option"
                      else (63, ns.NSEventModifierFlagFunction))
        send(code, flag)
        send(2, flag, ns.NSEventTypeKeyDown)
        send(code, 0)
        assert not ui.isVisible()
        print("PASS combination did not trigger a solo tap")
        tap(63 if phase == "restart-fn" else 61)
        assert ui.isVisible()
        print("PASS isolated shortcut activated the window after restart")
        if phase == "restart-fn":
            click(ui.shortcut)
            tap(61)
            saved("Option")
finally:
    controller.shutdown()

"""Replay public audio through the offscreen Mac app. Never type into the real desktop."""
import json
import os
from pathlib import Path
import sys
import time

import AppKit as ns
import numpy as np
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPlainTextEdit
from scipy.io import wavfile

from voice_to_prompt import audio
from voice_to_prompt.__main__ import App
from voice_to_prompt.ui import CSS


class Replay(audio.Microphone):
    """Replace only the physical input device. Feed the normal resampling path."""
    def start(self, name):
        self.recording = audio.Recording(16000)
        self.stream = self
        self.active = True

    def stop(self):
        self.active = False

    def close(self):
        self.stream = None
        super().close()


def wait_for(state):
    deadline = time.monotonic() + 40
    while controller.state != state:
        assert time.monotonic() < deadline, (controller.state, ui.panel.note.text())
        QTest.qWait(5)


def key(down, code=63):
    flag = ns.NSEventModifierFlagFunction if code == 63 else ns.NSEventModifierFlagOption
    event = ns.NSEvent.keyEventWithType_location_modifierFlags_timestamp_windowNumber_context_characters_charactersIgnoringModifiers_isARepeat_keyCode_(
        ns.NSEventTypeFlagsChanged, (0, 0), flag if down else 0, time.monotonic(), 0, None, "", "", False, code)
    native.sendEvent_(event)
    QTest.qWait(5)


def tap(code=63):
    key(True, code)
    key(False, code)


def screenshot(name):
    assert controller.hud.isVisible()
    assert controller.hud.grab().save(str(out / f"{name}.png"))


def replay(samples, seconds, iteration):
    # Compare one full request with the very same samples arriving at 8x real time.
    data = samples[:seconds * 16000]
    assert len(data) == seconds * 16000
    controller.seconds = seconds
    controller.set_state("busy")
    start = time.perf_counter()
    controller.request(data.tobytes())
    wait_for("ready")
    baseline = time.perf_counter() - start
    before = ui.session.items[0].text.toPlainText()
    assert len(before.split()) > seconds
    assert not ui.isActiveWindow()
    key(True)
    wait_for("recording")
    assert controller.mode == "held" and controller.external
    began = time.perf_counter()
    for i in range(0, len(data), 6400):
        block = data[i:i+6400]
        controller.recorder.blocks.append(block)
        controller.recorder.level = float(np.sqrt(np.mean(block ** 2)))
        target = began + (i + len(block)) / (16000 * 8)
        QTest.qWait(max(1, round(1000 * (target - time.perf_counter()))))
        if i == 6400 * 60:
            screenshot("listening")
    count = len(controller.parts)
    assert count >= seconds // 35 - 1
    start = time.perf_counter()
    key(False)
    wait_for("ready")
    elapsed = time.perf_counter() - start
    after = ui.session.items[0].text.toPlainText()
    assert after == app.clipboard().text()
    QTest.qWait(210)
    screenshot("clipboard")
    for title, text in [("before", before), ("after", after)]:
        (out / f"{seconds}-{iteration}-{title}.txt").write_text(text)
    result = dict(seconds=seconds, trial=iteration, full_ms=round(1000 * baseline),
                  release_ms=round(1000 * elapsed), segments_ready=count,
                  words=len(after.split()), identical=before == after)
    print(json.dumps(result), flush=True)
    with (out / "timing.jsonl").open("a") as log:
        print(json.dumps(result), file=log)
    assert before == after, "Check the transcripts for a segment boundary difference"


def test_chord():
    # Deliver native hotkey events directly to our private Carbon application
    # target. Never post keys to the system or grab Escape on the live Mac.
    import ctypes as c

    controller.bind("Ctrl+Alt+Shift+D")
    mac = controller.desktop
    lib = mac.carbon
    ptr, number = c.c_void_p, c.c_uint32
    lib.CreateEvent.argtypes = [ptr, number, number, c.c_double, number, c.POINTER(ptr)]
    lib.SetEventParameter.argtypes = [ptr, number, number, number, ptr]
    lib.SendEventToEventTarget.argtypes = [ptr, ptr]
    lib.ReleaseEvent.argtypes = [ptr]

    def send(kind, serial):
        event = ptr()
        assert lib.CreateEvent(None, int.from_bytes(b"keyb"), kind, 0, 0, c.byref(event)) == 0
        pair = mac.Pair(int.from_bytes(b"VtPr"), serial)
        assert lib.SetEventParameter(event, int.from_bytes(b"----"), int.from_bytes(b"hkid"),
                                     c.sizeof(pair), c.byref(pair)) == 0
        assert lib.SendEventToEventTarget(event, mac.app) == 0
        lib.ReleaseEvent(event)
        QTest.qWait(15)

    send(5, mac.serial)
    wait_for("recording")
    assert controller.mode == "held"
    mac.escape = True
    try:
        send(5, 0)
    finally:
        mac.escape = None
    send(6, mac.serial)
    assert controller.state == "ready" and not ui.session.items
    controller.bind("Fn")
    print("PASS native chord and Escape cancellation")


def check_insights():
    pane = ui.insights
    ui.show()
    ui.navigation.button(3).click()
    QTest.qWait(120)
    assert pane.isVisible()
    assert ui.grab().save(str(out / "insights-start.png"))
    old_count = len(ui.session.items)
    old_clipboard = app.clipboard().text()
    old_history = settings.value("paceHistory")
    pane.practice.click()
    wait_for("recording")
    assert controller.mode == "practice"
    controller.recorder.blocks.extend([samples[:16000*8], np.zeros(16000, dtype=np.float32),
                                       samples[16000*8:16000*19]])
    QTest.qWait(100)
    pane.practice.click()
    wait_for("ready")
    assert "possible filler" in pane.tip.text(), pane.tip.text()
    assert len(ui.session.items) == old_count and old_clipboard == app.clipboard().text()
    assert settings.value("paceHistory") == old_history
    assert ui.style_picker.currentData() == "clean"
    assert ui.grab().save(str(out / "practice.png"))
    print("PASS private practice", pane.tip.text())
    ui.navigation.button(0).click()
    for i in range(5):
        ui.panel.action.click()
        wait_for("recording")
        start = i * 16000 * 12
        block = samples[start:start + 16000 * 15]
        controller.recorder.blocks.extend([block[:96000], np.zeros(16000, dtype=np.float32),
                                           block[96000:]])
        QTest.qWait(60)
        ui.panel.action.click()
        wait_for("ready")
        assert pane.samples[-1].pauses >= 1
        assert pane.samples[-1].seconds <= 16
    ui.navigation.button(3).click()
    QTest.qWait(150)
    assert "Faster than" in pane.comparison.text(), pane.comparison.text()
    settings.sync()
    rows = json.loads(settings.value("paceHistory"))
    assert all(set(row) == {"day", "words", "seconds", "pauses"} for row in rows)
    (out / "metrics.json").write_text(json.dumps(rows, indent=2))
    assert ui.grab().save(str(out / "insights.png"))
    ui.resize(955, 600)
    QTest.qWait(100)
    assert ui.grab().save(str(out / "compact.png"))
    pane.clear.click()
    assert pane.samples
    pane.clear.click()
    assert not pane.samples and not settings.contains("paceHistory")
    assert len(ui.session.items) == old_count + 5
    ui.navigation.button(1).click()
    ui.history.click()
    assert not pane.enabled
    ui.back.click()
    ui.panel.action.click()
    wait_for("recording")
    controller.recorder.blocks.append(samples[:16000*16])
    ui.panel.action.click()
    wait_for("ready")
    assert not settings.contains("paceHistory")
    ui.history.click()
    assert pane.enabled
    print("PASS practice isolation, pauses, pace, percentile, numeric history and deletion")
    ui.hide()
    QTest.qWait(80)


def check_paste():
    # Route the OS boundary to two private Qt editors. Never send a system shortcut.
    mac = controller.desktop
    before = mac.target, mac.front_pid, mac.paste
    editor, other = QPlainTextEdit(), QPlainTextEdit()
    prefix = "Existing draft. "
    editor.setPlainText(prefix)
    editor.moveCursor(editor.textCursor().MoveOperation.End)
    editor.resize(600, 180)
    try:
        mac.front_pid = os.getpid
        mac.target = lambda: (os.getpid(), active)
        mac.paste = lambda: active.paste()
        for changed in (False, True):
            active = editor
            key(True)
            wait_for("recording")
            controller.recorder.blocks.append(samples[:16000 * 12])
            if changed:
                active = other
            key(False)
            wait_for("ready")
            if changed:
                assert "Focus changed" in ui.panel.note.text()
                assert not other.toPlainText() and editor.toPlainText() == pasted
                QTest.qWait(240)
                screenshot("focus-changed")
            else:
                pasted = editor.toPlainText()
                assert "Paste sent" in ui.panel.note.text()
                assert pasted == prefix + app.clipboard().text() and "viajeros" in pasted.lower()
                assert editor.grab().save(str(out / "existing-draft.png"))
        print("PASS paste into existing draft and block paste after a field change")
    finally:
        mac.target, mac.front_pid, mac.paste = before


def check_slow_close():
    """Finish with Option while the old device is stuck closing."""
    from threading import Event
    from unittest.mock import patch

    release, closing, closed = Event(), Event(), Event()

    class Input:
        active = False

        def __init__(self, *, callback, **kwargs):
            self.capture = callback

        def start(self):
            self.active = True

        def stop(self):
            closing.set()
            release.wait(25)
            self.active = False

        def close(self):
            self.stop()
            closed.set()

        def feed(self, data):
            self.capture(data[:, None], len(data), None, audio.sd.CallbackFlags())

    previous = controller.recorder
    controller.recorder = audio.Microphone()
    controller.bind("Option")
    try:
        with patch.object(audio.sd, "InputStream", Input), patch.object(
            audio.sd, "query_devices", return_value={"default_samplerate": 16000}
        ):
            tap(58)
            tap(58)
            wait_for("recording")
            assert controller.mode == "locked"
            first = controller.recorder.stream
            for block in np.array_split(samples[:16000 * 77], 154):
                first.feed(block)
                QTest.qWait(50)
            assert controller.recorder.recording.offset >= 60 * 16000 * 4
            screenshot("option-listening")
            started = time.monotonic()
            tap(58)
            elapsed = time.monotonic() - started
            print(f"Option stop with delayed close took {elapsed:.3f}s", flush=True)
            assert elapsed < 1 and closing.wait(1) and not closed.is_set()
            assert controller.state == "busy" and controller.hud.mode == "busy"
            screenshot("option-transcribing")
            tap(58)
            wait_for("ready")
            assert controller.seconds == 77 and not closed.is_set()
            text = app.clipboard().text()
            assert text == ui.session.items[0].text.toPlainText() and len(text.split()) > 100
            (out / "option-77.txt").write_text(text)
            tap(58)
            tap(58)
            wait_for("recording")
            try:
                first.feed(samples[:16000])
            except audio.sd.CallbackAbort:
                pass
            release.set()
            assert closed.wait(2)
            controller.recorder.stream.feed(samples[:16000 * 12])
            tap(58)
            wait_for("ready")
            assert controller.seconds == 12 and "viajeros" in app.clipboard().text().lower()
            print("PASS 77s hands-free Option, slow close, late audio and next dictation")
    finally:
        release.set()
        controller.recorder.shutdown()
        controller.recorder = previous
        controller.bind("Fn")


def check_smart():
    """Exercise the real MLX worker with controlled macOS pressure transitions."""
    import subprocess
    from unittest.mock import patch
    from voice_to_prompt import models

    print("System pressure", models.memory_pressure())
    with patch.object(models, "memory_pressure", return_value="warning") as pressure:
        wait_for("ready")
        assert controller.variant == "nano" and controller.pressure_timer.isActive()
        assert ui.model.currentData() == settings.value("model") == "smart"
        ui.navigation.button(1).click()
        QTest.qWait(80)
        assert ui.grab().save(str(out / "smart.png"))
        ui.hide()
        QTest.qWait(50)
        worker = controller.process.processId()

        def dictate(expected, during=None):
            key(True)
            wait_for("recording")
            controller.recorder.blocks.append(samples[:6 * 16000])
            if during:
                pressure.return_value = during
                controller.adapt_model()
                assert not controller.switching
            started = time.monotonic()
            key(False)
            wait_for("ready")
            elapsed = round(1000 * (time.monotonic() - started))
            assert controller.variant == expected and controller.process.processId() == worker
            assert "viajeros" in app.clipboard().text().lower()
            assert app.clipboard().text() == ui.session.items[0].text.toPlainText()
            assert "6.0 s" in ui.model_status.toolTip()
            row = dict(model=expected, release_ms=elapsed, timing=ui.model_status.toolTip())
            with (out / "timing.jsonl").open("a") as log:
                print(json.dumps(row), file=log)
            print(row)

        def footprint():
            report = subprocess.check_output(
                ["top", "-l", "1", "-pid", str(worker), "-stats", "pid,command,mem,cmprs"],
                text=True)
            print(controller.variant, report.strip().splitlines()[-1])

        dictate("nano")
        dictate("nano")
        footprint()
        pressure.return_value = "normal"
        controller.adapt_model()
        assert controller.variant == "nano" and not controller.switching
        controller.smart.normal_since -= controller.smart.recovery_seconds
        controller.adapt_model()
        assert controller.switching == "full"
        dictate("full")
        footprint()
        dictate("full", during="critical")
        controller.adapt_model()
        assert controller.switching == "nano"
        dictate("nano")
        footprint()
        assert ui.model_status.text() == "Smart · Nano"
        assert settings.value("model") == "smart"
        ui.model.setCurrentIndex(ui.model.findData("nano"))
        wait_for("ready")
        assert not controller.pressure_timer.isActive() and controller.variant == "nano"
        print("PASS automatic switching, recovery delay, queued audio, clipboard and manual override")


def run():
    wait_for("ready")
    assert controller.ui.model.currentData() == "full"
    ui.close()
    QTest.qWait(30)
    app.applicationStateChanged.emit(Qt.ApplicationActive)
    QTest.qWait(30)
    assert ui.isVisible()
    ui.showMinimized()
    app.applicationStateChanged.emit(Qt.ApplicationActive)
    QTest.qWait(30)
    assert ui.isVisible() and not ui.isMinimized()
    print("PASS closed and minimized window restoration")
    ui.hide()
    QTest.qWait(30)
    test_chord()
    tap()
    QTest.qWait(400)
    assert controller.state == "ready"
    tap()
    tap()
    wait_for("recording")
    QTest.qWait(65)
    screenshot("opening")
    assert controller.mode == "locked"
    for block in np.array_split(samples[:16000 * 12], 36):
        controller.recorder.blocks.append(block)
        controller.recorder.level = float(np.sqrt(np.mean(block ** 2)))
        QTest.qWait(45)
    screenshot("hands-free")
    tap()
    wait_for("ready")
    assert "viajeros" in app.clipboard().text().lower()
    assert "No text field at start" in ui.panel.note.text()
    app.clipboard().clear()
    controller.copy_latest()
    QTest.qWait(320)
    screenshot("copied")
    controller.hud.dismiss()
    QTest.qWait(75)
    screenshot("closing")
    QTest.qWait(120)
    assert not controller.hud.isVisible()
    assert "viajeros" in app.clipboard().text().lower()
    print("PASS single tap, double Fn, tap to stop, clipboard fallback and copy latest")
    check_paste()
    check_insights()
    check_slow_close()
    controller.bind("Option")
    key(True, 58)
    wait_for("recording")
    controller.recorder.blocks.append(samples[:16000 * 37])
    QTest.qWait(100)
    assert controller.recorder.recording.offset
    controller.cancel()
    key(False, 58)
    assert controller.state == "ready"
    controller.bind("Fn")
    for iteration in range(1, 1 + (int(sys.argv[3]) if len(sys.argv) > 3 else 3)):
        for seconds in (120, 180):
            replay(samples, seconds, iteration)
    print("PASS hold, release, cancellation, isolated clipboard and full transcript comparison")


assert sys.platform == "darwin" and os.environ.get("QT_QPA_PLATFORM") == "offscreen"
source, out = map(Path, sys.argv[1:3])
out.mkdir(parents=True, exist_ok=True)
clips = json.loads((source / "clips.json").read_text())
paths = [source / clip["file"] for clip in clips if clip["language"] == "es_419"][:22]
samples = np.concatenate([wavfile.read(path)[1] for path in paths])
assert samples.dtype == np.float32
native = ns.NSApplication.sharedApplication()
native.setActivationPolicy_(ns.NSApplicationActivationPolicyProhibited)
app = QApplication([])
app.setQuitOnLastWindowClosed(False)
app.setStyle("Fusion")
app.setStyleSheet(CSS)
settings = QSettings(str(out / "test.plist"), QSettings.NativeFormat)
settings.clear()
settings.setValue("shortcut", "Fn")
smart = sys.argv[3:] == ["--smart"]
if smart:
    from unittest.mock import patch
    settings.setValue("model", "smart")
    with patch("voice_to_prompt.models.memory_pressure", return_value="warning"):
        controller = App(settings)
else:
    controller = App(settings)
controller.recorder = Replay()
controller.recorder.close()
# The offscreen clipboard is private. Never inspect a foreground Mac app or send a paste.
controller.desktop.target = lambda: None
ui = controller.ui
try:
    if smart:
        check_smart()
    else:
        run()
finally:
    controller.shutdown()

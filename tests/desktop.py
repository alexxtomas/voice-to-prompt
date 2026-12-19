"""Drive the real desktop app with a pulse monitor, X11 keyboard and a second app."""
import os
from pathlib import Path
import subprocess
import sys
import time
from threading import Event

from PySide6.QtWidgets import QApplication, QPlainTextEdit

from voice_to_prompt.__main__ import App
from voice_to_prompt.ui import CSS

out = Path(os.environ["WORKFLOW_AUDIT_ARTIFACTS"])
application = QApplication([])
application.setStyle("Fusion")
if "editor" in sys.argv:
    editor = QPlainTextEdit()
    editor.setWindowTitle("Test editor")
    editor.textChanged.connect(lambda: (out / "pasted.txt").write_text(editor.toPlainText()))
    editor.setGeometry(1155, 200, 465, 350)
    editor.show()
    sys.exit(application.exec())

application.setStyleSheet(CSS)
controller = App()
ui = controller.ui
ui.move(22, 55)


def wait(condition, timeout=10):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        application.processEvents()
        if condition():
            return
        time.sleep(.015)
    screenshot("failure")
    raise AssertionError((controller.state, ui.panel.note.text()))


def pause(duration):
    deadline = time.monotonic() + duration
    wait(lambda: time.monotonic() >= deadline, duration + 2)


def screenshot(name, root=False):
    pause(.15)
    image = ui.screen().grabWindow(0) if root else ui.grab()
    assert image.save(str(out / f"{name}.png"))


def xdo(*args):
    subprocess.run(["xdotool", *args], check=True)
    pause(.15)


def click(widget):
    pt = widget.mapToGlobal(widget.rect().center())
    xdo("mousemove", str(pt.x()), str(pt.y()), "click", "1")


def run():
    pause(.6)
    screenshot("setup")
    click(ui.navigation.button(1))
    click(ui.model)
    xdo("key", "End", "Return")
    assert "4.3 GB" in ui.panel.action.text()
    click(ui.navigation.button(1))
    click(ui.model)
    xdo("key", "Home", "Return")
    assert "912 MB" in ui.panel.action.text()
    click(ui.panel.action)
    wait(lambda: controller.state == "ready", 200)
    screenshot("ready")
    click(ui.shortcut)
    screenshot("shortcut")
    xdo("key", "a")
    assert ui.shortcut.isChecked()
    xdo("key", "Escape")
    assert not ui.shortcut.isChecked()
    click(ui.edit)
    xdo("key", "ctrl+v")
    assert "Reserved" in ui.feedback.text()
    assert ui.shortcut.isChecked()
    xdo("key", "F8")
    assert ui.shortcut.value == "F8"
    click(ui.shortcut)
    xdo("key", "ctrl+shift+d")
    assert ui.shortcut.value == "Ctrl+Shift+D", ui.shortcut.value
    click(ui.navigation.button(1))
    click(ui.language)
    xdo("key", "e", "Return")
    assert ui.language.currentData() == "en"
    click(ui.navigation.button(1))
    click(ui.language)
    xdo("key", "Home", "Return")
    assert ui.language.currentData() == "auto"
    click(ui.mic)
    xdo("key", "p", "Return")
    assert ui.mic.currentData() == "pulse"
    screenshot("settings")
    click(ui.back)
    click(ui.panel.action)
    wait(lambda: controller.state == "recording")
    xdo("key", "Escape")
    assert controller.state == "ready"
    editor = subprocess.Popen([sys.executable, "-m", "tests.desktop", "editor"])
    try:
        wait(lambda: not ui.isActiveWindow())
        pause(.4)
        xdo("keydown", "ctrl+shift+d")
        wait(lambda: controller.state == "recording")
        assert controller.mode == "held"
        player = subprocess.Popen(["paplay", "--device=voice", "short.wav"])
        pause(3)
        screenshot("recording", True)
        wait(lambda: player.poll() is not None)
        pause(.4)
        xdo("keyup", "ctrl+shift+d")
        wait(lambda: controller.state == "ready", 60)
        pause(.5)
        screenshot("result", True)
        pasted = (out / "pasted.txt").read_text()
        assert "thermal behavior" in pasted.lower(), pasted
        assert pasted == ui.session.items[0].text.toPlainText()
        print("PASS: remapped shortcut, language, cancel, microphone, auto-detect, external paste", pasted)
        application.clipboard().setText("untouched")
        xdo("key", "ctrl+shift+d")
        pause(.4)
        assert controller.state == "ready"
        xdo("key", "ctrl+shift+d", "sleep", "0.10", "key", "ctrl+shift+d")
        wait(lambda: controller.state == "recording")
        assert controller.mode == "locked"
        screenshot("hands-free", True)
        player = subprocess.Popen(["paplay", "--device=voice", "short.wav"])
        wait(lambda: player.poll() is not None)
        pause(.4)
        # Simulate a driver that keeps the caller waiting on close. The UI
        # must still process the shortcut and submit the captured samples.
        stream = controller.recorder.stream
        close = stream.close
        release = Event()

        def slow_close():
            release.wait(5)
            close()

        stream.close = slow_close
        started = time.monotonic()
        try:
            xdo("key", "ctrl+shift+d")
            elapsed = time.monotonic() - started
            print(f"Hands-free stop with delayed close took {elapsed:.3f}s", flush=True)
            assert elapsed < 2 and controller.state == "busy"
            screenshot("transcribing", True)
        finally:
            release.set()
        xdo("windowactivate", str(int(ui.winId())))
        wait(lambda: controller.state == "ready", 60)
        screenshot("focus-changed")
        assert "Focus changed" in ui.panel.note.text()
        assert application.clipboard().text() == ui.session.items[0].text.toPlainText() != "untouched"
        assert (out / "pasted.txt").read_text() == pasted
        assert len(ui.session.items) == 2
        click(ui.session.items[0].copy)
        assert application.clipboard().text() == ui.session.items[0].text.toPlainText()
        click(ui.session.items[0].text)
        click(ui.shortcut)
        xdo("key", "ctrl+alt+g")
        assert ui.shortcut.value == "Ctrl+Alt+G"
        click(ui.session.search_button)
        xdo("type", "nonsense")
        assert ui.session.empty.isVisible()
        click(ui.session.search_button)
        click(ui.session.items[0].clear)
        click(ui.session.items[0].clear)
        assert not ui.session.items
        click(ui.navigation.button(1))
        click(ui.model)
        xdo("key", "End", "Return")
        os.environ["HF_HUB_OFFLINE"] = "1"
        click(ui.navigation.button(1))
        click(ui.model)
        xdo("key", "Home", "Return")
        wait(lambda: controller.state == "ready", 60)
        click(ui.back)
        print("PASS: focus change blocked paste, copy, clear and offline reload")
        click(ui.panel.action)
        wait(lambda: controller.state == "recording")
        return controller.recorder.stream
    finally:
        editor.terminate()
        editor.wait()


try:
    last_input = run()
finally:
    controller.shutdown()
assert last_input.closed
print("PASS: quit while recording released the microphone")

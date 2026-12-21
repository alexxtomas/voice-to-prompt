import json
import re
import sys
import time

from PySide6.QtCore import QProcess, QSettings, QTimer, Qt
from PySide6.QtGui import QCursor, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import audio, desktop
from .models import MODELS, SmartModel
from .hud import Hud
from .insights import measure
from .ui import ASSETS, CSS, Window, icon


class App:
    def __init__(self, settings=None):
        self.settings = settings if settings is not None else QSettings("VoiceToPrompt", "VoiceToPrompt")
        if sys.platform == "darwin":
            from .mac_audio import Microphone
            self.recorder = Microphone()
        else:
            self.recorder = audio.Microphone()
        self.process = None
        self.external = False
        self.state = "idle"
        self.desktop = None
        self.bound = False
        self.session = 0
        self.parts = []
        self.gesture = None
        self.mode = None
        self.clear_audio()
        self.tone = None
        self.hold = QTimer(singleShot=True, interval=165)
        self.hold.timeout.connect(self.begin_hold)
        self.second_tap = QTimer(singleShot=True, interval=350)
        shortcut = self.settings.value("shortcut", desktop.DEFAULT)
        self.ui = ui = Window(self.settings, audio.devices(), shortcut)
        try:
            self.desktop = desktop.integration(self.hotkey)
            self.bound = self.desktop.bind(shortcut)
            if not self.bound:
                ui.feedback.setText("Shortcut in use. Choose another combination.")
        except Exception as error:
            ui.shortcut_group.setEnabled(False)
            ui.shortcut.setText("Unavailable")
            ui.shortcut.setToolTip(str(error))

        if sys.platform == "darwin":
            # Qt's Cocoa plugin sends ApplicationActive on every Dock reopen,
            # even if the last window closed while the app was already active.
            QApplication.instance().applicationStateChanged.connect(self.reopen)
        if isinstance(self.desktop, desktop.Mac):
            ui.shortcut.toggled.connect(self.desktop.capture)
            ui.access.clicked.connect(self.desktop.request_access)
            QApplication.instance().applicationStateChanged.connect(self.refresh_access)
            self.refresh_access()
        ui.shortcut.toggled.connect(self.reset_gesture)
        ui.shortcut.changed.connect(self.bind)
        ui.panel.action.clicked.connect(self.toggle)
        ui.insights.practice.clicked.connect(self.practice)
        if sys.platform == "darwin" and QApplication.platformName() == "cocoa":
            from AppKit import NSSound
            self.tone = NSSound.alloc().initWithContentsOfFile_byReference_(str(ASSETS / "ready.wav"), False)
            if self.tone:
                self.tone.setVolume_(.4)
        for key, picker in (("mic", ui.mic), ("model", ui.model),
                            ("language", ui.language), ("style", ui.style_picker)):
            picker.currentIndexChanged.connect(
                lambda _, k=key, p=picker: self.settings.setValue(k, p.currentData()))
        ui.model.currentIndexChanged.connect(self.select)
        self.timer = QTimer(interval=40)
        self.timer.timeout.connect(self.tick)
        self.pressure_timer = QTimer(interval=10_000)
        self.pressure_timer.timeout.connect(self.adapt_model)
        self.escape = QShortcut(QKeySequence(Qt.Key_Escape), ui)
        self.escape.activated.connect(self.cancel)
        self.hud = Hud()
        self.hide = QTimer(singleShot=True, interval=2600)
        self.hide.timeout.connect(self.hud.dismiss)
        self.tray = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(ui.windowIcon(), ui)
            self.tray.setToolTip("Voice to Prompt")
            menu = QMenu(ui)
            menu.addAction("Show Voice to Prompt", self.show)
            menu.addAction("Copy latest transcript", self.copy_latest)
            menu.addAction("Cancel recording", self.cancel)
            menu.addSeparator()
            menu.addAction("Quit", QApplication.quit)
            self.tray.setContextMenu(menu)
            self.tray.activated.connect(lambda reason: self.show() if reason == QSystemTrayIcon.Trigger else None)
            self.tray.show()
            QApplication.setQuitOnLastWindowClosed(False)
        QApplication.instance().aboutToQuit.connect(self.shutdown)
        ui.show()
        self.select()

    def copy_latest(self):
        items = self.ui.session.items
        if items:
            items[0].copy.click()
            if self.state not in ("recording", "busy"):
                self.overlay("Transcript copied", True)
        elif self.state not in ("recording", "busy"):
            self.overlay("No recent dictations", True)

    def reopen(self, state):
        if state == Qt.ApplicationActive and (not self.ui.isVisible() or self.ui.isMinimized()):
            QTimer.singleShot(0, self.show)

    def refresh_access(self, *_):
        self.ui.access.setVisible(not self.desktop.access_granted())

    def show(self):
        if self.ui.isMinimized():
            self.ui.showNormal()
        else:
            self.ui.show()
        if not any(screen.availableGeometry().intersects(self.ui.frameGeometry())
                   for screen in QApplication.screens()):
            self.ui.move(QApplication.primaryScreen().availableGeometry().center() - self.ui.rect().center())
        self.ui.raise_()
        self.ui.activateWindow()

    def bind(self, value):
        shortcut = self.ui.shortcut
        previous = shortcut.value
        if value == "Ctrl+V":
            self.ui.feedback.setText("Reserved for paste. Try another shortcut.")
            return
        if not self.desktop.bind(value):
            self.ui.feedback.setText("Shortcut already in use. Try another or press Esc.")
            return
        self.settings.setValue("shortcut", value)
        self.settings.sync()
        if self.settings.status() != QSettings.NoError:
            self.settings.setValue("shortcut", previous)
            self.bound = self.desktop.bind(previous)
            self.ui.feedback.setText("Could not save your shortcut. Check file permissions.")
            return
        self.bound = True
        shortcut.value = value
        shortcut.setChecked(False)
        shortcut.setText(desktop.display_chord(value))
        hint = "Saved. Hold to dictate or double-tap for hands-free."
        if value == "Fn":
            hint = "Saved. If Fn switches languages, set the Globe key to Do Nothing in Keyboard settings."
        self.ui.feedback.setText(hint)
        if self.state == "ready":
            self.set_state("ready")

    def set_state(self, state, message=""):
        self.state = state
        if state == "ready" and self.smart:
            self.smart.normal_since = None
        if self.mode == "practice" and state in ("ready", "failed"):
            if message:
                self.ui.insights.tip.setText(message)
            self.mode = None
        panel = self.ui.panel
        short = desktop.display_chord(self.ui.shortcut.value)
        label, symbol, note = {
            "idle": (f"Download model  ·  {self.model.size}", "download",
                     "Download once to dictate offline. Audio stays on this device."),
            "downloading": ("Cancel download", None, "Downloading from Hugging Face…"),
            "loading": ("Loading model…", None, "Getting the local model ready…"),
            "ready": ("Start dictation", "mic", f"Hold {short} to speak. Release to paste."),
            "recording": ("Finish dictation", "stop", "Listening…"),
            "busy": ("Transcribing…", None, "Processing on this device…"),
            "failed": ("Retry", None, "Could not load the model."),
        }[state]
        if state == "ready" and not self.bound:
            note = "Choose another shortcut or use the button to record here."
        panel.title.setText({
            "idle": "Set up dictation", "downloading": "Downloading model", "loading": "Getting ready",
            "recording": "Listening…", "busy": "Transcribing…", "failed": "Model unavailable",
        }.get(state, "Dictate anywhere"))
        panel.action.setEnabled(state not in ("loading", "busy"))
        panel.action.setText(("  " if symbol else "") + label)
        panel.action.setAccessibleName(label)
        panel.action.setIcon(QIcon(icon(symbol, "#b44231" if symbol == "stop" else "#242426")) if symbol else QIcon())
        panel.action.setMinimumWidth(panel.action.sizeHint().width() + 4)
        panel.wave.setVisible(state == "recording")
        panel.wave.update()
        self.ui.controls.setEnabled(state in ("idle", "ready", "failed"))
        self.ui.shortcut_group.setEnabled(self.desktop is not None and state not in ("recording", "busy"))
        practice = self.mode == "practice" and state in ("recording", "busy")
        self.ui.insights.practice.setEnabled(state == "ready" or (practice and state == "recording"))
        self.ui.insights.practice.setText(
            ("Finish practice" if state == "recording" else "Reviewing…") if practice else "Start practice")
        if state in ("recording", "downloading", "failed") and not practice and not self.external:
            self.ui.navigation.button(0).click()
        if practice and state == "busy":
            self.ui.insights.tip.setText("Checking pace, pauses and possible fillers…")
        panel.note.setText(message or note)
        panel.note.setToolTip(message)
        if self.external and state != "recording":
            self.overlay(message or note, state != "busy")
        if isinstance(self.desktop, desktop.Mac):
            self.desktop.listen_for_cancel(self.external and state == "recording")

    def overlay(self, note, temporary=False):
        self.hide.stop()
        busy = self.state == "busy" and not temporary
        self.hud.message("Transcribing" if busy else note, busy)
        self.show_hud()
        if temporary:
            self.hide.start(850 if note == "Paste sent" else 2700)

    def show_hud(self):
        if not self.hud.isVisible() or self.hud.mode in ("held", "locked"):
            self.hud_screen = QApplication.screenAt(QCursor.pos()) or self.ui.screen()
        screen = self.hud_screen if self.hud_screen in QApplication.screens() else self.ui.screen()
        area = screen.availableGeometry()
        self.hud.move(area.center().x() - self.hud.width() // 2, area.bottom() - self.hud.height() - 34)
        self.hud.show()

    def select(self):
        self.stop_engine()
        self.smart = None
        selected = self.ui.model.currentData()
        self.ui.model.setToolTip("")
        if selected == "smart":
            cached = [key for key, model in MODELS.items() if model.cached()]
            if len(cached) == 2:
                self.smart = SmartModel()
                selected = self.smart.choose()
                self.ui.model.setToolTip("Use Nano when this Mac is low on memory.")
            else:
                selected = cached[0] if cached else "full"
                self.ui.model.setToolTip("Download both models separately to enable automatic switching.")
        self.set_variant(selected)
        if self.model.cached():
            self.load(False)
        else:
            self.set_state("idle")
            self.ui.navigation.button(0).click()

    def set_variant(self, variant):
        self.variant = variant
        self.model = MODELS[variant]
        self.ui.update_model(variant)

    def adapt_model(self):
        if self.state != "ready" or self.gesture or self.second_tap.isActive() or self.switching:
            return
        target = self.smart.choose(self.variant)
        if target == self.variant:
            return
        self.switching = target
        self.process.write(json.dumps({"switch": target}).encode() + b"\n")

    def load(self, download):
        self.stop_engine()
        self.switching = None
        self.set_state("downloading" if download else "loading")
        self.progress = -1
        self.process = process = QProcess(self.ui)
        process.setProcessChannelMode(QProcess.ForwardedErrorChannel)
        process.readyReadStandardOutput.connect(self.responses)
        process.finished.connect(self.exited)
        process.errorOccurred.connect(self.process_error)
        args = ["-m", "voice_to_prompt.engine", self.variant]
        if download:
            args.append("--download")
        process.start(sys.executable, args)

    def process_error(self, error):
        if error == QProcess.FailedToStart:
            self.exited()

    def exited(self, *_):
        self.timer.stop()
        self.recorder.close()
        self.clear_audio()
        if self.state != "failed":
            self.set_state("failed", "Model stopped. Retry or select a smaller model.")
        self.external = False

    def stop_engine(self):
        self.pressure_timer.stop()
        if self.process:
            process, self.process = self.process, None
            process.readyReadStandardOutput.disconnect()
            process.finished.disconnect()
            process.errorOccurred.disconnect()
            if process.state() != QProcess.NotRunning:
                process.kill()
                process.waitForFinished(1500)
            process.deleteLater()

    def responses(self):
        while self.process.canReadLine():
            response = json.loads(bytes(self.process.readLine()))
            if "progress" in response:
                if self.state == "downloading" and response["progress"] > self.progress:
                    self.progress = response["progress"]
                    self.ui.panel.note.setText(f"Downloading {self.model.size}  ·  {self.progress}%")
            elif "loading" in response:
                self.set_state("loading")
            elif "ready" in response:
                self.set_state("ready")
                if self.smart:
                    self.pressure_timer.start()
            elif "switched" in response:
                if response["switched"] != self.switching:
                    self.pressure_timer.stop()
                    self.ui.model.setToolTip("Switch failed. Check both downloads and reselect Smart.")
                self.set_variant(response["switched"])
                self.switching = None
            elif "partial" in response:
                if response["partial"] == self.session and self.state in ("recording", "busy"):
                    if "error" in response:
                        self.retry = True
                    elif response["text"]:
                        self.parts.append(response["text"])
            elif "fatal" in response or "error" in response:
                self.clear_audio()
                message = response.get("fatal") or response.get("error") or "Please retry."
                self.set_state("failed" if "fatal" in response else "ready", message[:110])
                self.ui.panel.note.setToolTip(message)
                self.external = False
            elif "text" in response:
                if self.retry:
                    self.retry = False
                    self.parts.clear()
                    self.request(bytes(self.full_audio))
                    continue
                text = response["text"]
                if self.parts:
                    language = self.ui.language.currentData()
                    if text:
                        self.parts.append(text)
                    joined = "".join(self.parts)
                    compact = language in ("zh", "ja") or (
                        language == "auto" and 2 * len(re.findall(r"[ぁ-ヿ㐀-鿿]", joined)) >
                        sum(c.isalpha() for c in joined))
                    text = joined if compact else " ".join(self.parts)
                try:
                    self.result(text)
                finally:
                    self.clear_audio()

    def clear_audio(self):
        self.released = None
        self.full_audio = None
        self.initial_focus = None
        self.target = None
        self.parts.clear()
        self.retry = False

    def reset_gesture(self):
        self.hold.stop()
        self.second_tap.stop()
        self.gesture = None

    def begin_hold(self):
        if isinstance(self.desktop, desktop.Mac) and not self.desktop.accept_hold():
            self.reset_gesture()
            return
        if self.state == "ready" and self.gesture in ("first", "second"):
            self.gesture = "held"
            self.start(not self.ui.isActiveWindow(), "held")

    def hotkey(self, edge, tapped=None):
        if edge == "discard":
            self.cancel()
            return
        if self.ui.shortcut.isChecked():
            if edge in ("down", "capture"):
                self.bind(tapped or self.ui.shortcut.value)
            return
        if edge == "cancel":
            if self.gesture == "held":
                self.cancel()
            self.reset_gesture()
            return
        if edge == "down":
            if self.gesture:
                return
            if self.state == "ready":
                if self.second_tap.isActive():
                    self.second_tap.stop()
                    self.gesture = "second"
                else:
                    self.gesture = "first"
                # Keep the longer guard for Option so ordinary Option shortcuts
                # do not arm the microphone. A short tap still does nothing.
                self.hold.start(120 if self.ui.shortcut.value == "Fn" and self.gesture == "first" else 165)
            elif self.state == "recording":
                self.gesture = "stop"
            else:
                self.gesture = "unavailable"
            return
        if edge != "up":
            return
        gesture, self.gesture = self.gesture, None
        self.hold.stop()
        if gesture == "first" and self.state == "ready":
            self.second_tap.start()
        elif gesture == "second" and self.state == "ready":
            self.start(not self.ui.isActiveWindow(), "locked")
        elif gesture in ("held", "stop") and self.state == "recording":
            self.finish()
        elif gesture == "unavailable" and self.state == "loading":
            self.overlay("Getting the model ready…", True)
        elif gesture == "unavailable" and self.state in ("idle", "failed"):
            self.ui.navigation.button(0).click()
            self.show()

    def practice(self):
        if self.state == "ready":
            self.start(False, "practice")
        elif self.state == "recording" and self.mode == "practice":
            self.finish()

    def toggle(self):
        if self.state in ("idle", "failed"):
            self.load(not self.model.cached())
        elif self.state == "downloading":
            self.stop_engine()
            self.set_state("idle")
        elif self.state == "ready":
            self.start(False)
        elif self.state == "recording":
            self.finish()

    def start(self, external, mode="button"):
        self.mode = mode
        self.session += 1
        self.second_tap.stop()
        self.clear_audio()
        self.external = external
        self.hide.stop()
        self.hud.dismiss()
        if external and isinstance(self.desktop, desktop.Mac) and QApplication.platformName() == "cocoa":
            # Capture the original app before opening the microphone and the overlay.
            self.initial_focus = self.desktop.begin_target()
        try:
            self.recorder.start(self.ui.mic.currentData())
        except Exception as error:
            self.recorder.close()
            self.set_state("ready", str(error)[:105])
            self.external = False
            return
        self.started = None
        self.ui.panel.wave.reset()
        self.set_state("recording")
        self.timer.start()
        self.tick()
        if external and self.initial_focus is None:
            self.target = self.focused_field()

    def tick(self):
        if not self.recorder.stream.active:
            self.finish()
            return
        if self.recorder.recording is None:
            self.ui.panel.note.setText("Opening microphone…")
            return
        if self.started is None:
            self.started = time.monotonic()
            if self.external:
                self.hud.listen(self.mode, desktop.display_chord(self.ui.shortcut.value))
                self.show_hud()
            if self.tone and self.ui.sound.isChecked():
                self.tone.stop()
                self.tone.play()
        seconds = int(time.monotonic() - self.started)
        if seconds >= (60 if self.mode == "practice" else 300):
            self.finish()
            return
        self.recorder.drain()
        if sys.platform == "darwin" and not self.retry:
            if segment := self.recorder.recording.segment():
                self.request(segment, partial=self.session)
        wave = self.ui.panel.wave
        wave.samples.append(self.recorder.level)
        wave.update()
        stamp = f"{seconds // 60:02}:{seconds % 60:02}"
        if self.mode == "practice":
            self.ui.insights.tip.setText(f"{stamp}  /  01:00    ·    Listening    ·    Esc to discard")
        mode = {"held": "Release to finish", "locked": "Hands-free", "button": "Listening",
                "practice": "Practice"}[self.mode]
        self.ui.panel.note.setText(f"{stamp}   ·   {mode}   ·   Esc here to cancel")
        if self.external:
            self.hud.update_level(stamp, self.recorder.level)

    def cancel(self):
        if self.state == "recording":
            self.timer.stop()
            self.recorder.close()
            self.session += 1
            self.reset_gesture()
            self.clear_audio()
            self.set_state("ready", "Recording discarded.")
            self.external = False

    def finish(self):
        self.released = time.monotonic()
        self.timer.stop()
        self.reset_gesture()
        try:
            data = self.recorder.finish()
            self.full_audio = self.recorder.recording.data
            if self.retry:
                data = bytes(self.full_audio)
                self.parts.clear()
                self.retry = False
        except Exception as error:
            self.clear_audio()
            self.set_state("ready", str(error)[:105])
            self.external = False
            return
        finally:
            self.recorder.close()
        self.seconds = len(self.full_audio) / (4 * 16000)
        self.set_state("busy")
        self.submitted = time.monotonic()
        self.request(data)

    def request(self, data, **extra):
        style = "verbatim" if self.mode == "practice" else self.ui.style_picker.currentData()
        request = dict(language=self.ui.language.currentData(), style=style,
                       bytes=len(data), **extra)
        self.process.write(json.dumps(request).encode() + b"\n")
        self.process.write(data)

    def focused_field(self):
        try:
            return self.desktop.target()
        except Exception:
            # Dictation and clipboard delivery also work without Accessibility.
            return None

    def deliver(self, text):
        clipboard = QApplication.clipboard()
        clipboard.setText(text)
        paste = "⌘V" if sys.platform == "darwin" else "Ctrl+V"
        fallback = f"Copied · Press {paste} to paste"
        if clipboard.text() != text:
            return "Clipboard unavailable. Use Copy latest transcript in the tray menu."
        if self.recorder.overflow:
            return "Audio dropped · Copied for review"
        if self.initial_focus is not None:
            if not self.initial_focus.done():
                return f"Focus check timed out · {fallback}"
            if self.initial_focus.exception():
                return f"Focus check failed · {fallback}"
            self.target = self.initial_focus.result()
            if not self.desktop.access_granted():
                return f"Enable Accessibility · {fallback}"
        if not self.target:
            return f"No text field at start · {fallback}"
        if self.ui.isActiveWindow():
            return f"Focus changed · {fallback}"
        current = self.focused_field()
        if not current:
            return f"No text field at finish · {fallback}"
        if self.target != current or (isinstance(self.desktop, desktop.Mac)
                                      and self.desktop.front_pid() != self.target[0]):
            return f"Focus changed · {fallback}"
        try:
            self.desktop.paste()
        except Exception:
            return f"Paste failed · {fallback}"
        return "Paste sent"

    def result(self, text):
        received = time.monotonic()
        message = "No speech detected. Try again."
        if self.mode == "practice":
            if text and not self.recorder.overflow:
                self.ui.insights.feedback(measure(self.full_audio, text), text)
                self.set_state("ready")
            else:
                self.set_state("ready", "Practice incomplete. Check your microphone and try again.")
            return
        if text:
            message = "Transcript ready to edit or copy."
            if self.external:
                message = self.deliver(text)
            elif self.recorder.overflow:
                message = "Some audio was lost. Review the transcript before pasting."
            if self.released is not None:
                delivered = time.monotonic()
                name = "2B" if self.variant == "full" else "Nano"
                self.ui.model_status.setToolTip(
                    f"Last dictation · {name} · {self.seconds:.1f} s of audio\n"
                    f"Finish capture · {1000 * (self.submitted - self.released):.0f} ms\n"
                    f"Wait for text · {1000 * (received - self.submitted):.0f} ms\n"
                    f"Delivery · {1000 * (delivered - received):.0f} ms")
            # Deliver the text before any history, layout or statistics work.
            self.ui.add_transcript(text, self.seconds)
            if not self.recorder.overflow and self.ui.insights.enabled:
                self.ui.insights.record(measure(self.full_audio, text))
        self.set_state("ready", message)
        self.external = False

    def shutdown(self):
        self.reset_gesture()
        self.timer.stop()
        self.recorder.shutdown()
        self.clear_audio()
        if self.desktop:
            self.desktop.close()
        self.stop_engine()


if __name__ == "__main__":
    if sys.platform == "darwin" and sys.argv[1:] == ["--check-focus"]:
        sys.exit(desktop.check_focus())
    application = QApplication(sys.argv)
    application.setApplicationDisplayName("Voice to Prompt")
    application.setStyle("Fusion")
    application.setStyleSheet(CSS)
    controller = App()
    sys.exit(application.exec())

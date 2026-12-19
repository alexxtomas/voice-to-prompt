import sys

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

from . import desktop


class Shortcut(QPushButton):
    """Own key handling only while the user is editing this shortcut."""

    changed = Signal(str)
    feedback = Signal(str)

    def __init__(self, value):
        super().__init__()
        self.value = value
        self.setCheckable(True)
        self.setObjectName("shortcut")
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName("Change dictation shortcut")
        self.setToolTip("Click to change the shortcut")
        self.toggled.connect(self.capture)
        self.setText(desktop.display_chord(value))

    def capture(self, active):
        if active:
            # Cocoa buttons can be clicked without taking focus from a text editor.
            self.setFocus(Qt.MouseFocusReason)
            QApplication.instance().installEventFilter(self)
            self.setText("Press keys…")
            self.feedback.emit("Tap Fn or Option alone, or press a combination. Esc cancels."
                               if sys.platform == "darwin" else "Press a combination. Esc cancels.")
        else:
            QApplication.instance().removeEventFilter(self)
            self.setText(desktop.display_chord(self.value))

    def cancel(self):
        if self.isChecked():
            self.setChecked(False)
            self.feedback.emit("Shortcut unchanged.")

    def eventFilter(self, target, event):
        if not self.isChecked():
            return False
        kind = event.type()
        if (kind == QEvent.WindowDeactivate and target is self.window()
                or kind in (QEvent.Hide, QEvent.FocusOut) and target is self
                or kind == QEvent.MouseButtonPress and isinstance(target, QWidget)
                and not self.parentWidget().isAncestorOf(target)):
            self.cancel()
            return False
        if kind == QEvent.ShortcutOverride:
            # Claim even combinations already used by the text editor or Escape.
            event.accept()
            return True
        if kind not in (QEvent.KeyPress, QEvent.KeyRelease):
            return False
        if event.isAutoRepeat():
            return True
        if event.key() == Qt.Key_Escape:
            self.cancel()
        elif event.key() in desktop.MODIFIER_KEYS:
            mods = event.modifiers()
            flag = desktop.MODIFIER_KEYS[event.key()]
            mods = mods | flag if kind == QEvent.KeyPress else mods & ~flag
            self.setText(desktop.modifier_label(mods) or "Press keys…")
        elif kind == QEvent.KeyPress:
            value = desktop.chord(event)
            if value:
                self.changed.emit(value)
            else:
                self.setText("Try again…")
                modifier = "⌘, ⌥ or ⌃" if sys.platform == "darwin" else "Ctrl, Alt or Super"
                self.feedback.emit(f"Use {modifier} with a key, or press F1–F19.")
        return True

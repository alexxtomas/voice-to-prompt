"""One non-activating surface for capture, decoding and delivery."""
from collections import deque
import math
import sys
import time

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QApplication, QWidget


def reduced_motion():
    if sys.platform == "darwin" and QApplication.platformName() == "cocoa":
        from AppKit import NSWorkspace
        return NSWorkspace.sharedWorkspace().accessibilityDisplayShouldReduceMotion()
    return False


class Hud(QWidget):
    def __init__(self):
        super().__init__(None, Qt.ToolTip | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                         Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(560, 74)
        self.font_ui = QFont(QApplication.font())
        self.font_ui.setPixelSize(13)
        self.font_ui.setWeight(QFont.Medium)
        self.clock = QFont("Menlo" if sys.platform == "darwin" else "monospace")
        self.clock.setPixelSize(14)
        self.clock.setWeight(QFont.DemiBold)
        self.samples = deque(maxlen=27)
        self.motion = QVariantAnimation(self)
        self.motion.valueChanged.connect(self.progress)
        self.motion.finished.connect(self.settled)
        self.pulse = QTimer(self, interval=33)
        self.pulse.timeout.connect(self.update)
        self.span = 0.
        self.opening = 0.
        self.mode = ""
        self.note = ""
        self.stamp = "00:00"

    def transition(self, width):
        self.motion.stop()
        self.start_width, self.end_width = self.span, width
        self.start_open, self.end_open = self.opening, float(bool(width))
        self.motion.setStartValue(0.)
        self.motion.setEndValue(1.)
        self.motion.setDuration(0 if reduced_motion() else (175 if width else 135))
        self.motion.setEasingCurve(QEasingCurve.OutCubic if width else QEasingCurve.InCubic)
        self.motion.start()

    def progress(self, t):
        self.span = self.start_width + t * (self.end_width - self.start_width)
        self.opening = self.start_open + t * (self.end_open - self.start_open)
        self.update()

    def settled(self):
        if not self.end_width:
            self.hide()
            self.pulse.stop()

    def dismiss(self):
        self.transition(0)

    def listen(self, mode, shortcut):
        self.mode = mode
        self.stamp = "00:00"
        self.samples.clear()
        self.samples.extend([0.] * self.samples.maxlen)
        self.note = f"{shortcut} to stop" if mode == "locked" else "Release to paste"
        self.heard = False
        self.setAccessibleName(f"Recording. {self.note}")
        self.transition(243 + QFontMetrics(self.font_ui).horizontalAdvance(self.note))
        self.pulse.stop()

    def update_level(self, stamp, level):
        self.stamp = stamp
        self.heard |= level > .003
        self.samples.append(max(level, self.samples[-1] * .53))
        self.update()

    def message(self, note, busy=False):
        self.mode = "busy" if busy else "notice"
        self.setAccessibleName(note)
        metrics = QFontMetrics(self.font_ui)
        self.note = metrics.elidedText(note, Qt.ElideRight, self.width() - 96)
        self.transition(metrics.horizontalAdvance(self.note) + (74 if busy else 48))
        if busy and not reduced_motion():
            self.pulse.start()
        else:
            self.pulse.stop()

    def paintEvent(self, event):
        if self.span < 2:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.translate(self.width() / 2, 35 + (1 - self.opening) * 11)
        painter.setOpacity(self.opening)
        # Keep the bezel and its shadow on the same translucent surface.
        w = max(50., self.span)
        x = -w / 2
        pill = QRectF(x, -23, w, 46)
        painter.setPen(Qt.NoPen)
        for radius in (2, 4, 7, 10):
            painter.setBrush(QColor(0, 0, 0, 13))
            painter.drawRoundedRect(pill.adjusted(-radius, 3-radius, radius, 3+radius),
                                    23+radius, 23+radius)
        surface = QLinearGradient(0, -23, 0, 23)
        surface.setColorAt(0, QColor("#343230"))
        surface.setColorAt(1, QColor("#191817"))
        painter.setBrush(surface)
        painter.setPen(QPen(QColor(255, 249, 235, 80), 1))
        painter.drawRoundedRect(pill, 23, 23)
        painter.setClipRect(pill.adjusted(12, 0, -12, 0))
        painter.setOpacity(self.opening ** 2)
        painter.setFont(self.font_ui)
        ivory = QColor("#fff9ee")
        painter.setPen(ivory)
        now = time.monotonic()
        if self.mode == "notice":
            painter.drawText(pill, Qt.AlignCenter, self.note)
            return
        if self.mode == "busy":
            painter.drawText(pill.adjusted(26, 0, 0, 0), Qt.AlignCenter, self.note)
            for i in range(3):
                pulse = math.sin(now * 10 - i * .9) if self.pulse.isActive() else 0
                painter.setPen(QPen(QColor("#e8cca8"), 2.5, Qt.SolidLine, Qt.RoundCap))
                painter.drawLine(QPointF(x+23+i*5, -4-pulse*2), QPointF(x+23+i*5, 4+pulse*2))
            return
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(255, 93, 48, 48))
        radius = 7 + min(2, self.samples[-1] * 30)
        painter.drawEllipse(QPointF(x+23, 0), radius, radius)
        painter.setBrush(QColor("#ff6339"))
        painter.drawEllipse(QPointF(x+23, 0), 4.3, 4.3)
        painter.setPen(ivory)
        painter.setFont(self.clock)
        painter.drawText(QRectF(x+37, -20, 51, 40), Qt.AlignVCenter, self.stamp)
        for i, amplitude in enumerate(self.samples):
            h = min(13, .45 + amplitude ** .53 * 38)
            color = QColor("#ffe5bd" if h > 8 else "#fcf6eb")
            color.setAlphaF(.25 + .75 * (i+1) / len(self.samples))
            painter.setPen(QPen(color, 2.3, Qt.SolidLine, Qt.RoundCap))
            bar = x + 98 + i * 3.8
            painter.drawLine(QPointF(bar, -h), QPointF(bar, h))
        painter.setPen(QColor("#5c5751"))
        painter.drawLine(QPointF(x+212, -8), QPointF(x+212, 8))
        painter.setFont(self.font_ui)
        painter.setPen(QColor("#e6dfd4"))
        hint = self.note
        if not self.heard and self.stamp >= "00:04":
            hint = "Check mic"
            painter.setPen(QColor("#ffb393"))
        painter.drawText(pill.adjusted(225, 0, -12, 0), Qt.AlignVCenter, hint)

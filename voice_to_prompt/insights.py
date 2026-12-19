"""Local speech estimates. Only numeric summaries cross the session boundary."""
from dataclasses import asdict, dataclass
from datetime import date
import json
import re
from statistics import median

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QToolTip, QVBoxLayout, QWidget


@dataclass(frozen=True)
class Sample:
    day: int
    words: int
    seconds: float
    pauses: int

    @property
    def wpm(self):
        return round(60 * self.words / self.seconds)


def measure(data, text):
    # Estimate internal quiet intervals in 20 ms frames, ignoring the silence
    # before the first and after the last voiced frame. No extra inference.
    if not data or len(data) < 16000 * 4 * 10:
        return None
    samples = np.frombuffer(data, dtype="<f4")
    frames = samples[:len(samples) // 320 * 320].reshape(-1, 320)
    rms = np.sqrt(np.mean(frames ** 2, axis=1))
    floor, peak = np.percentile(rms, (10, 95))
    threshold = max(.0006, min(max(floor * 2.5, peak * .045), peak * .25))
    voiced = np.flatnonzero(rms >= threshold)
    if not len(voiced):
        return None
    seconds = float(voiced[-1] - voiced[0] + 1) / 50
    # Space-based word counts do not represent Chinese or Japanese speech.
    words = len(re.findall(r"\b\w+(?:['’-]\w+)*\b", text))
    if seconds < 10 or words < 5 or re.search(r"[ぁ-ヿ㐀-鿿]", text):
        return None
    gaps = np.diff(voiced) - 1
    return Sample(date.today().toordinal(), words, seconds, int(np.count_nonzero(gaps >= 35)))


class Trend(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(118)
        self.samples = []
        self.setMouseTracking(True)
        self.setAccessibleName("Pace in words per minute, oldest to newest")

    def plot(self, samples):
        self.samples = samples[-30:]
        self.setVisible(len(self.samples) >= 2)
        self.setAccessibleDescription(", ".join(str(s.wpm) for s in self.samples))
        self.update()

    def mouseMoveEvent(self, event):
        if not self.samples:
            return
        i = min(len(self.samples) - 1, int(event.position().x() * len(self.samples) / self.width()))
        sample = self.samples[i]
        day = date.fromordinal(sample.day).strftime("%b %d")
        QToolTip.showText(event.globalPosition().toPoint(),
                          f"{day}   ·   {sample.wpm} words/min   ·   {sample.pauses} pauses", self)

    def paintEvent(self, event):
        if not self.samples:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        font = painter.font()
        font.setPixelSize(12)
        painter.setFont(font)
        width = self.width()
        values = [sample.wpm for sample in self.samples]
        baseline = self.height() - 3
        ceiling = max(values) * 1.33
        step = width / len(values)
        stroke = min(38, step * .50)
        painter.setPen(QPen(QColor("#e4e0d9"), 1))
        painter.drawLine(QPointF(0, baseline), QPointF(width, baseline))
        y = baseline * (1 - median(values) / ceiling)
        painter.setPen(QPen(QColor("#807767"), 1, Qt.DashLine))
        painter.drawLine(QPointF(0, y), QPointF(width, y))
        for i, value in enumerate(values):
            height = baseline * value / ceiling
            color = "#d8502d" if i == len(values)-1 else "#c9c4ba"
            painter.setBrush(QColor(color))
            painter.setPen(Qt.NoPen)
            x = (i + .5) * step
            painter.drawRoundedRect(QRectF(x - stroke/2, baseline-height, stroke, height), 3, 3)
            if step >= 38:
                painter.fillRect(QRectF(x - 16, baseline-height-21, 32, 18), QColor("white"))
                painter.setPen(QColor("#625b52"))
                painter.drawText(QRectF(x - step/2, baseline-height-23, step, 20),
                                 Qt.AlignCenter, str(value))


def caption(text="", style="muted"):
    label = QLabel(text, objectName=style)
    label.setTextFormat(Qt.PlainText)
    label.setWordWrap(True)
    return label


class Insights(QWidget):
    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.samples = []
        self.enabled = settings.value("savePace", True, type=bool)
        self.load()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        top = QHBoxLayout()
        top.addWidget(QLabel("DICTATION PACE   /   30 DAYS", objectName="eyebrow"))
        top.addStretch()
        self.clear = QPushButton("Clear history", objectName="subtle")
        self.clear.setCursor(Qt.PointingHandCursor)
        self.confirm = QTimer(self, singleShot=True, interval=4000)
        self.confirm.timeout.connect(self.render_history)
        self.clear.clicked.connect(self.erase)
        top.addWidget(self.clear)
        layout.addLayout(top)
        self.latest = caption("", "number")
        layout.addWidget(self.latest)
        self.comparison = caption("", "body")
        layout.addWidget(self.comparison)
        self.trend = Trend()
        layout.addWidget(self.trend)
        self.legend = caption()
        layout.addWidget(self.legend)
        layout.addSpacing(9)
        panel = QFrame(objectName="tint")
        lesson = QVBoxLayout(panel)
        lesson.setContentsMargins(20, 17, 20, 18)
        lesson.setSpacing(10)
        layout.addWidget(panel)
        title = QHBoxLayout()
        lesson.addLayout(title)
        title.addWidget(QLabel("One-minute practice", objectName="subhead"))
        title.addStretch()
        self.tip = caption("Explain a technical decision in one minute. Start with your recommendation, "
                           "then give one reason and a trade-off.", "body")
        lesson.addWidget(self.tip)
        self.practice = QPushButton("Start practice", objectName="plain")
        self.practice.setCursor(Qt.PointingHandCursor)
        title.addWidget(self.practice)
        lesson.addWidget(caption("Uses a literal transcript to estimate fillers. Nothing is pasted or saved."))
        layout.addStretch()
        self.render_history()

    def load(self):
        try:
            rows = json.loads(self.settings.value("paceHistory", "[]"))
            self.samples = [Sample(**row) for row in rows if row["seconds"] >= 10]
        except (ValueError, KeyError, TypeError):
            self.samples = []
        self.prune()

    def prune(self):
        today = date.today().toordinal()
        current = [s for s in self.samples if 0 <= today - s.day < 30]
        if current != self.samples:
            self.samples = current
            self.save()

    def save(self):
        if self.samples:
            self.settings.setValue("paceHistory", json.dumps([asdict(s) for s in self.samples]))
        else:
            self.settings.remove("paceHistory")

    def tracking(self, enabled):
        self.settings.setValue("savePace", enabled)
        self.enabled = enabled
        self.render_history()

    def erase(self):
        if not self.confirm.isActive():
            self.confirm.start()
            self.clear.setText("Confirm deletion")
            return
        self.samples.clear()
        self.save()
        self.render_history()

    def record(self, sample):
        if sample and self.enabled:
            self.prune()
            self.samples.append(sample)
            self.save()
            self.render_history()

    def render_history(self):
        self.confirm.stop()
        self.clear.setText("Clear history")
        self.clear.setVisible(bool(self.samples))
        self.trend.plot(self.samples)
        if not self.samples:
            self.latest.setText("Find your pace" if self.enabled else "Pace history paused")
            self.comparison.setText(
                "Dictate for at least 10 seconds to see your pace and pauses. "
                "After six dictations, compare your pace with your earlier recordings."
                if self.enabled else "Turn on pace history in Settings to track changes over time.")
            self.legend.setText("Only counts and timing are stored on this device. Clear them here at any time.")
            return
        last = self.samples[-1]
        earlier = [s.wpm for s in self.samples[:-1]]
        self.latest.setText(f"{last.wpm} words/min")
        pause = "pause" if last.pauses == 1 else "pauses"
        detail = f"Latest dictation  ·  {last.words} words  ·  {last.pauses} {pause} of 0.7 s or more"
        if len(earlier) >= 5:
            rank = round(100 * sum(v < last.wpm for v in earlier) / len(earlier))
            detail += f"\nFaster than {rank}% of your {len(earlier)} previous dictations."
        self.comparison.setText(detail)
        recent = self.trend.samples
        if not self.enabled:
            self.legend.setText("History paused in Settings. Existing estimates remain available for 30 days.")
        elif len(recent) == 1:
            self.legend.setText("Your next dictation will start the chart. These estimates include pauses.")
        else:
            midpoint = median(s.wpm for s in recent)
            self.legend.setText(f"Last {len(recent)} dictations  ·  Median {midpoint:.0f} words/min  ·  "
                                "Latest in orange. Hover for details.")

    def feedback(self, sample, text):
        if not sample:
            self.tip.setText("Try at least 10 seconds of speech. Word counts need spaces between words.")
            return
        fillers = re.findall(r"\b(?:e+h+|e{2,}|uh+|um+|m{2,}|h+m+)\b", text.casefold())
        if fillers:
            tip = f"Try replacing the first “{fillers[0]}” with a moment of silence."
        elif not sample.pauses and sample.seconds >= 20:
            tip = "Try a short pause between your recommendation and the reason."
        else:
            tip = "Try the same explanation in fewer words. Keep the key trade-off."
        count = len(fillers)
        filler = "possible filler" if count == 1 else "possible fillers"
        pauses = "pause" if sample.pauses == 1 else "pauses"
        self.tip.setText(f"{sample.wpm} words/min  ·  {sample.pauses} {pauses}  ·  {count} {filler}"
                         f" ({100 * count / sample.words:.1f} per 100 words)\n{tip}")

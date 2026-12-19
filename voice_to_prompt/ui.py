from collections import deque
from datetime import datetime
from pathlib import Path
import sys

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QStackedWidget,
    QVBoxLayout, QWidget,
)

from .insights import Insights
from .models import DEFAULT_MODEL, LANGUAGES, MODELS
from .shortcut import Shortcut

ASSETS = Path(__file__).parent / "assets"
INK = "#282522"


def icon(name, color=INK, size=18):
    if name == "logo":
        pic = QPixmap(str(ASSETS / "app-icon.png")).scaled(
            size * 2, size * 2, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        pic.setDevicePixelRatio(2)
        return pic
    files = {"mic": "microphone", "download": "download-simple", "stop": "stop-fill",
             "arrow": "caret-down"}
    file = ASSETS / "phosphor" / f"{files.get(name, name)}.svg"
    svg = file.read_bytes().replace(b"currentColor", color.encode())
    pic = QPixmap(size * 2, size * 2)
    pic.fill(Qt.transparent)
    painter = QPainter(pic)
    QSvgRenderer(svg).render(painter)
    painter.end()
    pic.setDevicePixelRatio(2)
    return pic


def glyph(*args):
    label = QLabel()
    label.setPixmap(icon(*args))
    return label


def label(text, style="", wrap=False):
    item = QLabel(text, objectName=style)
    item.setTextFormat(Qt.PlainText)
    item.setWordWrap(wrap)
    return item


def button(name, text="", title="", style="tool"):
    item = QPushButton(text, objectName=style)
    item.setCursor(Qt.PointingHandCursor)
    item.setAccessibleName(title or text)
    if title:
        item.setToolTip(title)
    if name:
        item.setIcon(QIcon(icon(name, INK, 20)))
        item.setIconSize(QSize(19, 19))
    return item


def box(style, padding=0, spacing=0):
    frame = QFrame(objectName=style)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(padding, padding, padding, padding)
    layout.setSpacing(spacing)
    return frame, layout


def row(parent, spacing=8):
    layout = QHBoxLayout()
    layout.setSpacing(spacing)
    parent.addLayout(layout)
    return layout


class Wave(QWidget):
    def __init__(self, color="white"):
        super().__init__()
        self.color = color
        self.setFixedSize(114, 38)
        self.samples = deque(maxlen=23)
        self.reset()

    def reset(self):
        self.samples.clear()
        self.samples.extend([0] * self.samples.maxlen)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        color = QColor(self.color)
        for i, amplitude in enumerate(self.samples):
            color.setAlphaF(.35 + .65 * (i + 1) / len(self.samples))
            p.setPen(QPen(color, 3, Qt.SolidLine, Qt.RoundCap))
            h = min(16, .6 + amplitude ** .55 * 44)
            p.drawLine(QPointF(2 + i*5, 19-h), QPointF(2 + i*5, 19+h))


class RecorderPanel(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(190)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 21, 20, 22)
        layout.setSpacing(7)
        self.title = label("Dictate anywhere", "hero")
        layout.addWidget(self.title)
        self.note = label("", "note", True)
        self.note.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.note.setMaximumWidth(350)
        self.note.setMinimumHeight(40)
        self.note.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        layout.addWidget(self.note)
        layout.addStretch()
        actions = row(layout, 16)
        self.action = button(None, style="action")
        self.action.setFixedHeight(39)
        self.wave = Wave()
        actions.addWidget(self.action)
        actions.addWidget(self.wave)
        actions.addStretch()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        path = QPainterPath()
        area = QRectF(self.rect())
        path.addRoundedRect(area, 16, 16)
        p.setClipPath(path)
        finish = QLinearGradient(0, 0, area.width(), area.height())
        finish.setColorAt(0, QColor("#191817"))
        finish.setColorAt(1, QColor("#39342f"))
        p.fillPath(path, finish)
        # Etched contour lines recall the five blades of the Dock mark.
        for i in range(38):
            curve = QPainterPath()
            right = area.width()
            x = right - 244 + i * 5.2
            curve.moveTo(x, area.height()+12)
            curve.cubicTo(x+150, area.height()*.48, right-175+i*3, 25-i*3,
                          right+14, 102-i*4)
            p.setPen(QPen(QColor(248, 219, 180, 85-i), 1))
            p.drawPath(curve)


class Picker(QComboBox):
    def __init__(self, items, selected):
        super().__init__()
        for key, label in items.items():
            self.addItem(label, key)
        self.setCurrentIndex(max(0, self.findData(selected)))
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)

    def wheelEvent(self, event):
        event.ignore()

    def paintEvent(self, event):
        p = QPainter(self)
        color = "#282522" if self.isEnabled() else "#9393a1"
        p.setPen(QColor(color))
        if self.hasFocus() or self.underMouse():
            p.setBrush(QColor("#f4f1eb"))
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(self.rect(), 7, 7)
            p.setPen(QColor("#343039"))
        text = self.fontMetrics().elidedText(self.currentText(), Qt.ElideRight, self.width() - 42)
        p.drawText(self.rect().adjusted(7, 0, -31, 0), Qt.AlignVCenter | Qt.AlignRight, text)
        p.drawPixmap(self.width()-23, (self.height()-16)//2, icon("arrow", color, 16))


class Transcript(QFrame):
    def __init__(self, value, remove):
        super().__init__(objectName="entry")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 9, 12, 12)
        top = row(layout, 4)
        top.addWidget(glyph("clock", "#797670", 15))
        top.addWidget(label(datetime.now().strftime("%H:%M"), "muted"))
        top.addStretch()
        self.copy = button("copy", title="Copy transcript")
        self.clear = button("trash", title="Delete transcript")
        top.addWidget(self.copy)
        top.addWidget(self.clear)
        self.text = QPlainTextEdit()
        self.text.setAccessibleName("Transcript")
        self.text.setPlainText(value)
        self.text.setTabChangesFocus(True)
        self.text.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.text.setPlaceholderText("Edit transcript")
        self.text.setFixedHeight(65)
        self.text.textChanged.connect(self.reflow)
        layout.addWidget(self.text)
        self.clear.clicked.connect(lambda: remove(self))
        self.copy.clicked.connect(self.copy_text)
        self.reset = QTimer(self, singleShot=True, interval=1400)
        self.reset.timeout.connect(lambda: self.copy.setIcon(QIcon(icon("copy"))))

    def copy_text(self):
        QApplication.clipboard().setText(self.text.toPlainText())
        self.copy.setIcon(QIcon(icon("check", "#aa4526")))
        self.reset.start()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.reflow()

    def reflow(self):
        width = max(120, self.width() - 48)
        height = self.text.fontMetrics().boundingRect(
            0, 0, width, 2000, Qt.TextWrapAnywhere, self.text.toPlainText()
        ).height()
        self.text.setFixedHeight(min(180, max(50, height + 15)))
        self.setFixedHeight(self.text.height() + 63)


class Session(QWidget):
    def __init__(self):
        super().__init__()
        self.items = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(9)
        top = row(layout)
        top.addWidget(label("RECENT DICTATIONS", "eyebrow"))
        top.addStretch()
        self.search = QLineEdit(placeholderText="Find a transcript")
        self.search.setClearButtonEnabled(True)
        self.search.setMaximumWidth(200)
        self.search.hide()
        self.search_button = button("magnifying-glass", title="Search transcripts")
        self.search_button.setCheckable(True)
        self.search_button.toggled.connect(self.toggle_search)
        self.search.textChanged.connect(self.filter)
        top.addWidget(self.search)
        top.addWidget(self.search_button)
        self.empty, empty = box("empty", 12, 6)
        empty.addStretch()
        empty.addWidget(glyph("waveform", "#998979", 42), alignment=Qt.AlignCenter)
        self.caption = label("Your dictations will appear here", "subhead")
        empty.addWidget(self.caption, alignment=Qt.AlignCenter)
        empty.addWidget(label("Transcripts stay here until you quit.", "muted"), alignment=Qt.AlignCenter)
        empty.addStretch()
        layout.addWidget(self.empty, 1)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        container, self.list = box("list", 0, 10)
        self.list.addStretch()
        self.scroll.setWidget(container)
        layout.addWidget(self.scroll, 1)
        self.filter()

    def toggle_search(self, visible):
        self.search.setVisible(visible)
        if visible:
            self.search.setFocus()
        else:
            self.search.clear()

    def filter(self):
        query = self.search.text().strip().casefold()
        any_match = False
        for item in self.items:
            match = query in item.text.toPlainText().casefold()
            item.setVisible(match)
            any_match |= match
        self.empty.setVisible(not any_match)
        self.scroll.setVisible(any_match)
        self.caption.setText("No matches" if query else "Your dictations will appear here")
        self.search_button.setEnabled(bool(self.items))

    def add(self, text):
        self.search_button.setChecked(False)
        item = Transcript(text, self.remove)
        self.items.insert(0, item)
        self.list.insertWidget(0, item)
        self.filter()
        self.scroll.verticalScrollBar().setValue(0)

    def remove(self, item):
        self.items.remove(item)
        self.list.removeWidget(item)
        item.deleteLater()
        if not self.items:
            self.search_button.setChecked(False)
        self.filter()


class Window(QWidget):
    def __init__(self, settings, devices, shortcut):
        super().__init__()
        self.setWindowTitle("Voice to Prompt")
        self.setWindowIcon(QIcon(icon("logo", "white", 128)))
        self.setObjectName("window")
        self.resize(1110, 690)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 10, 10)
        layout.setSpacing(12)
        rail, nav = box("rail", 0, 5)
        rail.setFixedWidth(178 if sys.platform == "darwin" else 196)
        nav.setContentsMargins(0, 19, 0, 8)
        logo = row(nav, 7)
        logo.addSpacing(6)
        logo.addWidget(glyph("logo", INK, 30))
        logo.addWidget(label("Voice to Prompt", "brand"))
        logo.addStretch()
        nav.addSpacing(22)
        self.pages = QStackedWidget()
        self.navigation = QButtonGroup(self)
        for i, name, title in ((0, "mic", "Dictation"), (3, "waveform", "Insights"),
                               (1, "gear-six", "Settings"), (2, "question", "How to use")):
            if i == 2:
                nav.addStretch()
                self.model_status = label("", "localModel")
                nav.addWidget(self.model_status)
                nav.addSpacing(8)
            tab = button(name, "  " + title, style="nav")
            tab.setFixedHeight(41)
            tab.setCheckable(True)
            self.navigation.addButton(tab, i)
            nav.addWidget(tab)
        self.navigation.button(0).setChecked(True)
        self.navigation.idClicked.connect(self.pages.setCurrentIndex)
        layout.addWidget(rail)
        content, body = box("content", 29, 22)
        layout.addWidget(content, 1)
        header = row(body)
        self.heading = label("", "title")
        header.addWidget(self.heading)
        header.addStretch()
        header.addWidget(glyph("lock-key", "#69645d", 16))
        header.addWidget(label("On device", "local"))
        columns = row(body, 22)
        columns.addWidget(self.pages, 1)
        main, home = box("main", 0, 21)
        self.panel = RecorderPanel()
        home.addWidget(self.panel)
        self.session = Session()
        home.addWidget(self.session, 1)
        self.pages.addWidget(main)
        self.controls, preferences = box("preferences", 0, 14)
        self.pages.addWidget(self.controls)
        self.mic = Picker({"": "System default", **{d: d for d in devices}}, settings.value("mic", ""))
        self.language = Picker(LANGUAGES, settings.value("language", "auto"))
        choices = {k: m.label for k, m in MODELS.items()}
        if sys.platform == "darwin":
            choices["smart"] = "Smart · 2B or Nano"
        self.model = Picker(choices, settings.value("model", DEFAULT_MODEL))
        self.style_picker = Picker({"clean": "Clean", "verbatim": "Verbatim"}, settings.value("style", "clean"))
        preferences.addWidget(label("RECORDING & TRANSCRIPTION", "eyebrow"))
        group, rows = box("entry", 14)
        preferences.addWidget(group)
        for i, (name, title, widget) in enumerate((
            ("mic", "Microphone", self.mic), ("globe", "Language", self.language),
            ("cpu", "Cohere model", self.model), ("text-align-left", "Transcript style", self.style_picker),
        )):
            if i:
                rows.addWidget(QFrame(objectName="divider"))
            line = row(rows, 10)
            line.setContentsMargins(2, 9, 0, 9)
            line.addWidget(glyph(name))
            line.addWidget(label(title, "strong"))
            widget.setAccessibleName(title)
            widget.setMinimumWidth(212)
            widget.setFixedHeight(36)
            line.addWidget(widget, 1)
        if sys.platform == "darwin":
            self.sound = QCheckBox("Play a soft tone when recording starts")
            self.sound.setChecked(settings.value("startTone", True, type=bool))
            self.sound.toggled.connect(lambda value: settings.setValue("startTone", value))
            preferences.addWidget(self.sound)
        self.history = QCheckBox("Keep 30 days of pace estimates on this device")
        self.history.setChecked(settings.value("savePace", True, type=bool))
        preferences.addWidget(self.history)
        preferences.addWidget(label("Clean removes fillers and repetitions. Verbatim keeps them.", "muted", True))
        preferences.addWidget(label("Choose a language for short phrases. Auto-detect works best with at least four seconds of speech.", "muted", True))
        self.back = button("mic", "  Go to dictation", style="plain")
        preferences.addWidget(self.back, alignment=Qt.AlignLeft)
        self.back.clicked.connect(self.navigation.button(0).click)
        preferences.addStretch()
        guide, guide_layout = box("guide", 0, 14)
        self.pages.addWidget(guide)
        for heading, detail in (
            ("Dictate in another app", "Hold the shortcut while speaking and release to paste. Double-tap for hands-free recording, then tap once to finish. If focus changes, paste from the clipboard. Press Esc on Mac to discard a recording."),
            ("Record here", "Choose Start dictation and then Finish dictation. Click a transcript to edit it. Escape cancels a recording while this window is active."),
            ("Privacy", "Audio stays on this device. External dictation replaces the clipboard. Insights keeps counts and timing for 30 days. Transcripts are kept in memory until you delete them or quit."),
        ):
            guide_layout.addWidget(label(heading, "subhead"))
            guide_layout.addWidget(label(detail, "body", True))
            guide_layout.addSpacing(10)
        if sys.platform == "darwin":
            guide_layout.addWidget(label("Mac permissions", "subhead"))
            guide_layout.addWidget(label("Allow Microphone and Accessibility in System Settings → Privacy & Security. If Fn switches languages, set the Globe key action to “Do Nothing” in Keyboard settings.", "body", True))
        guide_layout.addStretch()
        self.insights = Insights(settings)
        self.pages.addWidget(self.insights)
        self.history.toggled.connect(self.insights.tracking)
        self.side, aside = box("side", 0, 16)
        self.side.setFixedWidth(226)
        columns.addWidget(self.side)
        self.shortcut_group, keys = box("tint", 17, 11)
        aside.addWidget(self.shortcut_group)
        short_title = row(keys)
        short_title.addWidget(glyph("keyboard", INK, 20))
        short_title.addWidget(label("Shortcut", "subhead"))
        short_title.addStretch()
        self.edit = button("pencil-simple", title="Change shortcut")
        short_title.addWidget(self.edit)
        self.shortcut = Shortcut(shortcut)
        self.shortcut.setMinimumHeight(40)
        self.shortcut.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        keys.addWidget(self.shortcut)
        self.edit.clicked.connect(self.shortcut.click)
        self.choices, options = box("choices")
        if sys.platform == "darwin":
            pair = row(options)
            for value, name in (("Fn", "Fn"), ("Option", "⌥ Option")):
                choose = button(None, name, style="choice")
                choose.clicked.connect(lambda _, v=value: self.shortcut.changed.emit(v))
                choose.setFocusPolicy(Qt.NoFocus)
                pair.addWidget(choose)
        keys.addWidget(self.choices)
        self.choices.hide()
        self.shortcut.toggled.connect(lambda on: self.choices.setVisible(on and sys.platform == "darwin"))
        self.feedback = label("Hold to dictate. Double-tap for hands-free, then tap to finish.", "muted", True)
        self.shortcut.feedback.connect(self.feedback.setText)
        keys.addWidget(self.feedback)
        if sys.platform == "darwin":
            self.access = button(None, "Enable in other apps", "Allow Accessibility for pasting", "choice")
            keys.addWidget(self.access)
        stats, numbers = box("tint", 19, 15)
        aside.addWidget(stats)
        numbers.addWidget(label("This session", "subhead"))
        self.words, self.duration, self.count = 0, 0, 0
        self.numbers = []
        for desc in ("words", "speaking time", "dictations"):
            line = row(numbers, 9)
            number = label("0", "number")
            self.numbers.append(number)
            line.addWidget(number)
            self.metric_label = label(desc, "metric")
            line.addWidget(self.metric_label)
            line.addStretch()
        self.numbers[1].setText("0:00")
        aside.addStretch()
        self.pages.currentChanged.connect(self.change_page)
        self.change_page(0)

    def update_model(self, model):
        variant = "2B" if model == "full" else "Nano"
        smart = self.model.currentData() == "smart"
        self.model_status.setText(f"Smart · {variant}" if smart else f"Cohere Transcribe {variant}")

    def change_page(self, index):
        self.shortcut.cancel()
        self.heading.setText(["Dictation", "Settings", "How to use", "Insights"][index])
        self.side.setVisible(index != 3)
        if index == 3:
            self.insights.prune()
            self.insights.render_history()

    def add_transcript(self, text, seconds):
        self.session.add(text)
        self.words += len(text.split())
        self.duration += seconds
        self.count += 1
        self.metric_label.setText("dictation" if self.count == 1 else "dictations")
        minutes, seconds = divmod(round(self.duration), 60)
        for widget, value in zip(self.numbers, (self.words, f"{minutes}:{seconds:02}", self.count)):
            widget.setText(str(value))


CSS = """
QWidget { color: #24221f; font-size: 14px; }
#window { background: #f5f4f0; }
#content { background: #fff; border: 1px solid #eae7e0; border-radius: 21px; }
#brand { font-size: 16px; font-weight: 650; }
#title { font-size: 25px; font-weight: 600; }
#subhead { font-size: 16px; font-weight: 600; }
#strong { font-size: 14px; font-weight: 500; }
#local { color: #69645d; font-size: 13px; font-weight: 500; }
#localModel { color: #696762; font-size: 12px; padding: 10px 0 15px 11px; border-bottom: 1px solid #dfddd7; }
#eyebrow { color: #75736f; font-size: 12px; font-weight: 600; letter-spacing: 1px; }
#hero, #number { font-family: Georgia, "Liberation Serif", serif; font-size: 31px; }
#hero { color: #fffdf6; }
#note { color: #faf8f3; font-size: 14px; }
#tint { background: #f6f5f1; border: 1px solid #eeeae2; border-radius: 16px; }
#entry, #empty { border: 1px solid #eae7e0; border-radius: 15px; background: #fff; }
#empty { background: #fcfbf9; }
#divider { background: #efede8; max-height: 1px; min-height: 1px; }
#muted { color: #696862; font-size: 13px; }
#metric, #body { font-size: 14px; color: #494741; }
QPlainTextEdit, QLineEdit { background: white; border: 0; selection-background-color: #594b40; font-size: 15px; }
QLineEdit { font-size: 13px; border: 1px solid #dedbd4; border-radius: 7px; padding: 5px 8px; }
QScrollArea, QScrollArea > QWidget > QWidget { border: none; background: white; }
QPushButton { background: transparent; padding: 5px; border-radius: 7px; font-weight: 500; }
QPushButton:hover, QPushButton:focus, #nav:checked, #tool:checked { background: #ebe8e1; }
#nav { text-align: left; padding-left: 10px; }
#nav:checked { font-weight: 600; }
#shortcut, #choice, #plain { background: white; border: 1px solid #ddd9d0; border-bottom: 2px solid #d5d0c7; padding: 6px; border-radius: 8px; }
#shortcut { font-size: 15px; font-weight: 600; }
#shortcut:hover, #choice:hover, #plain:hover { background: #fcfaf4; border-color: #aea89a; }
#shortcut:checked { color: #713019; background: #fff1e6; border: 2px solid #c8603b; }
#action { background: #fcf8ee; color: #242426; font-size: 14px; font-weight: 600; padding: 0 16px; border-radius: 8px; }
#action:hover { background: white; }
#action:pressed { background: #e8e1d6; }
#action:disabled { background: #574f47; color: white; }
QComboBox { border: none; background: transparent; }
QComboBox QAbstractItemView { background: white; color: #212126; selection-background-color: #594b40; selection-color: white; border: 1px solid #e4e3df; padding: 5px; }
#subtle { color: #766b5b; font-size: 13px; }
QCheckBox { spacing: 9px; }
QCheckBox::indicator { width: 14px; height: 14px; background: white; border: 1px solid #c7bfb4; border-radius: 4px; }
QCheckBox::indicator:checked { background: #a04123; border-color: #a04123; image: url("CHECKMARK"); }
""".replace("CHECKMARK", (ASSETS / "check.svg").as_posix())

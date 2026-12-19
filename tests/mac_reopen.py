"""Exercise the real Cocoa delegate without bringing a window to the foreground."""
import json
from pathlib import Path
import sys

import AppKit as ns
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from voice_to_prompt.__main__ import App

native = ns.NSApplication.sharedApplication()
native.setActivationPolicy_(ns.NSApplicationActivationPolicyProhibited)
app = QApplication([])
assert app.platformName() == "cocoa"
app.setQuitOnLastWindowClosed(False)
controller = App.__new__(App)
controller.ui = window = QWidget()
window.setAttribute(Qt.WA_DontShowOnScreen)
window.setAttribute(Qt.WA_ShowWithoutActivating)
app.applicationStateChanged.connect(controller.reopen)
QTest.qWait(50)
states = []
for state in ("closed", "closed again", "minimized"):
    if state == "minimized":
        window.showMinimized()
    else:
        window.close()
    QTest.qWait(20)
    assert window.isMinimized() or not window.isVisible()
    native.delegate().applicationShouldHandleReopen_hasVisibleWindows_(native, state == "minimized")
    QTest.qWait(80)
    states.append(dict(state=state, visible=window.isVisible(), minimized=window.isMinimized()))
    print(states[-1])
    Path(sys.argv[1]).write_text(json.dumps(states, indent=2))
    assert window.isVisible() and not window.isMinimized()

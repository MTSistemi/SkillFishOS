# -*- coding: utf-8 -*-
"""An error nobody caught must not make a window vanish.

PyQt ends the whole program when a Python error leaves a slot: a missing file
read by a timer looks like a crash to whoever is at the screen. With install()
the trace goes to stderr, so to the journal, the window stays open and says so.

    from last_resort import install
    install("SkillFishOS HUD")                  # after the QApplication

It tells once: an error in a timer would otherwise pile up windows faster than
they can be closed. The errors after the first are in the journal only.
"""
import sys
import traceback

from PyQt6.QtCore import QObject, QThread, pyqtSignal
from PyQt6.QtWidgets import QApplication, QMessageBox

from i18n import L


class _Teller(QObject):
    """PyQt calls the hook in the thread that failed, and only the main one may
    open a window: a signal carries the words over there."""
    failed = pyqtSignal(str)

    def __init__(self, title, tell):
        super().__init__()
        self.title, self.tell, self.told = title, tell or self.message, False
        self.failed.connect(self.show)

    def show(self, what):
        # Before the program is running there is no window that stays open.
        if self.told or not QThread.currentThread().loopLevel():
            return
        self.told = True
        try:
            self.tell(what)
        except Exception:
            traceback.print_exc()               # nowhere left to say it but the journal

    def message(self, what):
        QMessageBox.warning(QApplication.activeWindow(), self.title,
                            L("Qualcosa è andato storto:\n\n%s\n\nLa finestra resta aperta.",
                              "Something went wrong:\n\n%s\n\nThe window stays open.") % what)


def install(title, tell=None):
    """tell(text), if given, says it in the window's own way instead of a dialog."""
    teller = _Teller(title, tell)

    def hook(kind, error, trace):
        traceback.print_exception(kind, error, trace)
        if not issubclass(kind, (KeyboardInterrupt, SystemExit)):
            teller.failed.emit("%s: %s" % (kind.__name__, error))
    sys.excepthook = hook
    return teller

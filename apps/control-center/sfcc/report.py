# -*- coding: utf-8 -*-
"""The problem report: what skillfish-report collects, shown before anything is done with it."""
import os
import subprocess
import time

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QDesktopServices, QFontDatabase
from PyQt6.QtWidgets import (QApplication, QDialog, QFileDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton,
                             QVBoxLayout)

from .common import L
from .helper import in_sfondo

COMMAND = "/usr/local/bin/skillfish-report"
ISSUES = "https://github.com/MTSistemi/SkillFishOS/issues/new?template=bug_report.yml"


def collect(helper):
    """The text, from the helper when the password is given: only root reads the
    messages of the kernel. Without it, what this user can see."""
    r = helper.cmd(cmd="report")
    if r.get("ok") and r.get("text"):
        return r
    if not r.get("annullato"):
        return {"ok": False, "err": r.get("err", "?")}
    p = subprocess.run([COMMAND], capture_output=True, text=True, timeout=90)
    return {"ok": p.returncode == 0, "text": p.stdout, "err": p.stderr.strip()}


class ReportWindow(QDialog):
    def __init__(self, helper, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(L("Segnala un problema", "Report a problem"))
        self.resize(820, 620)
        v = QVBoxLayout(self)
        v.setSpacing(10)
        words = QLabel(L("Questo è il testo da allegare a una segnalazione: versioni, impostazioni, errori. Nomi, indirizzi "
                         "di rete e numeri di serie sono già stati tolti. Non viene inviato niente: leggilo, copialo e "
                         "incollalo tu.",
                         "This is the text to attach to a report: versions, settings, errors. Names, network addresses and "
                         "serial numbers have already been taken out. Nothing is sent: read it, copy it and paste it "
                         "yourself."))
        words.setWordWrap(True)
        v.addWidget(words)
        self.text = QPlainTextEdit(L("Raccolgo i dati…", "Collecting the data…"))
        self.text.setReadOnly(True)
        self.text.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        v.addWidget(self.text, 1)
        r = QHBoxLayout()
        r.setSpacing(8)
        self.b_copy = QPushButton(L("Copia", "Copy"))
        self.b_copy.setObjectName("primario")
        self.b_copy.clicked.connect(self.copy)
        self.b_save = QPushButton(L("Salva…", "Save…"))
        self.b_save.clicked.connect(self.save)
        self.b_issue = QPushButton(L("Apri GitHub", "Open GitHub"))
        self.b_issue.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(ISSUES)))
        self.said = QLabel("")
        for b in (self.b_copy, self.b_save, self.b_issue):
            r.addWidget(b)
        r.addWidget(self.said, 1)
        close = QPushButton(L("Chiudi", "Close"))
        close.clicked.connect(self.close)
        r.addWidget(close)
        v.addLayout(r)
        self.ready(None)
        # no parent: a window closed while it collects would take the running thread along,
        # and with it the whole program
        in_sfondo(lambda: collect(helper), self.ready)

    def ready(self, r):
        for b in (self.b_copy, self.b_save):
            b.setEnabled(bool(r and r.get("ok")))
        if r:
            self.text.setPlainText(r["text"] if r.get("ok") else r.get("err") or "?")

    def copy(self):
        QApplication.clipboard().setText(self.text.toPlainText())
        self.said.setText(L("Copiato.", "Copied."))

    def save(self):
        name = os.path.join(os.path.expanduser("~"), time.strftime("skillfishos-report-%Y-%m-%d.md"))
        path, _ = QFileDialog.getSaveFileName(self, L("Salva il rapporto", "Save the report"), name, "Markdown (*.md)")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.text.toPlainText())
        except OSError as e:
            self.said.setText(str(e))
            return
        self.said.setText(L("Salvato.", "Saved."))

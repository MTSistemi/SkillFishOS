# -*- coding: utf-8 -*-
"""The window: a column of sections on the left, one page at a time on the right.

Sections are one word each. A page is built the first time it is opened and
told when it is shown and hidden, so only the visible one polls the machine.
"""
import importlib
import os
import subprocess
import sys

from PyQt6.QtCore import QEvent, QObject, QRect, QSize, Qt, QThread, QTimer
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtWidgets import (QAbstractSlider, QAbstractSpinBox, QApplication, QButtonGroup, QComboBox,
                             QFrame, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QPushButton,
                             QScrollArea, QScrollBar, QStackedWidget, QVBoxLayout, QWidget)

from . import VERSIONE, style
from .common import ICONA, ICONE, L, e_bc250
from .helper import Demone
from .pad import Pad, invia_tasto

try:
    from palette import watch
except ImportError:
    watch = None                      # an older skillfish-base: no live themes

# key, Italian, English, icon file, module under pages/
SEZIONI = [
    ("stato",     "Stato",      "Status",    "skillfish-control-center", "status"),
    ("tuner",     "Tuner",      "Tuner",     "skillfish-tuner",          "tuner"),
    ("ventola",   "Ventola",    "Fan",       "skillfish-fan",            "fan"),
    ("monitor",   "Monitor",    "Monitor",   "skillfish-monitor",        "monitor"),
    ("giochi",    "Giochi",     "Games",     "skillfish-giochi",         "games"),
    ("profili",   "Profili",    "Profiles",  "skillfish-profili",        "profiles"),
    ("kernel",    "Kernel",     "Kernel",    "skillfish-kernel",         "kernel"),
    ("snapshots", "Snapshot",   "Snapshots", "skillfish-snapshots",      "snapshots"),
    ("ai",        "AI",         "AI",        "skillfish-ai",             "ai"),
    ("emulatori", "Emulatori",  "Emulators", "skillfish-emulators",      "emulators"),
    ("console",   "Console",    "Console",   "skillfish-console",        "console"),
    ("iso",       "ISO",        "ISO",       "skillfish-iso-mount",      "iso"),
    ("guida",     "Guida",      "Guide",     "skillfish-info",           "guide"),
]


def icona_sezione(nome):
    """The icon of a section: the one of the icon theme in use, when it has its
    own (Abyss does), otherwise the brass one shipped with the application."""
    png = os.path.join(ICONE, nome + ".png")
    nostra = QIcon(png) if os.path.exists(png) else QIcon()
    return nostra if style.PALETTE["name"] == "steampunk" else QIcon.fromTheme(nome, nostra)


class Rotella(QObject):
    """The wheel over a list, a number or a slider scrolls the page, unless one was
    clicked first. Scrolling the AI page used to change the level under the
    pointer, and that is written to disk at once."""

    def proteggi(self, pagina):
        for tipo in (QComboBox, QAbstractSpinBox, QAbstractSlider):
            for w in pagina.findChildren(tipo):
                if isinstance(w, QScrollBar):
                    continue
                # by itself the wheel gives them the focus, before the event comes
                w.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
                w.installEventFilter(self)

    def eventFilter(self, w, ev):
        if ev.type() == QEvent.Type.Wheel and not w.hasFocus():
            ev.ignore()             # not accepted: it goes to what is behind
            return True
        return False


class PaginaBase(QWidget):
    """What every page inherits: the window, the helper, a scrolling body."""

    def __init__(self, finestra):
        super().__init__()
        self.finestra = finestra
        self.demone = finestra.demone
        self.costruita = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.aggiorna)
        self.intervallo_ms = 1000
        self._v = QVBoxLayout(self)
        self._v.setContentsMargins(0, 0, 0, 0)

    def corpo_scorrevole(self):
        """A vertical layout inside a scroll area, for pages taller than the window."""
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        dentro = QWidget()
        dentro.setObjectName("pagina")
        v = QVBoxLayout(dentro)
        v.setContentsMargins(22, 18, 22, 18)
        v.setSpacing(14)
        area.setWidget(dentro)
        self._v.addWidget(area)
        return v

    def corpo_pieno(self):
        """A layout that fills the page: for the sections with a chart."""
        v = QVBoxLayout()
        v.setContentsMargins(22, 18, 22, 18)
        v.setSpacing(10)
        self._v.addLayout(v)
        return v

    def costruisci(self):
        pass

    def aggiorna(self):
        pass

    def attiva(self):
        if not self.costruita:
            self.costruisci()
            self.costruita = True
            self._rotella = Rotella(self)
            self._rotella.proteggi(self)
        self.aggiorna()
        if self.intervallo_ms:
            self.timer.start(self.intervallo_ms)

    def disattiva(self):
        self.timer.stop()

    def toast(self, testo, secondi=4):
        self.finestra.toast(testo, secondi)


class Finestra(QMainWindow):
    def __init__(self, pagina_iniziale="stato", file_da_aprire=None):
        super().__init__()
        self.setWindowTitle("SkillFishOS Control Center")
        if os.path.exists(ICONA):
            self.setWindowIcon(QIcon(ICONA))
        self.demone = Demone()
        self.bc250 = e_bc250()
        self.pagine = {}
        self.attuale = None
        self.senza_domande = False      # closed by the system, or already asked
        # a recording given on the command line: the Monitor opens it
        self.file_da_aprire = file_da_aprire

        centro = QWidget()
        centro.setObjectName("centro")
        self.setCentralWidget(centro)
        fuori = QHBoxLayout(centro)
        fuori.setContentsMargins(0, 0, 0, 0)
        fuori.setSpacing(0)

        # --- the column of sections
        lato = QFrame()
        lato.setObjectName("colonna")
        lato.setFixedWidth(184)
        lv = QVBoxLayout(lato)
        lv.setContentsMargins(10, 14, 10, 12)
        lv.setSpacing(3)
        testa = QHBoxLayout()
        logo = QLabel()
        pm = QPixmap(ICONA)
        if not pm.isNull():
            logo.setPixmap(pm.scaled(30, 30, Qt.AspectRatioMode.KeepAspectRatio,
                                     Qt.TransformationMode.SmoothTransformation))
        testa.addWidget(logo)
        nome = QLabel("<b>SkillFishOS</b><br><span style='color:%s;font-size:10px;'>Control Center</span>"
                      % style.TESTO_2)
        testa.addWidget(nome)
        testa.addStretch(1)
        lv.addLayout(testa)
        lv.addSpacing(10)
        self.gruppo = QButtonGroup(self)
        self.bottoni = {}
        for chiave, it, en, icona, _mod in SEZIONI:
            b = QPushButton(L(it, en))
            b.setObjectName("lato")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setIcon(icona_sezione(icona))
            b.setIconSize(QSize(22, 22))
            b.clicked.connect(lambda _c=False, k=chiave: self.mostra(k))
            self.gruppo.addButton(b)
            self.bottoni[chiave] = b
            lv.addWidget(b)
        lv.addStretch(1)
        self.et_versione = QLabel("v%s" % VERSIONE)
        self.et_versione.setStyleSheet("color:%s;font-size:10px;" % style.TESTO_3)
        lv.addWidget(self.et_versione)
        fuori.addWidget(lato)

        # --- the page
        destra = QVBoxLayout()
        destra.setContentsMargins(0, 0, 0, 0)
        destra.setSpacing(0)
        self.pila = QStackedWidget()
        destra.addWidget(self.pila, 1)
        self.et_toast = QLabel("")
        self.et_toast.setObjectName("avviso")
        self.et_toast.setWordWrap(True)
        self.et_toast.hide()
        destra.addWidget(self.et_toast)
        destra.addWidget(self._avviso_tema())
        fuori.addLayout(destra, 1)
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(self.et_toast.hide)

        self._adatta_allo_schermo()
        self.mostra(pagina_iniziale if pagina_iniziale in self.bottoni else "stato")

        # --- a controller drives the window too (D-pad/stick, A, B, LB/RB, Start)
        self.pad = Pad(self)
        self.pad.tasto.connect(self._dal_pad)
        self.pad.collegato.connect(self._pad_collegato)
        if watch:
            watch(self, self._tema_nuovo)

    # ---- the theme of the desktop changed while the window is open -------------
    def _avviso_tema(self):
        """The strip that offers to open the window again. It is not done alone:
        a curve being drawn or a test in progress would be lost."""
        self.r_tema = QFrame()
        self.r_tema.setObjectName("nuovo_tema")
        r = QHBoxLayout(self.r_tema)
        r.setContentsMargins(22, 7, 22, 7)
        r.setSpacing(10)
        testo = QLabel(L("Il tema del desktop è cambiato. Salva le modifiche in corso, poi riapri la finestra.",
                         "The desktop theme changed. Save the changes in progress, then open the window again."))
        testo.setWordWrap(True)
        r.addWidget(testo, 1)
        b = QPushButton(L("Riapri", "Open again"))
        b.setObjectName("primario")
        b.clicked.connect(lambda _c=False: self.riapri())
        r.addWidget(b)
        dopo = QPushButton(L("Più tardi", "Later"))
        dopo.clicked.connect(self.r_tema.hide)
        r.addWidget(dopo)
        self.r_tema.hide()
        return self.r_tema

    def _tema_nuovo(self, colori):
        self.r_tema.setVisible(colori != style.PALETTE)

    def riapri(self):
        """Start again on the same section. False when it could not be done."""
        if not self._si_puo_chiudere():
            return False
        self.senza_domande = True         # asked just now
        try:
            subprocess.Popen([sys.executable, os.path.abspath(sys.argv[0]), "--pagina", self.attuale or "stato"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError:
            self.senza_domande = False
            self.toast(L("Tema cambiato: chiudi e riapri questa finestra.",
                         "Theme changed: close this window and open it again."), 8)
            return False
        self.close()
        return True

    def _pad_collegato(self, si):
        if si:
            self.toast(L("Controller: %s. Croce o levetta per muoversi, A conferma, B indietro, LB/RB cambiano sezione.",
                         "Controller: %s. D-pad or stick to move, A confirms, B goes back, LB/RB switch section.")
                       % self.pad.nome, 6)

    def _dal_pad(self, nome):
        # The pad is for whatever is in front. With a game on top of this window,
        # LB and RB kept changing section here.
        if QApplication.activeWindow() is None:
            return
        if QApplication.activeModalWidget() is not None and nome in ("sezione-prec", "sezione-succ", "stato"):
            return                      # a question is waiting for its answer
        chiavi = [k for k, _i, _e, _c, _m in SEZIONI]
        if nome in ("sezione-prec", "sezione-succ"):
            i = chiavi.index(self.attuale) if self.attuale in chiavi else 0
            i = (i + (1 if nome == "sezione-succ" else -1)) % len(chiavi)
            self.mostra(chiavi[i])
            self.bottoni[chiavi[i]].setFocus()
        elif nome == "stato":
            self.mostra("stato")
        elif nome == "ok" and QApplication.focusWidget() is None:
            self.bottoni[self.attuale].setFocus()
        else:
            if QApplication.focusWidget() is None:
                self.bottoni[self.attuale].setFocus()
            invia_tasto(nome)

    def _adatta_allo_schermo(self):
        sc = QApplication.primaryScreen()
        d = sc.availableGeometry() if sc else QRect(0, 0, 1280, 800)
        larg = min(1760, max(1000, int(d.width() * 0.86)))
        alt = min(1080, max(640, int(d.height() * 0.88)))
        # below this the pages reflow (cards stack, the Monitor goes to one
        # column, the Tuner moves its readouts above the curve); never smaller
        self.setMinimumSize(900, 600)
        self.resize(larg, alt)
        self.move(d.left() + max(0, (d.width() - larg) // 2), d.top() + max(0, (d.height() - alt) // 2))

    def _pagina(self, chiave):
        p = self.pagine.get(chiave)
        if p is None:
            modulo = dict((s[0], s[4]) for s in SEZIONI)[chiave]
            try:
                m = importlib.import_module("sfcc.pages." + modulo)
                p = m.Pagina(self)
            except Exception as e:
                p = PaginaErrore(self, chiave, e)
            self.pagine[chiave] = p
            self.pila.addWidget(p)
        return p

    def mostra(self, chiave):
        if self.attuale is not None and self.attuale != chiave:
            self.pagine[self.attuale].disattiva()
        p = self._pagina(chiave)
        self.pila.setCurrentWidget(p)
        self.bottoni[chiave].setChecked(True)
        if self.focusWidget() in (None, *self.bottoni.values()):
            # opened on a section, the outline of the keyboard stayed on the first one
            self.bottoni[chiave].setFocus()
        self.attuale = chiave
        p.attiva()

    def toast(self, testo, secondi=4):
        self.et_toast.setText(testo)
        self.et_toast.show()
        self._toast_timer.start(int(secondi * 1000))

    def _si_puo_chiudere(self):
        """Ask first when closing would cut something the user is waiting for: a
        thread says so with `lungo`, its name for the question."""
        lunghi = sorted({t.lungo for t in self.findChildren(QThread)
                         if getattr(t, "lungo", "") and t.isRunning()})
        if not lunghi or self.senza_domande:
            return True
        r = QMessageBox.question(
            self, L("Chiudere lo stesso?", "Close anyway?"),
            L("È ancora in corso: %s. Se chiudi adesso si ferma a metà e andrà rifatto.",
              "Still in progress: %s. If you close now it stops half way and has to be done again.")
            % ", ".join(lunghi),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        return r == QMessageBox.StandardButton.Yes

    def closeEvent(self, ev):
        if not self._si_puo_chiudere():
            ev.ignore()
            return
        self.pad.ferma()
        for p in self.pagine.values():
            try:
                p.disattiva()
                if hasattr(p, "chiudi"):
                    p.chiudi()
            except Exception:
                # closing time: one misbehaving page must not stop the others from cleaning up
                pass
        self.demone.chiudi()
        super().closeEvent(ev)


class PaginaErrore(PaginaBase):
    """Shown when a page module fails to import: the window still opens."""

    def __init__(self, finestra, chiave, errore):
        super().__init__(finestra)
        self.chiave, self.errore = chiave, errore
        self.intervallo_ms = 0

    def costruisci(self):
        v = self.corpo_scorrevole()
        v.addWidget(style.intestazione(self.chiave, L(
            "Questa sezione non si è aperta. L'errore è qui sotto: è un guasto nostro, "
            "segnalalo su GitHub.", "This section did not open. The error is below: it is our "
            "fault, please report it on GitHub.")))
        e = QLabel(str(self.errore))
        e.setObjectName("male")
        e.setWordWrap(True)
        v.addWidget(e)
        v.addStretch(1)

# -*- coding: utf-8 -*-
"""The look: uniform background, cards with one big number, one accent colour.

The reference is bc250-control-center by movacx (clean cards, a small caption
and a large value, wide buttons at the bottom of each card). The colours come
from the desktop theme in use, through palette.py of skillfish-base: brass with
our steampunk theme, teal with Abyss, the scheme's own with any other.
"""
import os

from PyQt6.QtCore import QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
                             QVBoxLayout, QWidget)

from .common import Aiuto, L
from palette import PALETTE, qt_palette

# --- the palette -----------------------------------------------------------
FONDO = PALETTE["bg"]                 # the window
SCHEDA = PALETTE["card"]              # a card
SCHEDA_BORDO = PALETTE["border"]
SCHEDA_ALTA = PALETTE["card_hi"]      # a card that is hovered or selected
INCAVO = PALETTE["inset"]             # what is written or drawn into: fields, lists, charts
TESTO = PALETTE["text"]
TESTO_2 = PALETTE["text2"]            # captions
TESTO_3 = PALETTE["text3"]            # even quieter
OTTONE = PALETTE["accent"]            # the accent: brass in the brass theme
OTTONE_SCURO = PALETTE["accent_dim"]
ARANCIO = PALETTE["warn"]
ROSSO = PALETTE["bad"]
VERDE = PALETTE["good"]
AZZURRO = PALETTE["info"]
VIOLA = PALETTE["violet"]
GRIGLIA = PALETTE["grid"]
GRIGLIA_ALTA = PALETTE["grid_hi"]

# chart colours, the same meaning in every page
COL_TEMP = [PALETTE[k] for k in ("warn", "bad", "pink", "info", "good", "yellow", "copper", "blue")]
COL_DUTY = OTTONE
COL_RPM = PALETTE["teal"]
COL_WATT = VIOLA
COL_VOLT = PALETTE["blue"]
COL_MHZ = OTTONE
COL_CARICO = VERDE

RAGGIO = 12                           # the corner of a card


def velo(colore, opacita):
    """A colour with an opacity (0-255), for the drawing code."""
    c = QColor(colore)
    c.setAlpha(opacita)
    return c


def _immagine(nome):
    """`image:` for a style sheet, or nothing when the picture is not there."""
    p = "/usr/share/skillfish/ui/" + nome
    return "image: url(%s);" % p if os.path.exists(p) else ""


QSS = """
QMainWindow, QWidget#centro, QDialog { background: %(bg)s; }
QWidget { color: %(text)s; font-size: 13px; }
QLabel { background: transparent; }
QLabel#didascalia { color: %(text2)s; font-size: 11px; letter-spacing: 1px; }
QLabel#numerone { color: %(text)s; font-size: 40px; font-weight: 800; }
QLabel#unita { color: %(text2)s; font-size: 15px; font-weight: 600; padding-top: 14px; }
QLabel#titolo_pagina { color: %(accent)s; font-size: 22px; font-weight: 800; }
QLabel#sotto_pagina { color: %(text2)s; font-size: 12px; }
QLabel#titolo_scheda { color: %(text)s; font-size: 14px; font-weight: 700; }
QLabel#quieto { color: %(text2)s; }
QLabel#bene { color: %(good)s; font-weight: 600; }
QLabel#male { color: %(warn)s; font-weight: 600; }

QFrame#scheda { background: %(card)s; border: 1px solid %(border)s; border-radius: %(raggio)dpx; }
QFrame#scheda:hover { border-color: %(border_hi)s; }
QFrame#riga { border-bottom: 1px solid %(border)s; }
QFrame#colonna { background: %(side)s; border: none; border-right: 1px solid %(border)s; }
QLabel#avviso { background: %(selected)s; color: %(accent_hi)s; padding: 9px 22px;
  border-top: 1px solid %(border)s; font-weight: 600; }

QPushButton {
  background: %(button)s; color: %(text)s; border: 1px solid %(field_border)s;
  border-radius: 8px; padding: 7px 14px; font-weight: 600; min-height: 18px;
}
QPushButton:hover { background: %(button_hi)s; border-color: %(accent_dim)s; }
QPushButton:focus { border-color: %(accent)s; }
QPushButton:pressed { background: %(button_lo)s; }
QPushButton:checked { background: %(primary)s; border-color: %(accent)s; color: %(primary_text)s; }
QPushButton:disabled { background: transparent; color: %(text3)s; border-color: %(border)s; }
QPushButton#primario { background: %(primary)s; border-color: %(accent_dim)s; color: %(primary_text)s; }
QPushButton#primario:hover, QPushButton#primario:focus { background: %(primary_hi)s; border-color: %(accent)s; }
QPushButton#primario:disabled { background: transparent; color: %(text3)s; border-color: %(border)s; }
QPushButton#pericolo { color: %(bad)s; }
QPushButton#pericolo:hover { border-color: %(bad)s; }
QPushButton#lato {
  background: transparent; border: none; border-left: 3px solid transparent; border-radius: 8px;
  text-align: left; padding: 8px 10px; color: %(text2)s; font-weight: 600;
}
QPushButton#lato:hover { background: %(card)s; color: %(text)s; }
QPushButton#lato:focus { color: %(text)s; border-left: 3px solid %(border_hi)s; }
QPushButton#lato:checked { background: %(selected)s; color: %(accent)s; border-left: 3px solid %(accent)s; }
QFrame#nuovo_tema { background: %(selected)s; border-top: 1px solid %(border)s; }
QToolButton { background: transparent; border: none; color: %(text2)s; }
QToolButton:hover { color: %(text)s; }
QToolButton#theme { background: %(button)s; border: 2px solid %(border)s; border-radius: 8px; padding: 6px; }
QToolButton#theme:hover, QToolButton#theme:focus { background: %(button_hi)s; border-color: %(accent_dim)s; }
QToolButton#theme:checked { border-color: %(accent)s; color: %(accent)s; }

QComboBox, QSpinBox, QDoubleSpinBox, QTimeEdit, QLineEdit {
  background: %(inset)s; color: %(text)s; border: 1px solid %(field_border)s; border-radius: 7px;
  padding: 5px 9px; min-height: 18px; selection-background-color: %(primary)s; selection-color: %(primary_text)s;
}
QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover, QTimeEdit:hover, QLineEdit:hover { border-color: %(accent_dim)s; }
QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QTimeEdit:focus, QLineEdit:focus { border-color: %(accent)s; }
QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QTimeEdit:disabled, QLineEdit:disabled { color: %(text3)s; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox::down-arrow { %(giu)s width: 12px; height: 12px; }
QComboBox QAbstractItemView { background: %(card_hi)s; color: %(text)s; border: 1px solid %(border_hi)s;
  selection-background-color: %(primary)s; selection-color: %(primary_text)s; outline: none; }
QSpinBox::up-button, QDoubleSpinBox::up-button, QTimeEdit::up-button { subcontrol-origin: border; subcontrol-position: top right;
  width: 20px; border: none; background: transparent; }
QSpinBox::down-button, QDoubleSpinBox::down-button, QTimeEdit::down-button { subcontrol-origin: border; subcontrol-position: bottom right;
  width: 20px; border: none; background: transparent; }
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover, QTimeEdit::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover, QTimeEdit::down-button:hover { background: %(button_hi)s; border-radius: 5px; }
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow, QTimeEdit::up-arrow { %(su)s width: 10px; height: 10px; }
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow, QTimeEdit::down-arrow { %(giu)s width: 10px; height: 10px; }

QCheckBox, QRadioButton { spacing: 8px; background: transparent; }
QCheckBox::indicator, QRadioButton::indicator, QTableView::indicator, QTreeView::indicator, QListView::indicator {
  width: 16px; height: 16px; background: %(inset)s; border: 1px solid %(border_hi)s; }
QCheckBox::indicator, QTableView::indicator, QTreeView::indicator, QListView::indicator { border-radius: 5px; }
QRadioButton::indicator { border-radius: 9px; }
QCheckBox::indicator:hover, QRadioButton::indicator:hover { border-color: %(accent)s; }
QCheckBox::indicator:checked, QTableView::indicator:checked, QTreeView::indicator:checked,
QListView::indicator:checked { background: %(accent)s; border-color: %(accent)s; %(spunta)s }
QRadioButton::indicator:checked { border: 1px solid %(accent)s;
  background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
    stop:0 %(accent)s, stop:0.52 %(accent)s, stop:0.62 %(inset)s, stop:1 %(inset)s); }
QCheckBox::indicator:disabled, QRadioButton::indicator:disabled { border-color: %(border)s; background: %(card)s; }
QCheckBox::indicator:checked:disabled { background: %(accent_dim)s; border-color: %(accent_dim)s; }
QCheckBox:disabled, QRadioButton:disabled { color: %(text3)s; }

QGroupBox { border: 1px solid %(border)s; border-radius: 8px; margin-top: 10px; padding-top: 8px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; color: %(text2)s; }
QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget, QScrollArea > QWidget > QWidget#pagina { background: transparent; }
QScrollBar:vertical { background: %(bg)s; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: %(border_hi)s; border-radius: 3px; min-height: 28px; margin: 2px; }
QScrollBar::handle:vertical:hover, QScrollBar::handle:horizontal:hover { background: %(accent_dim)s; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: %(bg)s; }
QScrollBar:horizontal { background: %(bg)s; height: 10px; margin: 0; }
QScrollBar::handle:horizontal { background: %(border_hi)s; border-radius: 3px; min-width: 28px; margin: 2px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QSlider { background: transparent; }
QSlider::groove:horizontal { height: 4px; background: %(grid_hi)s; border-radius: 2px; }
QSlider::sub-page:horizontal { background: %(accent_dim)s; border-radius: 2px; }
QSlider::handle:horizontal { width: 14px; margin: -6px 0; background: %(accent)s; border-radius: 7px; }
QSlider::handle:horizontal:hover { background: %(accent_hi)s; }
QSlider::handle:horizontal:disabled, QSlider::sub-page:horizontal:disabled { background: %(border_hi)s; }
QProgressBar { background: %(inset)s; color: %(text)s; border: 1px solid %(field_border)s; border-radius: 7px;
  text-align: center; height: 14px; }
QProgressBar::chunk { background: %(accent_dim)s; border-radius: 6px; }
QTabWidget::pane { border: 1px solid %(border)s; border-radius: 8px; }
QTabBar::tab { background: transparent; color: %(text2)s; padding: 6px 14px; }
QTabBar::tab:selected { color: %(accent)s; border-bottom: 2px solid %(accent)s; }
QToolTip { background: %(card_hi)s; color: %(text)s; border: 1px solid %(accent_dim)s; padding: 4px; }
QMenu { background: %(card_hi)s; color: %(text)s; border: 1px solid %(border_hi)s; padding: 4px; }
QMenu::item { padding: 6px 18px; border-radius: 5px; }
QMenu::item:selected { background: %(primary)s; color: %(primary_text)s; }
QTextEdit, QPlainTextEdit, QTextBrowser { background: %(inset)s; color: %(text)s; border: 1px solid %(field_border)s;
  border-radius: 8px; padding: 4px; }
QListWidget, QTreeWidget, QTableWidget { background: %(inset)s; alternate-background-color: %(card)s;
  border: 1px solid %(field_border)s; border-radius: 8px; gridline-color: %(border)s; outline: none; }
QListWidget::item, QTreeWidget::item { padding: 4px 6px; }
QListWidget::item:hover, QTreeWidget::item:hover { background: %(card_hi)s; }
QListWidget::item:selected, QTreeWidget::item:selected, QTableWidget::item:selected {
  background: %(primary)s; color: %(primary_text)s; }
QHeaderView { background: transparent; }
QHeaderView::section { background: %(card)s; color: %(text2)s; border: none;
  border-bottom: 1px solid %(border)s; padding: 6px 4px; font-weight: 600; }
QTableCornerButton::section { background: %(card)s; border: none; }
""" % dict(PALETTE, raggio=RAGGIO, giu=_immagine("arrow-down.svg"), su=_immagine("arrow-up.svg"),
           spunta=_immagine("check-dark.svg" if QColor(PALETTE["on_accent"]).lightness() < 128
                            else "check-light.svg"))


def applica(app):
    """Our colours on the whole application.

    The style sheet alone is not enough: see qt_palette().
    """
    app.setPalette(qt_palette())
    app.setStyleSheet(QSS)


def sfondo_scheda(p, w):
    """The background of a widget that draws itself: the same as a card's."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor(SCHEDA_BORDO), 1))
    p.setBrush(QColor(SCHEDA))
    p.drawRoundedRect(QRectF(0.5, 0.5, w.width() - 1, w.height() - 1), RAGGIO, RAGGIO)
    p.restore()


class Anello(QWidget):
    """A ring that fills up: how much of something is in use, at a glance."""

    def __init__(self, colore=OTTONE, lato=74, parent=None):
        super().__init__(parent)
        self.colore, self.frazione, self.scritta = colore, None, ""
        self.setFixedSize(lato, lato)

    def imposta(self, percento, scritta=None, colore=None):
        """percento 0-100, or None when there is no reading."""
        f = None if percento is None else max(0.0, min(1.0, float(percento) / 100.0))
        s = ("—" if f is None else "%d%%" % round(f * 100)) if scritta is None else scritta
        if (f, s, colore or self.colore) != (self.frazione, self.scritta, self.colore):
            self.frazione, self.scritta, self.colore = f, s, colore or self.colore
            self.setAccessibleName(s)
            self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        spessore = 7.0
        r = QRectF(spessore, spessore, self.width() - 2 * spessore, self.height() - 2 * spessore)
        penna = QPen(QColor(GRIGLIA), spessore)
        penna.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(penna)
        p.drawArc(r, 225 * 16, -270 * 16)
        if self.frazione:
            penna.setColor(QColor(self.colore))
            p.setPen(penna)
            p.drawArc(r, 225 * 16, int(-270 * 16 * self.frazione))
        f = p.font()
        f.setPixelSize(15)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(TESTO if self.frazione is not None else TESTO_3))
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.scritta)
        p.end()


# --- the building blocks ---------------------------------------------------
class Scheda(QFrame):
    """A card: a title with an optional "?", then whatever the page puts in."""
    cliccata = pyqtSignal()

    def __init__(self, titolo="", aiuto="", parent=None):
        super().__init__(parent)
        self.setObjectName("scheda")
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(16, 12, 16, 14)
        self.v.setSpacing(8)
        if titolo:
            testa = QHBoxLayout()
            testa.setSpacing(6)
            self.titolo = QLabel(titolo)
            self.titolo.setObjectName("titolo_scheda")
            testa.addWidget(self.titolo)
            if aiuto:
                testa.addWidget(Aiuto(aiuto, titolo))
            testa.addStretch(1)
            self.testa = testa
            self.v.addLayout(testa)

    def aggiungi(self, w, peso=0):
        if isinstance(w, QWidget):
            self.v.addWidget(w, peso)
        else:
            self.v.addLayout(w, peso)
        return w

    def riga(self, etichetta, valore="", aiuto=""):
        """A caption on the left and a value on the right; returns the value label."""
        r = QHBoxLayout()
        e = QLabel(etichetta)
        e.setObjectName("quieto")
        r.addWidget(e)
        if aiuto:
            r.addWidget(Aiuto(aiuto, etichetta))
        r.addStretch(1)
        v = QLabel(valore)
        v.setStyleSheet("font-weight:600;")
        v.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        r.addWidget(v)
        self.v.addLayout(r)
        return v

    def bottoni(self, *voci):
        """(text, slot, primary) tuples in one row at the bottom of the card.

        The first row of buttons pushes itself to the bottom: cards in a grid
        share the height of the tallest, and the buttons belong at the foot.
        """
        if not getattr(self, "_spinta", False):
            self.v.addStretch(1)
            self._spinta = True
        r = QHBoxLayout()
        r.setSpacing(8)
        out = []
        for testo, slot, primario in voci:
            b = QPushButton(testo)
            if primario:
                b.setObjectName("primario")
            if slot:
                b.clicked.connect(slot)
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            out.append(b)
        if len(out) > 3:
            self.v.addWidget(FilaBottoni(out))
        else:
            for b in out:
                r.addWidget(b)
            self.v.addLayout(r)
        return out

    def mousePressEvent(self, ev):
        self.cliccata.emit()
        super().mousePressEvent(ev)


class Numerone(QWidget):
    """A caption, a large number and its unit: the thing a card is about."""

    def __init__(self, didascalia, unita="", parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.didascalia = QLabel(didascalia.upper())
        self.didascalia.setObjectName("didascalia")
        v.addWidget(self.didascalia)
        r = QHBoxLayout()
        r.setSpacing(6)
        self.valore = QLabel("—")
        self.valore.setObjectName("numerone")
        r.addWidget(self.valore)
        self.unita = QLabel(unita)
        self.unita.setObjectName("unita")
        r.addWidget(self.unita)
        r.addStretch(1)
        v.addLayout(r)

    def imposta(self, valore, unita=None, colore=None):
        self.valore.setText("—" if valore is None else str(valore))
        if unita is not None:
            self.unita.setText(unita)
        self.valore.setStyleSheet("color:%s;" % (colore or TESTO))


class Tessera(QFrame):
    """A small value tile: dot of the line colour, name, number with the unit.

    The tiles ARE the legend of the chart next to them: click to show or hide
    the line, double-click to rename it. Nothing is listed twice.
    """
    premuta = pyqtSignal(str)
    rinominata = pyqtSignal(str)

    def __init__(self, chiave, parent=None):
        super().__init__(parent)
        self.chiave = chiave
        # ⚠️ QLabel is a QFrame: a bare "QFrame{border}" rule would box the two
        # labels too. The rule is bound to this object's name instead.
        self.setObjectName("tessera")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        g = QVBoxLayout(self)
        g.setContentsMargins(8, 4, 8, 4)
        g.setSpacing(0)
        self.nome = QLabel("")
        self.valore = QLabel("")
        g.addWidget(self.nome)
        g.addWidget(self.valore)

    def aggiorna(self, s):
        col = s["colore"].name() if isinstance(s["colore"], QColor) else s["colore"]
        acceso = s["visibile"]
        self.nome.setText(s["etichetta"])
        v = s["punti"][-1][1] if s["punti"] else None
        dec = {"C": 1, "%": 0, "rpm": 0, "W": 1, "V": 3, "MHz": 0, "mV": 0}.get(s["unita"], 1)
        unita = {"C": "°C"}.get(s["unita"], s["unita"])
        self.valore.setText("—" if v is None else ("%." + str(dec) + "f %s") % (v, unita))
        self.nome.setStyleSheet("font-size:10px; color:%s; border:none;" % (col if acceso else TESTO_3))
        self.valore.setStyleSheet("font-size:15px; font-weight:bold; color:%s; border:none;"
                                  % (col if acceso else TESTO_3))
        self.setStyleSheet("QFrame#tessera { border:1px solid %s; border-radius:8px; background:%s; }"
                           % (col if acceso else GRIGLIA, SCHEDA if acceso else FONDO))

    def mousePressEvent(self, ev):
        self.premuta.emit(self.chiave)

    def mouseDoubleClickEvent(self, ev):
        self.rinominata.emit(self.chiave)


class Stato(QLabel):
    """A coloured badge: good / warning / quiet."""

    def __init__(self, testo="", tono="quieto", parent=None):
        super().__init__(testo, parent)
        # a badge never grows with the row it sits in
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.tono(tono)

    def tono(self, t):
        col = {"bene": VERDE, "male": ARANCIO, "quieto": TESTO_2, "ottone": OTTONE}.get(t, TESTO_2)
        self.setStyleSheet("QLabel{color:%s;border:1px solid %s;border-radius:9px;padding:1px 8px;"
                           "font-size:11px;font-weight:600;}" % (col, col))


LINGUE_SITO = ("it", "en", "pl", "uk", "ru", "es", "pt", "de", "fr")


def url_doc(ancora=""):
    """The documentation page of the Control Center on the site, in the
    language of the system (English when the site does not have it)."""
    from .common import LANG
    lingua = LANG if LANG in LINGUE_SITO else "en"
    # Italian is the default language of the site: no prefix in the path
    prefisso = "" if lingua == "it" else lingua + "/"
    return "https://skillfishos.com/%sdocs/control-center/%s" % (prefisso, ("#" + ancora) if ancora else "")


def link_doc(ancora=""):
    """The one place the long explanations live: a link to the documentation.
    Short help stays behind the "?" buttons; anything longer goes to the docs."""
    u = url_doc(ancora)
    e = QLabel('<a href="%s" style="color:%s;">%s ↗</a>' % (u, OTTONE, L("Documentazione", "Documentation")))
    e.setOpenExternalLinks(True)
    e.setToolTip(u)
    e.setStyleSheet("font-size:11px;")
    return e


def intestazione(titolo, sotto="", aiuto="", doc=None):
    """The title block at the top of every page. doc: anchor in the docs page."""
    w = QWidget()
    v = QVBoxLayout(w)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(2)
    r = QHBoxLayout()
    r.setSpacing(8)
    t = QLabel(titolo)
    t.setObjectName("titolo_pagina")
    r.addWidget(t)
    if aiuto:
        r.addWidget(Aiuto(aiuto, titolo))
    if doc is not None:
        r.addWidget(link_doc(doc))
    r.addStretch(1)
    v.addLayout(r)
    if sotto:
        s = QLabel(sotto)
        s.setObjectName("sotto_pagina")
        s.setWordWrap(True)
        v.addWidget(s)
    return w


def _in_cima(scheda):
    """The cards of a row share the height of the tallest: the content of the
    others stays at the top, unless something inside is made to grow."""
    v = getattr(scheda, "v", None)
    if v is None or getattr(scheda, "_spinta", False):
        return
    cresce = Qt.Orientation.Vertical
    if not any(v.stretch(i) or (v.itemAt(i).widget() is not None and
                                v.itemAt(i).expandingDirections() & cresce) for i in range(v.count())):
        v.addStretch(1)


class GrigliaSchede(QWidget):
    """Cards in equal columns that REFLOW with the width: as many columns as
    fit, up to the maximum asked, never less than one. A window made narrow
    stacks the cards instead of squeezing them: a card counts for what it needs
    and never for less than LARGHEZZA_SCHEDA, because what does not fit in the
    width of a page is cut off, and there is no bar to go and see it."""
    LARGHEZZA_SCHEDA = 300

    def __init__(self, schede, colonne=3, parent=None):
        super().__init__(parent)
        from PyQt6.QtWidgets import QGridLayout
        self.schede = list(schede)
        self.massimo = max(1, colonne)
        self.colonne = 0
        self.g = QGridLayout(self)
        self.g.setContentsMargins(0, 0, 0, 0)
        self.g.setHorizontalSpacing(12)
        self.g.setVerticalSpacing(12)
        for s in self.schede:
            self._prepara(s)
        self._disponi(self.massimo)

    def _prepara(self, s):
        _in_cima(s)

    @staticmethod
    def _minimo(s):
        return max(s.minimumWidth(), s.minimumSizeHint().width())

    def minimumSizeHint(self):
        """The width of one column. With the width of the columns there are now,
        the page would never get narrow enough for one of them to leave."""
        m = super().minimumSizeHint()
        return QSize(max([self._minimo(s) for s in self.schede] or [0]), m.height())

    def _ci_stanno(self, n):
        """Do n columns fit in the width there is now?"""
        larghe = [max([self.LARGHEZZA_SCHEDA] + [self._minimo(s) for s in self.schede[c::n]])
                  for c in range(n)]
        return sum(larghe) + 12 * (n - 1) <= self.width()

    def _disponi(self, n):
        if n == self.colonne:
            return
        for s in self.schede:
            self.g.removeWidget(s)
        for c in range(max(self.colonne, n)):
            self.g.setColumnStretch(c, 0)
        for i, s in enumerate(self.schede):
            # a card alone on the last row takes all of it, or it leaves a hole
            alone = i == len(self.schede) - 1 and i % n == 0
            self.g.addWidget(s, i // n, i % n, 1, n if alone else 1)
        for c in range(n):
            self.g.setColumnStretch(c, 1)
        self.colonne = n

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        n = next((c for c in range(self.massimo, 1, -1) if self._ci_stanno(c)), 1)
        # rather two rows of two than three cards and a very wide one
        if n > 2 and len(self.schede) % n == 1:
            n -= 1
        self._disponi(n)


class FilaBottoni(GrigliaSchede):
    """A long row of buttons, which takes a second row when it has to."""
    LARGHEZZA_SCHEDA = 0

    def __init__(self, bottoni):
        super().__init__(bottoni, len(bottoni))
        self.g.setHorizontalSpacing(8)
        self.g.setVerticalSpacing(8)

    def _prepara(self, s):
        """Buttons have nothing to push to the top."""


def griglia_schede(*schede, colonne=3):
    """Cards laid out in equal columns, wrapping to the next row, reflowing
    to fewer columns when the window gets narrow."""
    return GrigliaSchede(schede, colonne)

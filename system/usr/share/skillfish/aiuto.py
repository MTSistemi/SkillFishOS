# -*- coding: utf-8 -*-
u"""The «?» dot of the SkillFishOS applications.

THE RULE (Mattia, 20/08/2026)
The window holds CONTROLS and DATA. Explanations — what a thing does, why it
exists, what it implies — sit BEHIND a «?» dot next to the title of what they
explain, and are read only if you want them.

WHY
A window full of paragraphs is read once: the first time. From the second on they
are noise between the user and the button they are looking for, and they hurt
precisely the pages that are reopened often. The reference is PrintFlow, which
does the same on the web.

WHY IT IS HERE AND NOT INSIDE EACH APPLICATION
Because there are six programs. Copied six times, at the first fix five would
stay wrong — it already happened with the language dictionaries, before they
became a shared module.

HOW TO USE IT
    import sys; sys.path.insert(0, "/usr/share/skillfish")
    from aiuto import Aiuto
    riga.addWidget(QLabel("Verifica dei dati"))
    riga.addWidget(Aiuto("Rilegge tutto il disco e controlla che..."))

⚠️ Importers must cope with its absence: the applications and this file are in
two different packages, and one may be older than the other.
Import it inside a try, and if it is missing show the text as before. A misplaced
explanation is a nuisance; an application that does not open is a fault.
"""
from __future__ import unicode_literals

import html as _html

import os

from PyQt6.QtCore import Qt, QPoint
from PyQt6.QtWidgets import QToolButton, QToolTip


def _(en):
    u"""The only word this module says on its own: «Aiuto».

    ⚠️ Even a single word must be translated: it is the title of the box, and in a
    German window an Italian «Aiuto» stands out. It goes through the shared
    dictionary as the applications do; if that is missing, it stays in English —
    never Italian, which is the project's rule.
    """
    lingua = (os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES")
              or os.environ.get("LANG") or "").lower()[:2]
    if lingua == "it":
        return {"Help": "Aiuto"}.get(en, en)
    try:
        from i18n import traduttore
        return traduttore(lingua)(en)
    except Exception:
        return en

# The brass theme colors, the same as the other applications.
_BRASS = ("QToolButton{color:#c8a45c;border:1px solid #7a6034;border-radius:9px;"
          "min-width:18px;max-width:18px;min-height:18px;max-height:18px;"
          "font-weight:700;padding:0;}"
          "QToolButton:hover{color:#f1e3c6;border-color:#c8a45c;}")
try:
    # the same button in the colours of the theme in use
    from palette import restyle
except Exception:
    # without the palette the button keeps the brass it was drawn with
    def restyle(sheet):
        return sheet


class Aiuto(QToolButton):
    u"""A «?» dot that shows `testo` on hover and on click.

    TWO WAYS OF SHOWING IT, AND IT CHOOSES
    Not all explanations are equally long, and one shape does not suit them all:

      - one or two sentences  -> a bubble attached to the dot. Light, covers
        nothing, goes away by itself.
      - a long text, with lists or warnings (the Tuner's help is like this)
        -> a box with a button to close it. A twelve-line bubble that vanishes at
        the first mouse movement is worse than nothing: you reread it three times
        and give up.

    `titolo` is only used by the box. If it is not passed and the text is long, a
    generic one is used — better a dull title than a window without a heading.
    """

    # ⚠️ The threshold is not a random round number: under ~240 characters a
    # bubble stays three lines over 340 pixels, readable at a glance. Above that,
    # or when the text already has double line breaks or bullet points, it is a
    # longer explanation and wants a window.
    SOGLIA = 240

    def __init__(self, testo, titolo=None, parent=None):
        super().__init__(parent)
        self.testo = testo or ""
        self.titolo = titolo
        self.setText("?")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAutoRaise(True)
        # ⚠️ NoFocus: without it, the dot joins the tab order and ends up selected
        # when the window opens, before the control you actually want to use.
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAccessibleName(self.testo)      # for screen readers
        self.setToolTip(self._ricco())
        self.colori()
        self.clicked.connect(self._mostra)

    def colori(self):
        """The colours of the theme in use: also for a window open while it changes."""
        self.setStyleSheet(restyle(_BRASS))

    def _ricco(self):
        # ⚠️ Two things together:
        # - the maximum width, or Qt writes the tooltip on a single line as wide
        #   as the whole screen;
        # - escaping, or an explanation containing a < is taken for a tag and
        #   disappears from there on.
        return ("<div style='max-width:340px; white-space:normal'>%s</div>"
                % _html.escape(self.testo).replace("\n", "<br>"))

    def _lungo(self):
        return (len(self.testo) > self.SOGLIA
                or "\n\n" in self.testo
                or "•" in self.testo)

    def _mostra(self):
        # Shown in TWO ways on purpose: by hovering you discover it by chance, by
        # clicking you reread it when needed. Nobody finds help that opens only
        # on click; help that opens only on hover cannot be reread.
        if self._lungo():
            from PyQt6.QtWidgets import QMessageBox
            # ⚠️ The parent is self.window(), not self: with the dot as parent
            # the box opens anchored to an 18-pixel button and Qt places it
            # wherever, often straddling the screen edge.
            QMessageBox.information(self.window(), self.titolo or _("Help"), self.testo)
        else:
            QToolTip.showText(self.mapToGlobal(QPoint(0, self.height() + 2)),
                              self._ricco(), self)


def accanto(layout, etichetta, testo):
    u"""Puts the label and its «?» next to each other in the layout.

    Handy where the title is already a QLabel: it avoids repeating three lines of
    layout everywhere, and above all avoids each application putting the dot at a
    different distance.
    """
    from PyQt6.QtWidgets import QHBoxLayout, QLabel
    riga = QHBoxLayout()
    riga.setSpacing(6)
    riga.addWidget(etichetta if isinstance(etichetta, QLabel) else QLabel(str(etichetta)))
    riga.addWidget(Aiuto(testo))
    riga.addStretch(1)
    layout.addLayout(riga)
    return riga

# -*- coding: utf-8 -*-
"""Guide: the user manual and the technical manual, read from guide.json.

The same file makes the PDFs (docs/manual/build.py) and the page of the Remote
Manager. A step shows the part of the picture around the control to press.
"""
import html
import json
import os
import re
import urllib.parse

from PyQt6.QtCore import QRect, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPen, QTextDocument
from PyQt6.QtWidgets import (QButtonGroup, QHBoxLayout, QLineEdit, QPushButton, QSplitter,
                             QTextBrowser, QTreeWidget, QTreeWidgetItem)

from .. import stile
from ..comune import LANG, L
from ..finestra import PaginaBase
from ..stile import intestazione

GUIDE = os.environ.get("SKILLFISH_GUIDE", "/usr/share/skillfish/guide")
CROP = (560, 330)          # what a step shows around the control, in points of the window
STEP_WIDTH = 330


class Guide:
    """guide.json in one language, as the HTML that a QTextBrowser understands."""

    def __init__(self, folder=GUIDE, lang=LANG):
        self.lang = lang if lang in ("it", "en") else "en"
        self.pictures = os.path.join(folder, "pictures", self.lang)
        with open(os.path.join(folder, "guide.json"), encoding="utf-8") as f:
            self.manuals = json.load(f)["manuals"]
        with open(os.path.join(self.pictures, "marks.json"), encoding="utf-8") as f:
            self.marks = json.load(f)

    def t(self, x):
        return x if isinstance(x, str) else x[self.lang]

    def titles(self, which):
        """{title of a section: (chapter, section)}: a bold title in the text is a link."""
        out = {}
        for chapter in self.manuals[which]["chapters"]:
            out[self.t(chapter["title"])] = (chapter["id"], "")
            for section in chapter["sections"]:
                out.setdefault(self.t(section["title"]), (chapter["id"], section["id"]))
        return out

    def rich(self, text, links=None):
        text = html.escape(text, quote=False)
        text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)

        def bold(m):
            place = (links or {}).get(html.unescape(m.group(1)))
            return '<a href="#%s/%s">%s</a>' % (*place, m.group(1)) if place else "<b>%s</b>" % m.group(1)
        return re.sub(r"\*\*(.+?)\*\*", bold, text)

    def picture(self, address, ratio=1.0):
        """The picture of an address "name" or "name|mark", framed and cut around the mark."""
        name, _bar, mark = address.partition("|")
        im = QImage(os.path.join(self.pictures, os.path.basename(name) + ".webp"))
        place = self.marks.get(name, {})
        at = place.get("marks", {}).get(mark)
        if im.isNull() or not at:
            return im
        k = im.width() / place["size"][0]
        x, y, w, h = (v * k for v in at)
        im = im.convertToFormat(QImage.Format.Format_RGB32)
        p = QPainter(im)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor("#f0841c"), 3 * k))
        p.drawRoundedRect(QRectF(x - 5 * k, y - 5 * k, w + 10 * k, h + 10 * k), 8 * k, 8 * k)
        p.end()
        cw, ch = min(im.width(), int(max(CROP[0] * k, w + 60 * k))), min(im.height(), int(max(CROP[1] * k, h + 60 * k)))
        left = min(max(0, int(x + w / 2 - cw / 2)), im.width() - cw)
        top = min(max(0, int(y + h / 2 - ch / 2)), im.height() - ch)
        im = im.copy(QRect(left, top, cw, ch)).scaledToWidth(
            int(STEP_WIDTH * ratio), Qt.TransformationMode.SmoothTransformation)
        p = QPainter(im)
        p.setPen(QColor(stile.SCHEDA_BORDO))
        p.drawRect(0, 0, im.width() - 1, im.height() - 1)
        p.end()
        im.setDevicePixelRatio(ratio)
        return im

    def block(self, b, links, wide):
        def t(x):
            return self.rich(self.t(x), links)
        if "p" in b:
            return "<p>%s</p>" % t(b["p"])
        if "code" in b:
            return '<table width="100%%" cellpadding="10" bgcolor="%s"><tr><td><pre>%s</pre></td></tr></table><p></p>' % (
                stile.INCAVO, html.escape(b["code"], quote=False))
        for kind, word, colour in (("note", L("Nota", "Note"), stile.AZZURRO), ("warn", L("Attenzione", "Warning"), stile.ARANCIO)):
            if kind in b:
                return ('<table width="100%%" cellspacing="0" cellpadding="10"><tr><td bgcolor="%s" style="border-left:4px solid %s">'
                        '<b style="color:%s">%s</b><br>%s</td></tr></table><p></p>') % (stile.SCHEDA, colour, colour, word, t(b[kind]))
        if "shot" in b:
            return '<p align="center"><img src="%s" width="%d"><br><span style="color:%s">%s</span></p>' % (
                b["shot"], self.fitting(b["shot"], wide), stile.TESTO_2, t(b["caption"]))
        line = 'style="border-bottom:1px solid %s"' % stile.SCHEDA_BORDO
        if "table" in b:
            head, *rows = [[t(c) for c in r] for r in b["table"]]
            return '<table width="100%%" cellspacing="0" cellpadding="7"><tr>%s</tr>%s</table><p></p>' % (
                "".join('<td bgcolor="%s"><b>%s</b></td>' % (stile.SCHEDA_ALTA, c) for c in head),
                "".join("<tr>%s</tr>" % "".join("<td %s>%s</td>" % (line, "<b>%s</b>" % c if not n else c)
                                                for n, c in enumerate(r)) for r in rows))
        out = []
        for n, s in enumerate(b["steps"], 1):
            text = "<p>%s</p>" % t(s["do"])
            if "then" in s:
                text += '<p style="color:%s"><span style="color:%s">&rarr;</span> %s</p>' % (
                    stile.TESTO_2, stile.OTTONE, t(s["then"]))
            cell = ""
            if "shot" in s:
                image = urllib.parse.quote(s["shot"] + ("|" + self.t(s["mark"]) if "mark" in s else ""))
                if wide < 2 * STEP_WIDTH:       # narrow window: the picture goes under the text
                    text += '<p><img src="%s" width="%d"></p>' % (image, min(STEP_WIDTH, max(120, wide - 80)))
                else:
                    cell = '<td width="%d" %s><img src="%s"></td>' % (STEP_WIDTH, line, image)
            out.append('<tr><td width="26" %s><p style="color:%s;font-size:18px"><b>%d</b></p></td><td %s %s>%s</td>%s</tr>' % (
                line, stile.OTTONE, n, line, "" if cell else 'colspan="2"', text, cell))
        return '<table width="100%%" cellspacing="0" cellpadding="8">%s</table><p></p>' % "".join(out)

    def fitting(self, name, wide):
        im = QImage(os.path.join(self.pictures, name + ".webp"))
        return min(im.width() or 1, 900, int(wide * .94), im.width() * 640 // (im.height() or 1))

    def chapter(self, which, ident, wide):
        links = self.titles(which)
        chapter = next(c for c in self.manuals[which]["chapters"] if c["id"] == ident)
        out = ["<h1>%s</h1><p style='color:%s'>%s</p>" % (
            self.rich(self.t(chapter["title"])), stile.TESTO_2, self.rich(self.t(chapter["intro"]), links))]
        for section in chapter["sections"]:
            out.append('<h2><a name="%s"></a>%s</h2>' % (section["id"], self.rich(self.t(section["title"]))))
            out += [self.block(b, links, wide) for b in section["blocks"]]
        return "".join(out)


class Reader(QTextBrowser):
    """The page of the manual; asks the Guide for the pictures."""

    def __init__(self, guide):
        super().__init__()
        self.guide = guide
        self.setOpenLinks(False)
        self.setObjectName("guida")
        self.document().setDefaultStyleSheet(
            "h1{color:%s;font-size:22px} h2{color:%s;font-size:16px;margin-top:22px} a{color:%s}"
            "code,pre{font-family:monospace;color:%s}" % (stile.OTTONE, stile.TESTO, stile.OTTONE, stile.TESTO))
        self.setStyleSheet("QTextBrowser#guida{background:%s;border:1px solid %s;border-radius:12px;padding:8px 14px;font-size:14px}"
                           % (stile.FONDO, stile.SCHEDA_BORDO))

    def loadResource(self, kind, url):
        if kind == QTextDocument.ResourceType.ImageResource.value:
            return self.guide.picture(urllib.parse.unquote(url.toString()), self.devicePixelRatioF())
        return None


class Pagina(PaginaBase):
    def __init__(self, finestra):
        super().__init__(finestra)
        self.intervallo_ms = 0
        self.which, self.shown = "user", None

    def costruisci(self):
        v = self.corpo_pieno()
        v.addWidget(intestazione(L("Guida", "Guide"), "", doc=""))
        self.guide = Guide()
        top = QHBoxLayout()
        self.group = QButtonGroup(self)
        self.kinds = {}
        for which, manual in self.guide.manuals.items():
            b = QPushButton(self.guide.t(manual["title"]))
            b.setCheckable(True)
            b.setChecked(which == self.which)
            b.clicked.connect(lambda _c=False, w=which: self.choose(w))
            self.group.addButton(b)
            self.kinds[which] = b
            top.addWidget(b)
        self.search = QLineEdit()
        self.search.setPlaceholderText(L("Cerca nella guida", "Search the guide"))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda _t: self.fill())
        top.addWidget(self.search, 1)
        v.addLayout(top)
        split = QSplitter()
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setWordWrap(True)
        self.tree.currentItemChanged.connect(self._chosen)
        self.reader = Reader(self.guide)
        self.reader.anchorClicked.connect(lambda u: self.go(*u.fragment().split("/")))
        split.addWidget(self.tree)
        split.addWidget(self.reader)
        split.setStretchFactor(1, 1)
        split.setSizes([250, 900])
        v.addWidget(split, 1)
        self.choose(self.which)

    def choose(self, which):
        self.which = which
        self.kinds[which].setChecked(True)
        self.fill()

    def fill(self):
        """The chapters and the sections, or only the ones that say what is searched."""
        asked = self.search.text().lower().split()
        self.tree.blockSignals(True)
        self.tree.clear()
        first = None
        for chapter in self.guide.manuals[self.which]["chapters"]:
            top = QTreeWidgetItem([self.guide.t(chapter["title"])])
            top.setData(0, Qt.ItemDataRole.UserRole, (chapter["id"], ""))
            for section in chapter["sections"]:
                said = self._said(section).lower()
                if all(w in said for w in asked):
                    item = QTreeWidgetItem(top, [self.guide.t(section["title"])])
                    item.setData(0, Qt.ItemDataRole.UserRole, (chapter["id"], section["id"]))
                    item.setToolTip(0, item.text(0))
                    first = first or (item if asked else top)
            if top.childCount():
                self.tree.addTopLevelItem(top)
                top.setExpanded(bool(asked))
        if first is None:
            nothing = QTreeWidgetItem([L("Nessun risultato.", "No results.")])
            nothing.setFlags(Qt.ItemFlag.NoItemFlags)
            self.tree.addTopLevelItem(nothing)
        self.tree.blockSignals(False)
        if first is not None:
            self.tree.setCurrentItem(first)

    def _said(self, x):
        if isinstance(x, dict) and set(x) == {"it", "en"}:
            return x[self.guide.lang] + " "
        if isinstance(x, str):
            return x + " "
        return "".join(map(self._said, x.values() if isinstance(x, dict) else x))

    def _chosen(self, item, _before=None):
        place = item.data(0, Qt.ItemDataRole.UserRole) if item else None
        if place:
            if not self.search.text():       # one chapter open at a time
                self.tree.collapseAll()
                (item.parent() or item).setExpanded(True)
            self.show_place(*place)

    def go(self, chapter, section=""):
        """Follow a link of the text: the list on the left goes there too."""
        if self.search.text():
            self.search.clear()
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            for item in [top] + [top.child(n) for n in range(top.childCount())]:
                if item.data(0, Qt.ItemDataRole.UserRole) == (chapter, section):
                    self.tree.setCurrentItem(item)
                    return

    def show_place(self, chapter, section):
        wide = self.reader.viewport().width() - 40
        if self.shown != (self.which, chapter, wide):
            self.shown = (self.which, chapter, wide)
            self.reader.setHtml(self.guide.chapter(self.which, chapter, wide))
        if section:
            self.reader.scrollToAnchor(section)
        else:
            self.reader.verticalScrollBar().setValue(0)
        asked = self.search.text().strip()
        if asked:
            self.reader.find(asked)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        if self.costruita and self.tree.currentItem() and self.shown \
                and abs(self.reader.viewport().width() - 40 - self.shown[2]) > 60:
            self._chosen(self.tree.currentItem())

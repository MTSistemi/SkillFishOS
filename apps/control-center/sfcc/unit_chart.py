# -*- coding: utf-8 -*-
"""One unit per chart, real numbers on the axes: what the Monitor uses since
26.09.2. Several series share a chart only when they share the unit, so the Y
axis is always true (degrees, MHz, watts...) and the X axis is time.

The first Monitor mapped every unit onto one 0-100 chart: readable as a
picture, useless as a number. Mattia's verdict: "on the axes there are only
percentages and seconds". Hence this.
"""
import bisect
import math

from PyQt6.QtCore import QLineF, QPointF, QRect, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QSizePolicy, QWidget

from . import style
from .common import L

DECIMALI = {"°C": 1, "%": 0, "rpm": 0, "W": 1, "A": 1, "V": 2, "MHz": 0, "mV": 0, "MB": 0}


def _passo_bello(campo, tacche=5):
    """A tick step from the 1-2-5 family so about `tacche` ticks fit."""
    if campo <= 0:
        return 1.0
    grezzo = campo / float(max(1, tacche))
    e = 10 ** math.floor(math.log10(grezzo))
    for m in (1, 2, 5, 10):
        if m * e >= grezzo:
            return m * e
    return 10 * e


class GraficoUnita(QWidget):
    """Several series of ONE unit, drawn with the true scale.

    campiona(t, valori) appends the values whose key is a series of this
    chart; carica(righe) replaces everything (the viewer). The legend is drawn
    in the header: name and current value, click to show or hide a line. The
    hover cursor is shared: the page pushes the time to every chart.
    """
    cursore_mosso = pyqtSignal(object)   # float seconds, or None
    FINESTRA = 300

    def __init__(self, titolo, unita, serie, y_min=None, y_max=None, parent=None,
                 minimo=0.0, rare=()):
        super().__init__(parent)
        # ⚠️ `minimo` IS THE SMALLEST SPAN THE AXIS CAN SHOW, and it is what keeps
        # an idle machine from looking agitated. Without a floor under the span,
        # the less something moves the more dramatic it looks: two degrees of
        # swing on an axis two degrees tall fill the box like a roller coaster.
        # y_min/y_max fix the edges when they are known; this is for when they
        # are not.
        self.minimo = float(minimo or 0.0)
        self.titolo, self.unita = titolo, unita
        self.rare = set(rare)        # in the legend only once they have a reading
        self.serie = [(k, e, QColor(c)) for k, e, c in serie]
        self.punti = dict((k, []) for k, _e, _c in self.serie)
        self.visibile = dict((k, True) for k, _e, _c in self.serie)
        self.y_min, self.y_max = y_min, y_max
        self.finestra = self.FINESTRA
        self.cursore_t = None
        self._legenda = {}
        # ⚠️ The axis and the lines are worked out once for what is loaded, not at
        # every paint. The cursor repaints seven charts at each move of the mouse,
        # and with an evening of recording that was five seconds a move.
        self._giro = 0               # moves whenever the data or the visible lines do
        self._scala_di = None        # (giro, low, high)
        self._tracce = (None, {})    # (what they were drawn for, {key: segments})
        self.setMinimumHeight(190)
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    # ---- data ------------------------------------------------------------------
    def campiona(self, t, valori):
        limite = t - self.finestra - 5
        for k, _e, _c in self.serie:
            v = valori.get(k)
            if v is not None:
                self.punti[k].append((t, float(v)))
            pts = self.punti[k]
            while pts and pts[0][0] < limite:
                pts.pop(0)
        self._giro += 1
        self.update()

    def carica(self, righe):
        """righe: list of (t, dict). The window becomes the whole span."""
        for k in self.punti:
            self.punti[k] = []
        for t, d in righe:
            for k, _e, _c in self.serie:
                v = d.get(k)
                if v is not None:
                    self.punti[k].append((t, float(v)))
        tempi = [t for t, _d in righe]
        self.finestra = max(10.0, float(tempi[-1] - tempi[0])) if tempi else self.FINESTRA
        self._giro += 1
        self.update()

    def azzera(self):
        for k in self.punti:
            self.punti[k] = []
        self.finestra = self.FINESTRA
        self._giro += 1
        self.update()

    def imposta_cursore(self, t):
        self.cursore_t = t
        self.update()

    def ultimo(self, k):
        pts = self.punti.get(k) or []
        return pts[-1][1] if pts else None

    def ha_dati(self):
        return any(self.punti[k] for k, _e, _c in self.serie)

    def _fine(self):
        fine = None
        for pts in self.punti.values():
            if pts:
                fine = pts[-1][0] if fine is None else max(fine, pts[-1][0])
        return fine

    def valore_a(self, k, quando):
        pts = self.punti.get(k) or []
        if not pts or quando < pts[0][0] - 2 or quando > pts[-1][0] + 2:
            return None
        i = bisect.bisect_left(pts, quando, key=lambda p: p[0])
        return min(pts[max(0, i - 1):i + 1], key=lambda p: abs(p[0] - quando))[1]

    # ---- geometry --------------------------------------------------------------
    def _area(self):
        return QRect(58, 30, max(1, self.width() - 68), max(1, self.height() - 52))

    def _scala(self):
        if self._scala_di is None or self._scala_di[0] != self._giro:
            self._scala_di = (self._giro,) + self._calcola_scala()
        return self._scala_di[1:]

    def _calcola_scala(self):
        valori = []
        for k, _e, _c in self.serie:
            if self.visibile[k]:
                valori += [v for _t, v in self.punti[k]]
        if self.y_min is not None and self.y_max is not None:
            return float(self.y_min), float(self.y_max)
        if not valori:
            return 0.0, 1.0
        basso, alto = min(valori), max(valori)
        if self.y_min is not None:
            basso = float(self.y_min)
        if alto - basso < 1e-9:
            alto = basso + (abs(basso) * 0.1 or 1.0)
        if self.minimo > 0 and (alto - basso) < self.minimo:
            # widen around the middle of what the data does, so the line stays
            # where it is instead of jumping when the axis widens
            centro = (alto + basso) / 2.0
            basso, alto = centro - self.minimo / 2.0, centro + self.minimo / 2.0
            if self.y_min is not None and basso < float(self.y_min):
                basso, alto = float(self.y_min), float(self.y_min) + self.minimo
        passo = _passo_bello(alto - basso, 4)
        basso = math.floor(basso / passo) * passo
        alto = (math.floor(alto / passo) + 1) * passo
        return basso, alto

    def _voci(self, metrica, spazio, dec):
        """The entries of the legend, shortened until they all fit in one row.

        A word said by the entry before goes first ("CPU avg, min, max"), then
        the longest name loses its end. A name disappears only when none can be
        shortened any more. The numbers are never cut: a number cut in half is
        another number.
        """
        voci = []
        for k, e, c in self.serie:
            if k in self.rare and not self.punti[k]:
                continue
            v = self.valore_a(k, self.cursore_t) if self.cursore_t is not None else self.ultimo(k)
            voci.append([k, c, v, e, "—" if v is None else ("%." + str(dec) + "f") % v])

        def larghezza():
            return sum(metrica.horizontalAdvance(("%s %s" % (n, s)).strip()) + 22 for _k, _c, _v, n, s in voci) - 6
        if larghezza() > spazio:
            prima = ""
            for x in voci:
                parola, _s, resto = x[3].partition(" ")
                if resto and parola == prima:
                    x[3] = resto
                prima = parola
        while larghezza() > spazio:
            con_nome = [x for x in voci if x[3]]
            lunga = max([x for x in con_nome if len(x[3].rstrip("….")) > 3] or con_nome,
                        key=lambda x: metrica.horizontalAdvance(x[3]), default=None)
            if not lunga:
                break
            nome = lunga[3].rstrip("….")
            lunga[3] = nome[:-1].rstrip() + "…" if len(nome) > 3 else ""
        return [(k, c, v, ("%s %s" % (n, s)).strip()) for k, c, v, n, s in voci]

    def _linee(self, a, inizio, basso, campo):
        """{key: segments} of the visible series, kept until something changes.

        More points than the chart has pixels are not drawn one by one: of each
        column the lowest and the highest stay, in the order they came, so that a
        peak of one second is still there in an evening of recording.

        ⚠️ Segments and not one QPainterPath: the outline of a path that goes up and
        down at every pixel took 0.2 s to fill, for each line of each chart.
        """
        per = (self._giro, a.width(), a.height(), inizio, self.finestra)
        if self._tracce[0] == per:
            return self._tracce[1]
        fuori = {}
        for k, _e, _c in self.serie:
            if not self.visibile[k]:
                continue
            pts = self.punti[k]
            pts = pts[bisect.bisect_left(pts, inizio, key=lambda p: p[0]):]
            if len(pts) > 4 * a.width():
                larga = self.finestra / float(a.width())
                colonne = {}
                for p in pts:
                    c = colonne.setdefault(int((p[0] - inizio) / larga), [p, p])
                    if p[1] < c[0][1]:
                        c[0] = p
                    if p[1] > c[1][1]:
                        c[1] = p
                pts = [p for c in colonne.values() for p in sorted({c[0], c[1]})]
            punti = [QPointF(a.left() + (t - inizio) / float(self.finestra) * a.width(),
                             a.bottom() - (v - basso) / campo * a.height()) for t, v in pts]
            fuori[k] = [QLineF(p, q) for p, q in zip(punti, punti[1:])]
        self._tracce = (per, fuori)
        return fuori

    # ---- painting --------------------------------------------------------------
    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        style.sfondo_scheda(p, self)
        a = self._area()
        ottone, scuro, griglia = QColor(style.OTTONE), QColor(style.TESTO_3), QColor(style.GRIGLIA)
        dec = DECIMALI.get(self.unita, 1)
        # ⚠️ THE SCALE IS COMPUTED BEFORE THE HEADER, not after: the little bars
        # under the legend values show where that number sits on THIS axis, so
        # the axis must already exist when they are drawn.
        basso, alto = self._scala()
        campo_scala = (alto - basso) or 1.0

        # header: title in spaced small caps, then the legend with the values
        #
        # Spaced letters make the line read as a divider rather than as something
        # to read: it names the box and gets out of the way. Same treatment as
        # the cards, and seven boxes on the same page must have headers that
        # look like the same thing.
        p.setPen(QPen(ottone, 1))
        f_capo = QFont(self.font().family(), 9, QFont.Weight.Bold)
        f_capo.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 2.0)
        p.setFont(f_capo)
        # ⚠️ The separator only if there is something to separate: the memory card
        # builds its chart without a title, and with the dot always added the
        # header became «· °C».
        capo = ("%s · %s" % (self.titolo, self.unita) if self.titolo
                else self.unita).upper()
        p.drawText(10, 19, capo)
        x = 10 + p.fontMetrics().horizontalAdvance(capo) + 18
        p.setFont(QFont(self.font().family(), 8))
        self._legenda = {}
        voci = self._voci(p.fontMetrics(), self.width() - x - 8, dec)
        for k, c, v, testo in voci:
            larg = p.fontMetrics().horizontalAdvance(testo) + 16
            self._legenda[k] = QRect(x, 4, larg, 18)
            col = c if self.visibile[k] else QColor(style.TESTO_3)
            p.setBrush(QBrush(col))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(x + 5, 13), 3.5, 3.5)
            p.setPen(QPen(col, 1))
            p.drawText(x + 12, 17, testo)
            # A little bar under the number, filled up to where that number sits
            # on this chart's axis. The number says how much, the bar says how
            # much is left, and seven charts can be read without reading
            # fourteen numbers. The scale is the one already in front of you, so
            # bar and line cannot contradict each other.
            if v is not None and self.visibile[k]:
                frazione = max(0.0, min(1.0, (v - basso) / campo_scala))
                bx, by, bw, bh = x + 12, 22, larg - 16, 3
                p.setPen(Qt.PenStyle.NoPen)
                sfondo = QColor(style.OTTONE)
                sfondo.setAlpha(38)
                p.setBrush(QBrush(sfondo))
                p.drawRoundedRect(QRectF(bx, by, bw, bh), 1.5, 1.5)
                if frazione > 0:
                    p.setBrush(QBrush(QColor(col)))
                    p.drawRoundedRect(QRectF(bx, by, max(bh, bw * frazione), bh), 1.5, 1.5)
            x += larg + 6
        # grid, Y labels with the true numbers
        campo = (alto - basso) or 1.0
        passo = _passo_bello(campo, 4)
        y = basso
        p.setFont(QFont(self.font().family(), 8))
        while y <= alto + 1e-9:
            yy = a.bottom() - (y - basso) / campo * a.height()
            p.setPen(QPen(griglia, 1))
            p.drawLine(a.left(), int(yy), a.right(), int(yy))
            p.setPen(QPen(scuro, 1))
            testo = ("%." + str(dec) + "f") % y
            p.drawText(a.left() - 6 - p.fontMetrics().horizontalAdvance(testo), int(yy) + 4, testo)
            y += passo
        fine = self._fine()
        inizio = (fine - self.finestra) if fine is not None else 0.0
        for i in range(0, 6):
            xx = a.left() + a.width() * i / 5.0
            p.setPen(QPen(griglia, 1))
            p.drawLine(int(xx), a.top(), int(xx), a.bottom())
            sec = int(round(self.finestra * (5 - i) / 5.0))
            p.setPen(QPen(scuro, 1))
            if sec == 0:
                testo = L("adesso", "now")
            elif sec < 120:
                testo = "-%d s" % sec
            else:
                testo = "-%d min" % (sec // 60)
            largo = p.fontMetrics().horizontalAdvance(testo)
            # the last label stays inside the frame
            p.drawText(min(int(xx) - largo // 2, self.width() - largo - 8), a.bottom() + 16, testo)
        if fine is None:
            p.setPen(QPen(scuro, 1))
            p.drawText(a.left() + 10, a.center().y(), L("ancora nessuna lettura", "no readings yet"))
            return
        # the lines
        linee = self._linee(a, inizio, basso, campo)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for k, _e, c in self.serie:
            if linee.get(k):
                # round ends, or the corners between two segments would be open
                p.setPen(QPen(c, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLines(linee[k])
        # the shared cursor
        if self.cursore_t is not None and inizio <= self.cursore_t <= fine + 1:
            xv = a.left() + (self.cursore_t - inizio) / float(self.finestra) * a.width()
            p.setPen(QPen(style.velo(style.OTTONE, 140), 1, Qt.PenStyle.DashLine))
            p.drawLine(int(xv), a.top(), int(xv), a.bottom())
            for k, _e, c in self.serie:
                if not self.visibile[k]:
                    continue
                v = self.valore_a(k, self.cursore_t)
                if v is None:
                    continue
                yv = a.bottom() - (v - basso) / campo * a.height()
                p.setBrush(QBrush(c))
                p.setPen(QPen(QColor(style.SCHEDA), 1.5))
                p.drawEllipse(QPointF(xv, yv), 3.5, 3.5)

    # ---- mouse -----------------------------------------------------------------
    def mouseMoveEvent(self, ev):
        a = self._area()
        fine = self._fine()
        if fine is None or not (a.left() <= ev.position().x() <= a.right()):
            self.cursore_mosso.emit(None)
            return
        inizio = fine - self.finestra
        self.cursore_mosso.emit(inizio + (ev.position().x() - a.left()) / float(max(1, a.width())) * self.finestra)

    def leaveEvent(self, ev):
        self.cursore_mosso.emit(None)

    def mousePressEvent(self, ev):
        for k, r in self._legenda.items():
            if r.contains(ev.position().toPoint()):
                self.visibile[k] = not self.visibile[k]
                self._giro += 1
                self.update()
                return

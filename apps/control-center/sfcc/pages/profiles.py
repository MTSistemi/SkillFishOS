# -*- coding: utf-8 -*-
"""Profiles: one click that sets the ceiling, the CPU, the fan and the scheduler.

A profile is a small dictionary; the shipped three live in
/usr/share/skillfish/profili.json, the ones you save in ~/.config/skillfish.
Applying a profile does not touch the curve itself: it moves the ceiling
within the curve that is already there, which is why it needs no trial.
"""
import re

from PyQt6.QtWidgets import QHBoxLayout, QInputDialog, QMessageBox, QPushButton, QWidget

from ..common import (GOV_CONF, PROFILI_SISTEMA, PROFILI_UTENTE, VENTOLA_CONF, L, Aiuto,
                      leggi_json, leggi_testo, scrivi_json, sh)
from ..helper import in_sfondo
from ..window import PaginaBase
from ..style import Scheda, Stato, griglia_schede, intestazione
from .fan import PRESET as PRESET_VENTOLA, nome_preset

PREDEFINITI = {
    "silenzioso": {"nome_it": "Silenzioso", "nome_en": "Quiet", "tetto": 1850, "cpu": 3500,
                   "ventola": "silenzioso", "scx": False,
                   "desc_it": "Tetto 1850, ventola bassa: per film, navigazione e giochi leggeri. Dieci gradi in meno, quasi gli stessi fotogrammi.",
                   "desc_en": "Ceiling 1850, fan low: for films, browsing and light games. Ten degrees less, nearly the same frames."},
    "equilibrato": {"nome_it": "Equilibrato", "nome_en": "Balanced", "tetto": 2000, "cpu": 3500,
                    "ventola": "equilibrato", "scx": True,
                    "desc_it": "Tetto 2000, ventola equilibrata, schedulatore nei giochi. Quello di tutti i giorni.",
                    "desc_en": "Ceiling 2000, balanced fan, scheduler while gaming. The everyday one."},
    "prestazioni": {"nome_it": "Prestazioni", "nome_en": "Performance", "tetto": 2100, "cpu": 3500,
                    "ventola": "prestazioni", "scx": True,
                    "desc_it": "Tetto 2100, la curva misurata, ventola pronta. Si sente la ventola.",
                    "desc_en": "Ceiling 2100, the measured curve, fan ready. You will hear the fan."},
}


def profili_tutti():
    out = dict(PREDEFINITI)
    out.update(leggi_json(PROFILI_SISTEMA, {}) or {})
    for k, v in (leggi_json(PROFILI_UTENTE, {}) or {}).items():
        v = dict(v)
        v["utente"] = True
        out[k] = v
    return out


def cpu_su_disco(testo):
    """(MHz, undervolt step, degrees) of the overclock file, 0 / 0 / 95 without it."""
    def valore(nome, ripiego):
        m = re.search(r"^\s*%s\s*=\s*(-?\d+)" % nome, testo, re.M)
        return int(m.group(1)) if m else ripiego
    return valore("frequency", 0), valore("scale", 0), valore("max_temperature", 95)


def curva_pulita(c):
    """A fan curve as plain numbers, so that two of them can be compared."""
    try:
        return [[round(float(x), 1), round(float(y), 1)] for x, y in c or []]
    except (TypeError, ValueError):
        return []


def curva_ventola(p):
    """The fan curve a profile asks for: one of ours by name, or its own."""
    return PRESET_VENTOLA.get(p.get("ventola")) or p.get("curva") or []


# What the processor runs when nobody has set anything since power on.
CPU_DI_SERIE = (3500, 0)


def in_uso(p, att, bc250=True):
    """Whether the machine is running this profile right now."""
    if att["scx"] != bool(p.get("scx")) or att["ventola"] != p.get("ventola"):
        return False
    if p.get("curva") and p.get("ventola") not in PRESET_VENTOLA and curva_pulita(p["curva"]) != curva_pulita(att["curva"]):
        return False
    if not bc250:
        return True
    if att["tetto"] != p.get("tetto") or (p.get("cpu") and att["cpu"] != p["cpu"]):
        return False
    # The files say what was chosen. With the governor off nobody follows that
    # ceiling, and a clock never applied since power on is not there.
    if not att.get("gov", True) and p.get("tetto"):
        return False
    if not att.get("oc", True) and p.get("cpu") and (p["cpu"], p.get("scale", 0)) != CPU_DI_SERIE:
        return False
    return all(k not in p or p[k] == att[k] for k in ("scale", "temp"))


class Annullato(Exception):
    """The password was refused: whoever said no to one is not asked four times."""


def nome_profilo(k, p):
    return L(p.get("nome_it") or p.get("nome") or k, p.get("nome_en") or p.get("nome") or k)


class Pagina(PaginaBase):
    def __init__(self, finestra):
        super().__init__(finestra)
        self.intervallo_ms = 4000
        self.schede = {}
        self._disegnato = None
        self._in_corso = False

    def costruisci(self):
        self.v = self.corpo_scorrevole()
        self.v.addWidget(intestazione(L("Profili", "Profiles"), L(
            "Un clic per tetto GPU, CPU, ventola e schedulatore insieme. La curva non si tocca: "
            "il profilo sposta il tetto dentro alla curva che c'è già.",
            "One click for GPU ceiling, CPU, fan and scheduler together. The curve is not "
            "touched: a profile moves the ceiling within the curve that is already there.")))
        self.griglia = QWidget()
        self.v.addWidget(self.griglia)
        r = QHBoxLayout()
        b = QPushButton(L("Salva lo stato attuale come profilo", "Save the current state as a profile"))
        b.clicked.connect(self._salva_attuale)
        r.addWidget(b)
        r.addWidget(Aiuto(L("Salva tetto, CPU, ventola e schedulatore come sono adesso in un profilo tuo.",
            "Saves ceiling, CPU, fan and scheduler as they are now in a profile of yours."), L("Profili", "Profiles")))
        r.addStretch(1)
        self.v.addLayout(r)
        self.v.addStretch(1)
        self._rifai()

    def _stato_attuale(self):
        g = leggi_json(GOV_CONF, {})
        f = leggi_json(VENTOLA_CONF, {})
        mhz, scale, temp = cpu_su_disco(leggi_testo("/etc/bc250-smu-oc.conf"))
        rc, en, _ = sh("systemctl is-enabled skillfish-scx.path 2>/dev/null", 5)
        _rc, gov, _ = sh("systemctl is-active skillfish-vf-governor.service 2>/dev/null", 5)
        return {"tetto": int(g.get("freq_max", 0) or 0), "cpu": mhz, "scale": scale, "temp": temp,
                "ventola": f.get("preset", ""), "curva": f.get("curva") or [], "scx": en == "enabled",
                "gov": gov == "active", "oc": bool(leggi_testo("/run/skillfish-cpu-applied"))}

    def _solo_per_ora(self, p):
        """Whether the next boot forgets a part of this profile: the governor and the
        clock of the CPU come back only if they were told to, in the Tuner."""
        if not self.finestra.bc250:
            return False
        def al_boot(unita):
            return sh("systemctl is-enabled %s 2>/dev/null" % unita, 5)[1].strip() == "enabled"
        if p.get("tetto") and not al_boot("skillfish-vf-governor.service"):
            return True
        return (bool(p.get("cpu")) and (p["cpu"], p.get("scale", 0)) != CPU_DI_SERIE
                and not al_boot("bc250-smu-oc.service"))

    def _rifai(self):
        vecchio = self.griglia
        schede = []
        att = self._stato_attuale()
        profili = profili_tutti()
        # Only when something changed: drawing the cards again under a click
        # loses the click, and the focus of whoever is using a controller.
        if self._disegnato == (att, profili):
            return
        self._disegnato = (att, profili)
        bc250 = self.finestra.bc250
        self.schede = {}
        for k, p in profili.items():
            desc = L(p.get("desc_it") or p.get("desc", ""), p.get("desc_en") or p.get("desc", ""))
            s = Scheda(nome_profilo(k, p), desc)
            attivo = in_uso(p, att, bc250)
            b = Stato(L("attivo", "active") if attivo else "", "bene")
            if attivo:
                s.testa.insertWidget(s.testa.count() - 1, b)
            if bc250:
                s.riga(L("Tetto GPU", "GPU ceiling"), "%s MHz" % (p.get("tetto") or "—"))
                uv = "  ·  UV %d" % p["scale"] if p.get("scale") else ""
                s.riga("CPU", ("%s MHz" % (p.get("cpu") or "—")) + uv)
            s.riga(L("Ventola", "Fan"), nome_preset(p.get("ventola", "")))
            s.riga(L("Schedulatore", "Scheduler"), L("nei giochi", "while gaming") if p.get("scx") else L("di serie", "stock"))
            voci = [(L("Applica", "Apply"), lambda _c=False, k=k: self._applica(k), True)]
            if p.get("utente"):
                voci.append((L("Elimina", "Delete"), lambda _c=False, k=k: self._elimina(k), False))
            s.bottoni(*voci)
            schede.append(s)
            self.schede[k] = s
        self.griglia = griglia_schede(*schede, colonne=3)
        self.v.replaceWidget(vecchio, self.griglia)
        vecchio.deleteLater()

    def aggiorna(self):
        self._rifai()

    def _applica(self, k):
        p = profili_tutti().get(k)
        if not p or self._in_corso:
            return
        self._in_corso = True
        self.griglia.setEnabled(False)
        self.toast(L("Applico il profilo…", "Applying the profile…"), 30)

        def lavoro():
            try:
                return self._manda_tutto(p)
            except Annullato:
                return None
        # the password, the governor that restarts, the fan: seconds of a dead window
        in_sfondo(lavoro, lambda errori: self._applicato(k, p, errori), self)

    def _applicato(self, k, p, errori):
        self._in_corso = False
        self.griglia.setEnabled(True)
        if errori is None:
            self.toast(L("autenticazione annullata", "authentication cancelled"))
            return
        if isinstance(errori, dict):        # the work itself broke
            errori = [errori.get("err") or "?"]
        esito = L("Profilo «%s» applicato", "Profile «%s» applied") % nome_profilo(k, p)
        if not errori and self._solo_per_ora(p):
            esito += ". " + L("Vale fino al riavvio: per tenerlo, nel Tuner accendi il governor e premi «Salva al boot».",
                              "It lasts until the next restart: to keep it, switch the governor on in the Tuner and press “Save at boot”.")
        self.toast("; ".join(errori) if errori else esito, 7)
        self._rifai()

    def _manda(self, **kw):
        r = self.demone.cmd(**kw)
        if r.get("annullato"):
            raise Annullato()
        return r

    def _manda_tutto(self, p):
        """Everything a profile sets, one command each. Returns what went wrong."""
        errori = []
        bc250 = self.finestra.bc250
        g = dict(leggi_json(GOV_CONF, {}))
        pts = g.get("curva") or []
        if bc250 and pts and p.get("tetto"):
            g["freq_max"] = max(pts[0][0], min(pts[-1][0], int(p["tetto"])))
            r = self._manda(cmd="gov-set", conf=g)
            if not r.get("ok"):
                errori.append("GPU: " + r.get("err", "?"))
        if bc250 and p.get("cpu"):
            # a profile that does not say keeps the undervolt and the limit in use
            _mhz, scale, temp = cpu_su_disco(leggi_testo("/etc/bc250-smu-oc.conf"))
            r = self._manda(cmd="apply-cpu", mhz=int(p["cpu"]), scale=int(p.get("scale", scale)),
                            temp=int(p.get("temp", temp)))
            if not r.get("ok"):
                errori.append("CPU: " + r.get("err", "?"))
        curva = curva_ventola(p)
        if curva:
            # on a new system the helper fills in the output and the temperatures
            f = dict(leggi_json(VENTOLA_CONF, {}), curva=curva, preset=p["ventola"], attivo=True)
            r = self._manda(cmd="ventola", azione="scrivi", dati=f)
            if not r.get("ok"):
                errori.append(L("ventola", "fan") + ": " + r.get("err", "?"))
        elif p.get("ventola") == "personalizzata":
            errori.append(L("ventola: il profilo è stato salvato senza la sua curva, salvalo di nuovo",
                            "fan: the profile was saved without its curve, save it again"))
        if "scx" in p:
            r = self._manda(cmd="scx-set", on=bool(p["scx"]))
            if not r.get("ok") and bool(p["scx"]):
                errori.append(L("schedulatore", "scheduler") + ": " + r.get("err", "?"))
        return errori

    def _salva_attuale(self):
        nome, ok = QInputDialog.getText(self, L("Nuovo profilo", "New profile"), L("Come lo chiami?", "What do you call it?"))
        if not ok or not nome.strip():
            return
        att = self._stato_attuale()
        chiave = "".join(c for c in nome.strip().lower().replace(" ", "-") if c.isalnum() or c == "-") or "profilo"
        d = leggi_json(PROFILI_UTENTE, {}) or {}
        # "Gioco 1" and "gioco-1" end up with the same key, and so do our own names
        if chiave in profili_tutti() and QMessageBox.question(
                self, L("Nuovo profilo", "New profile"),
                L("C'è già il profilo «%s». Lo sostituisco?", "Profile «%s» is already there. Replace it?")
                % nome_profilo(chiave, profili_tutti()[chiave])) != QMessageBox.StandardButton.Yes:
            return
        # No preset name means a curve drawn by hand: the name alone would lose it.
        ventola = att["ventola"] or ("personalizzata" if att["curva"] else "equilibrato")
        d[chiave] = {"nome_it": nome.strip(), "nome_en": nome.strip(), "tetto": att["tetto"], "cpu": att["cpu"],
                     "ventola": ventola, "scx": att["scx"],
                     "desc_it": "Salvato da te.", "desc_en": "Saved by you."}
        if att["cpu"]:
            d[chiave].update(scale=att["scale"], temp=att["temp"])
        if ventola not in PRESET_VENTOLA:
            d[chiave]["curva"] = att["curva"]
        scrivi_json(PROFILI_UTENTE, d)
        self._rifai()

    def _elimina(self, k):
        d = leggi_json(PROFILI_UTENTE, {}) or {}
        if k in d and QMessageBox.question(self, L("Eliminare?", "Delete?"), L("Tolgo il profilo «%s»?", "Remove profile «%s»?") % nome_profilo(k, d[k])) == QMessageBox.StandardButton.Yes:
            del d[k]
            scrivi_json(PROFILI_UTENTE, d)
            self._rifai()

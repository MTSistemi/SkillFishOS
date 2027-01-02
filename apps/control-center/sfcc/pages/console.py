# -*- coding: utf-8 -*-
"""Console: Steam Big Picture inside gamescope, like a SteamOS session.

Two ways in: the session picked at the login screen, and this button, which
starts gamescope over the running desktop. Quitting Steam, or "Return to
desktop" inside it, brings the desktop back with every window where it was.
"""
import os
import subprocess
import time

import steamconf
from PyQt6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QMessageBox

from ..common import IMPOSTAZIONI, L, leggi_json, scrivi_json, sh
from ..helper import in_sfondo
from ..window import PaginaBase
from ..style import Scheda, Stato, griglia_schede, intestazione

GAMING_MODE = "/usr/local/bin/skillfish-gaming-mode"
SESSIONE = "/usr/share/wayland-sessions/skillfish-gaming.desktop"


def close_steam(wait=30):
    """Ask the open Steam to end, and wait for it. True when it is gone."""
    sh("flatpak run com.valvesoftware.Steam -shutdown", 20)
    end = time.monotonic() + wait
    while steamconf.launcher_open("steam"):
        if time.monotonic() > end:
            return False
        time.sleep(0.5)
    return True


class Pagina(PaginaBase):
    def __init__(self, finestra):
        super().__init__(finestra)
        self.intervallo_ms = 3000

    def costruisci(self):
        v = self.corpo_scorrevole()
        v.addWidget(intestazione("Console", L(
            "Steam Big Picture a tutto schermo dentro gamescope, con il controller: la scheda come una "
            "console. Si esce da Steam, e il desktop è ancora lì.",
            "Steam Big Picture full screen inside gamescope, with the controller: the board as a console. "
            "Quit Steam, and the desktop is still there.")))
        self.c_avvia = Scheda(L("Adesso", "Now"), L("Parte sopra al desktop: gamescope prende lo schermo e Steam si apre in modalità console.",
            "Starts on top of the desktop: gamescope takes the screen and Steam opens in console mode."))
        self.b_stato = Stato("", "quieto")
        self.c_avvia.testa.insertWidget(self.c_avvia.testa.count() - 1, self.b_stato)
        imp = leggi_json(IMPOSTAZIONI, {}) or {}
        cons = imp.get("console", {})
        r = QHBoxLayout()
        r.addWidget(QLabel(L("Risoluzione", "Resolution")))
        self.ris = QComboBox()
        for w, h in ((1920, 1080), (2560, 1440), (3840, 2160), (1280, 720)):
            self.ris.addItem("%d×%d" % (w, h), (w, h))
        i = self.ris.findText("%d×%d" % (cons.get("w", 1920), cons.get("h", 1080)))
        self.ris.setCurrentIndex(i if i >= 0 else 0)
        r.addWidget(self.ris)
        r.addWidget(QLabel("Hz"))
        self.hz = QComboBox()
        for hz in (60, 120, 144, 50):
            self.hz.addItem(str(hz), hz)
        i = self.hz.findData(cons.get("r", 60))
        self.hz.setCurrentIndex(i if i >= 0 else 0)
        r.addWidget(self.hz)
        r.addStretch(1)
        self.ris.activated.connect(self._salva_misura)
        self.hz.activated.connect(self._salva_misura)
        self.c_avvia.aggiungi(r)
        self.c_avvia.bottoni((L("Avvia la console", "Start the console"), self._avvia, True),
                             (L("Torna al desktop", "Back to the desktop"), self._desktop, False))

        self.c_sessione = Scheda(L("Dalla schermata di accesso", "From the login screen"), L("Nella schermata di accesso scegli la sessione «SkillFishOS Console»: la scheda parte in Steam senza desktop.",
            "On the login screen pick the «SkillFishOS Console» session: the board starts into Steam, no desktop."))
        nota = QLabel(L("Risoluzione e Hz scelti qui accanto valgono anche dalla schermata di accesso.",
                        "The resolution and Hz chosen here hold from the login screen too."))
        nota.setWordWrap(True)
        self.c_sessione.aggiungi(nota)
        self.r_sess = self.c_sessione.riga(L("Sessione installata", "Session installed"))
        self.r_gs = self.c_sessione.riga("gamescope")
        self.r_steam = self.c_sessione.riga("Steam")
        v.addWidget(griglia_schede(self.c_avvia, self.c_sessione, colonne=2))
        v.addStretch(1)
        self.r_sess.setText(L("sì", "yes") if os.path.exists(SESSIONE) else L("no", "no"))
        rc, out, _ = sh("/usr/games/gamescope --version 2>&1 | sed 's/\\x1b\\[[0-9;]*m//g' | grep -oE '[0-9]+\\.[0-9]+[0-9a-z.-]*' | head -1", 5)
        self.r_gs.setText(out.strip() or L("presente", "present") if os.path.exists("/usr/games/gamescope") else L("manca", "missing"))
        rc, out, _ = sh("flatpak info com.valvesoftware.Steam --show-ref 2>/dev/null", 10)
        self.steam = rc == 0
        self.r_steam.setText("flatpak" if self.steam else L("manca", "missing"))

    def aggiorna(self):
        rc, out, _ = sh("pgrep -x 'gamescope(-wl)?' >/dev/null && echo si", 5)   # recent ones rename themselves
        on = out.strip() == "si"
        self.b_stato.setText(L("in corso", "running") if on else L("ferma", "stopped"))
        self.b_stato.tono("bene" if on else "quieto")

    def _salva_misura(self, *_):
        w, h = self.ris.currentData()
        imp = leggi_json(IMPOSTAZIONI, {}) or {}
        imp["console"] = {"w": w, "h": h, "r": self.hz.currentData()}
        scrivi_json(IMPOSTAZIONI, imp)
        return imp["console"]

    def _avvia(self):
        if not os.path.exists(GAMING_MODE):
            self.toast(L("manca skillfish-console", "skillfish-console is missing"))
            return
        # it may have been installed with this page open
        if not self.steam and sh("flatpak info com.valvesoftware.Steam --show-ref 2>/dev/null", 10)[0] != 0:
            self.toast(L("%s non è installato", "%s is not installed") % "Steam", 6)
            return
        # a second Steam hands over to the one that is open and ends, and gamescope
        # with it: the screen went black for a moment and nothing else happened
        if steamconf.launcher_open("steam"):
            if QMessageBox.question(self, "Steam", L(
                    "Steam è già aperto sul desktop, e la console ne apre uno suo. Lo chiudo e avvio la console? "
                    "Se c'è un gioco in corso, salva prima.",
                    "Steam is already open on the desktop, and the console opens its own. Close it and start the "
                    "console? If a game is running, save first.")) != QMessageBox.StandardButton.Yes:
                return
            self.toast(L("Chiudo Steam…", "Closing Steam…"))
            in_sfondo(close_steam, self._steam_chiuso, self)
            return
        self._parti()

    def _steam_chiuso(self, chiuso):
        if chiuso:
            self._parti()
        else:
            self.toast(L("Steam è ancora aperto: chiudilo e riprova.", "Steam is still open: close it and try again."), 8)

    def _parti(self):
        c = self._salva_misura()
        env = dict(os.environ, GAMESCOPE_W=str(c["w"]), GAMESCOPE_H=str(c["h"]), GAMESCOPE_R=str(c["r"]))
        subprocess.Popen([GAMING_MODE], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def _desktop(self):
        sh("/usr/local/bin/steamos-session-select desktop", 20)

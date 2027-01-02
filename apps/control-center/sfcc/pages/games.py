# -*- coding: utf-8 -*-
"""Games: our Mesa, the scheduler, Proton, FSR 4.

Everything a game runs through, in one place. Our Mesa is switched per launcher
(a flatpak override) or for the whole system (a divert of the 64-bit driver);
the scheduler is armed through GameMode; Proton versions are fetched from
GitHub and installed into Steam and Heroic, the way ProtonUp-Qt would if it
started on this board.
"""
import configparser
import hashlib
import importlib.machinery
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request

import steamconf
from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import (QCheckBox, QHBoxLayout, QLabel, QListWidget,
                             QListWidgetItem, QMessageBox, QProgressBar)

from .. import style
from ..common import L, e_bc250, sh
from ..helper import in_sfondo
from ..window import PaginaBase
from ..style import Scheda, Stato, griglia_schede, intestazione

MESA_CLI = "/usr/bin/skillfish-mesa"
STEAM_APP = "com.valvesoftware.Steam"
HEROIC_APP = "com.heroicgameslauncher.hgl"
CASA = os.path.expanduser("~")
STEAM_TOOLS = os.path.join(CASA, ".var/app/%s/data/Steam/compatibilitytools.d" % STEAM_APP)
STEAM_CONFIG = os.path.join(CASA, ".var/app/%s/data/Steam/config/config.vdf" % STEAM_APP)
HEROIC_TOOLS = os.path.join(CASA, ".var/app/%s/config/heroic/tools/proton" % HEROIC_APP)
HEROIC_CONFIG = os.path.join(CASA, ".var/app/%s/config/heroic/config.json" % HEROIC_APP)
HEROIC_GAMES = os.path.join(os.path.dirname(HEROIC_CONFIG), "GamesConfig")
OVERRIDES = os.path.join(CASA, ".local/share/flatpak/overrides")
GE_API = "https://api.github.com/repos/GloriousEggroll/proton-ge-custom/releases?per_page=15"
FSR4_ENV = ("PROTON_USE_OPTISCALER", "PROTON_FSR4_UPGRADE")
# FreeFG runs in its own process: sfcc/freefg.py is a script as well as a module.
FREEFG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "freefg.py")
# The corrected copy of a GE-Proton release, same arrangement.
PROTONFIX = os.path.join(os.path.dirname(FREEFG), "protonfix.py")


def freefg(*args, timeout=1800):
    """Run sfcc/freefg.py; its last stdout line is JSON."""
    return _programma(FREEFG, *args, timeout=timeout)


def protonfix(*args):
    """Run sfcc/protonfix.py; its last stdout line is JSON."""
    return _programma(PROTONFIX, *args, timeout=900)


def _programma(percorso, *args, timeout):
    try:
        r = subprocess.run([sys.executable, percorso, *args], capture_output=True, text=True, timeout=timeout)
        righe = [x for x in r.stdout.splitlines() if x.strip()]
        return json.loads(righe[-1]) if righe else {"ok": False, "errore": r.stderr.strip()[-400:]}
    except Exception as e:
        return {"ok": False, "errore": str(e)}


_mesa_letto = {}        # the switch as loaded, by date of the file: an update changes it


def _mesa_modulo():
    """The switch script, loaded as a module (it has no .py extension)."""
    try:
        quando = os.stat(MESA_CLI).st_mtime_ns
    except OSError:
        return None
    if quando not in _mesa_letto:
        m = _mesa_carica()
        if m is None:
            return None
        _mesa_letto.clear()
        _mesa_letto[quando] = m
    return _mesa_letto[quando]


def _mesa_carica():
    try:
        loader = importlib.machinery.SourceFileLoader("skillfish_mesa", MESA_CLI)
        spec = importlib.util.spec_from_loader("skillfish_mesa", loader)
        m = importlib.util.module_from_spec(spec)
        loader.exec_module(m)
        return m
    except Exception:
        return None


def _override(app):
    c = configparser.RawConfigParser()
    c.optionxform = str
    c.read(os.path.join(OVERRIDES, app))
    for s in ("Context", "Environment"):
        if not c.has_section(s):
            c.add_section(s)
    return c


def _scrivi_override(app, c):
    """Beside and swapped: cut short, the file would lose what the user allowed the
    launcher to see, a library on another disk for one."""
    vero = os.path.realpath(os.path.join(OVERRIDES, app))
    os.makedirs(os.path.dirname(vero), exist_ok=True)
    nuovo = vero + ".skillfish-new"
    try:
        with open(nuovo, "w", encoding="utf-8", newline="\n") as fh:
            c.write(fh, space_around_delimiters=False)
            fh.flush()
            os.fsync(fh.fileno())
        if os.path.exists(vero):
            shutil.copymode(vero, nuovo)
        os.replace(nuovo, vero)
    except OSError:
        if os.path.exists(nuovo):
            os.unlink(nuovo)
        raise


def _mesa_stato(app):
    """⚠️ ASK THE SWITCH, not this user's override file. From 26.09.4 the driver
    is turned on for everybody through a system-wide flatpak override, and a
    window that only reads ~/.local/share/flatpak/overrides shows two empty
    boxes while the games are in fact running on our driver."""
    m = _mesa_modulo()
    if m is None:
        return None
    if hasattr(m, "app_attiva"):
        try:
            return bool(m.app_attiva(app))
        except Exception:
            pass
    try:
        c = _override(app)
    except (configparser.Error, ValueError):
        return False            # not a file flatpak can read either
    icd = c.get("Environment", "VK_DRIVER_FILES", fallback=None)
    unset = c.get("Context", "unset-environment", fallback="")
    return icd == m.ICD and "VK_DRIVER_FILES" not in unset


def _fsr4_stato(app):
    try:
        c = _override(app)
    except (configparser.Error, ValueError):
        return False            # not a file flatpak can read either
    return all(c.get("Environment", k, fallback="") == "1" for k in FSR4_ENV)


def _fsr4_set(app, on):
    c = _override(app)
    v = c.get("Context", "unset-environment", fallback="")
    resto = [x for x in v.split(";") if x and x not in FSR4_ENV]
    if resto:
        c.set("Context", "unset-environment", ";".join(resto) + ";")
    elif c.has_option("Context", "unset-environment"):
        c.remove_option("Context", "unset-environment")
    for k in FSR4_ENV:
        if on:
            c.set("Environment", k, "1")
        elif c.has_option("Environment", k):
            c.remove_option("Environment", k)
    _scrivi_override(app, c)


def nome_interno(cartella, n):
    """The name Steam knows a compatibility tool by.

    ⚠️ It is NOT the name of the folder. GE-Proton11-6 sits in a folder called
    GE-Proton11-6 and declares itself "GE-Proton11-6-x86_64"; writing the
    folder name into config.vdf makes Steam find no tool and start the game's
    .exe with no Proton, which dies instantly and looks like a broken game.
    """
    try:
        with open(os.path.join(cartella, n, "compatibilitytool.vdf"), encoding="utf-8", errors="replace") as f:
            t = f.read()
        m = re.search(r'"compat_tools"\s*\{\s*"([^"]+)"', t)
        if m:
            return m.group(1)
    except OSError:
        # no compatibilitytool.vdf, or unreadable: fall back to the folder name
        pass
    return n


def cartella_di(n, cartelle):
    """The installed folder of GE-Proton release n among `cartelle`, or None.

    ⚠️ The folder is not always the release name. Up to GE-Proton11-11 the
    tarball unpacks into GE-Proton11-11; from GE-Proton11-12 it unpacks into
    GE-Proton11-12-x86_64. Comparing names only, the page listed the release
    as "not installed" next to a second row for the folder, and "Install"
    downloaded the same 500 MB again.
    """
    for d in (n, n + "-x86_64"):
        if d in cartelle:
            return d
    return None


def d3d12_dubbia(n):
    """True for the GE-Proton releases whose vkd3d-proton skips a barrier.

    vkd3d-proton f7f9beb7 (11/11/2026) can miss the barrier after a buffer
    ClearUAV. On the BC-250 it shows as blue static in Direct3D 12 (Time Spy).
    It is in GE-Proton11-13 to 11-20; 11-12 is the last one before it. The next
    releases are not listed until their vkd3d-proton has been looked at.
    """
    return bool(re.fullmatch(r"GE-Proton11-(1[3-9]|20)(-x86_64)?", n))


def proton_installati():
    out = {}
    for nome, cartella in (("steam", STEAM_TOOLS), ("heroic", HEROIC_TOOLS)):
        try:
            out[nome] = sorted(d for d in os.listdir(cartella) if not d.startswith(".") and os.path.isdir(os.path.join(cartella, d)))
        except OSError:
            out[nome] = []
    return out


def heroic_default():
    try:
        with open(HEROIC_CONFIG) as f:
            d = json.load(f)
        return (d.get("defaultSettings", {}).get("wineVersion") or {}).get("name", "")
    except Exception:
        return ""


def steam_default():
    try:
        with open(STEAM_CONFIG, encoding="utf-8", errors="replace") as f:
            return steamconf.default_tool(f.read())
    except OSError:
        # no config.vdf, or unreadable: no default tool to report
        return ""


def giochi_con(chi, cartella, sotto):
    """How many games of a launcher were given this version by name."""
    if chi == "Heroic":
        return len(steamconf.heroic_games_with(HEROIC_GAMES, sotto))
    try:
        with open(STEAM_CONFIG, encoding="utf-8", errors="replace") as f:
            return len(steamconf.games_with(f.read(), sotto, nome_interno(cartella, sotto)))
    except OSError:
        return 0


def estrai(percorso, cartella):
    """Unpack a GE-Proton tarball into a launcher's folder, all of it or nothing.

    It goes through a hidden folder first, inside the destination because a
    rename only works within one filesystem. Unpacking straight into place, a
    full disk or a window closed half way left a folder with the right name and
    half the files: listed as installed, and no game would start with it.
    """
    provvisoria = tempfile.mkdtemp(prefix=".ge-proton-", dir=cartella)
    try:
        with tarfile.open(percorso, "r:gz") as tf:
            # refuse anything that would land outside the folder
            for m in tf.getmembers():
                if m.name.startswith("/") or ".." in m.name.split("/"):
                    raise ValueError(L("archivio sospetto: %s", "suspicious archive: %s") % m.name)
            # filter="data" is the standard guard against a member
            # that walks out of the folder; it needs Python 3.12, and
            # every system we ship on has 3.13
            tf.extractall(provvisoria, filter="data")
        for nome in os.listdir(provvisoria):
            arrivo = os.path.join(cartella, nome)
            if os.path.lexists(arrivo):
                # the same release again: the old copy steps aside, and goes
                # away with the hidden folder
                os.rename(arrivo, os.path.join(provvisoria, ".prima-" + nome))
            os.rename(os.path.join(provvisoria, nome), arrivo)
    finally:
        shutil.rmtree(provvisoria, ignore_errors=True)


def scrivi_intero(percorso, testo):
    """Replace a launcher's configuration in one step, same permissions: a write
    stopped half way would cost the user their settings."""
    percorso = os.path.realpath(percorso)
    tmp = percorso + ".skillfish.tmp"
    try:
        with open(tmp, "w", encoding="utf-8", errors="surrogateescape") as f:
            f.write(testo)
        shutil.copymode(percorso, tmp)
        os.replace(tmp, percorso)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def togli_avanzi(cartelle):
    """Remove what an earlier download left when it was cut short: half a tarball
    (older versions kept it in the temporary folder), a hidden folder among the versions. Only what is
    older than an hour: another window may be at work right now."""
    limite = time.time() - 3600
    for cartella, inizio, fine in [(tempfile.gettempdir(), "ge-proton-", ".tar.gz")] + \
            [(c, ".ge-proton-", "") for c in cartelle]:
        try:
            voci = list(os.scandir(cartella))
        except OSError:
            continue
        for v in voci:
            try:
                st = v.stat(follow_symlinks=False)
                if not (v.name.startswith(inizio) and v.name.endswith(fine)) or st.st_mtime > limite \
                        or st.st_uid != os.getuid():
                    continue
                if v.is_dir(follow_symlinks=False):
                    shutil.rmtree(v.path, ignore_errors=True)
                else:
                    os.unlink(v.path)
            except OSError:
                # gone in the meantime, or not ours to touch
                continue


class Scarica(QThread):
    """Download a GE-Proton tarball and unpack it into the chosen folders."""
    lungo = L("lo scaricamento di Proton", "the Proton download")
    avanzamento = pyqtSignal(int, str)
    finito = pyqtSignal(bool, str)
    fermo = False                   # set from outside: stop at the next block

    def __init__(self, url, nome, cartelle, sha=None, parent=None):
        super().__init__(parent)
        self.url, self.nome, self.cartelle, self.sha = url, nome, cartelle, sha

    def _verifica(self, percorso):
        """Check the tarball against the .sha512sum GloriousEggroll publishes
        next to it. A release without one is installed as before; a mismatch
        is never unpacked."""
        if not self.sha:
            return
        req = urllib.request.Request(self.sha, headers={"User-Agent": "SkillFishOS-Control-Center"})
        with urllib.request.urlopen(req, timeout=30) as r:
            atteso = r.read().decode("ascii", "replace").split()[0].lower()
        h = hashlib.sha512()
        with open(percorso, "rb") as f:
            for blocco in iter(lambda: f.read(1 << 20), b""):
                h.update(blocco)
        if h.hexdigest() != atteso:
            raise ValueError(L("checksum sha512 sbagliato: lo scaricamento è corrotto",
                               "wrong sha512 checksum: the download is corrupt"))

    def run(self):
        tmp = None
        togli_avanzi(self.cartelle)
        try:
            # not in /tmp: on Debian 13 that is memory, and these are 500 MB
            os.makedirs(self.cartelle[0], exist_ok=True)
            tmp = tempfile.NamedTemporaryFile(prefix=".ge-proton-", suffix=".tar.gz", dir=self.cartelle[0], delete=False)
            req = urllib.request.Request(self.url, headers={"User-Agent": "SkillFishOS-Control-Center"})
            with urllib.request.urlopen(req, timeout=60) as r:
                tot = int(r.headers.get("Content-Length") or 0)
                letti = 0
                while True:
                    b = r.read(1 << 20)
                    if self.fermo:
                        tmp.close()
                        return
                    if not b:
                        break
                    tmp.write(b)
                    letti += len(b)
                    self.avanzamento.emit(int(letti * 100 / tot) if tot else 0, "%d MB" % (letti >> 20))
            tmp.close()
            self.avanzamento.emit(100, L("controllo il checksum", "checking the checksum"))
            self._verifica(tmp.name)
            for cartella in self.cartelle:
                os.makedirs(cartella, exist_ok=True)
                self.avanzamento.emit(100, L("estraggo in %s", "unpacking into %s") % cartella)
                estrai(tmp.name, cartella)
            self.finito.emit(True, self.nome)
        except Exception as e:
            self.finito.emit(False, str(e))
        finally:
            if tmp is not None:
                try:
                    os.unlink(tmp.name)
                except OSError:
                    # already gone, or the download never got that far
                    pass


class Pagina(PaginaBase):
    def __init__(self, finestra):
        super().__init__(finestra)
        self.intervallo_ms = 5000
        self.versioni = []
        self.bc250 = None      # asked once, when the Proton list is drawn
        self._scarica = None
        self._mesa_in_corso = False
        self._mesa_giro, self._mesa_legge = 0, False

    def chiudi(self):
        # the window is going away: long enough to drop the half tarball
        if self._scarica is not None:
            self._scarica.fermo = True
            self._scarica.wait(3000)

    def costruisci(self):
        v = self.corpo_scorrevole()
        v.addWidget(intestazione(L("Giochi", "Games"), L(
            "Il driver, lo schedulatore e Proton: quello che un gioco attraversa prima di arrivare "
            "allo schermo.", "The driver, the scheduler and Proton: what a game goes through on its "
            "way to the screen.")))

        # --- Mesa
        self.c_mesa = Scheda(L("Driver grafico", "Graphics driver"), L("La nostra Mesa apre le code compute: +4% in Cyberpunk, +12% con FSR 4. Su una BC-250 col nostro kernel è il driver di tutta la macchina, desktop compreso.",
            "Our Mesa opens the compute queues: +4% in Cyberpunk, +12% with FSR 4. On a BC-250 running our kernel it is the driver of the whole machine, desktop included."))
        self.b_mesa = Stato("", "quieto")
        self.c_mesa.testa.insertWidget(self.c_mesa.testa.count() - 1, self.b_mesa)
        self.m_steam = QCheckBox("Steam")
        self.m_heroic = QCheckBox("Heroic")
        self.m_sistema = QCheckBox(L("Tutto il sistema", "Whole system"))
        for cb in (self.m_steam, self.m_heroic):
            cb.clicked.connect(self._mesa_lanciatore)
        self.m_sistema.clicked.connect(self._mesa_sistema)
        self.c_mesa.aggiungi(self.m_steam)
        self.c_mesa.aggiungi(self.m_heroic)
        self.c_mesa.aggiungi(self.m_sistema)
        self.r_mesa_ver = self.c_mesa.riga(L("Pacchetto", "Package"))
        self.r_mesa_kernel = self.c_mesa.riga("Kernel")
        self.e_mesa = QLabel("")
        self.e_mesa.setObjectName("quieto")
        self.e_mesa.setWordWrap(True)
        self.c_mesa.aggiungi(self.e_mesa)

        # --- scheduler
        self.c_scx = Scheda(L("Schedulatore", "Scheduler"), L("scx_bpfland solo mentre gira un gioco (lo alza GameMode): in Cyberpunk i minimi (1%) salgono da 64 a 74 fps, la media non cambia. Espulso due volte dal kernel, si ferma finché non azzeri.",
            "scx_bpfland only while a game runs (GameMode raises it): in Cyberpunk the 1% lows rise from 64 to 74 fps, the average does not change. Ejected twice by the kernel, it stops until you reset."))
        self.b_scx = Stato("", "quieto")
        self.c_scx.testa.insertWidget(self.c_scx.testa.count() - 1, self.b_scx)
        self.s_armato = QCheckBox(L("Nei giochi", "While gaming"))
        self.s_armato.clicked.connect(self._scx_set)
        self.c_scx.aggiungi(self.s_armato)
        self.r_scx_nome = self.c_scx.riga(L("Adesso", "Now"))
        self.r_scx_esp = self.c_scx.riga(L("Espulso dal kernel", "Ejected by the kernel"))
        self.c_scx.bottoni((L("Azzera contatore", "Reset counter"), self._scx_azzera, False))

        # --- FSR 4
        self.c_fsr = Scheda("FSR 4", L("Via OptiScaler sul percorso DLSS: GE-Proton 11 lo scarica da solo e il gioco va messo su DLSS. Serve amdxcffx64.dll dal driver AMD.",
            "Through OptiScaler on the DLSS path: GE-Proton 11 downloads it and the game must be set to DLSS. Needs amdxcffx64.dll from the AMD driver."))
        self.f_steam = QCheckBox("Steam")
        self.f_heroic = QCheckBox("Heroic")
        for cb in (self.f_steam, self.f_heroic):
            cb.clicked.connect(self._fsr4)
        self.c_fsr.aggiungi(self.f_steam)
        self.c_fsr.aggiungi(self.f_heroic)
        nota = QLabel(L(
            "XeSS, dove un gioco ce l'ha di suo (Cyberpunk sì), qui costa quanto FSR 3: 97,7 "
            "contro 97,8 fps a 1080p Bilanciato. La community lo vede avanti solo col ray tracing.",
            "XeSS, where a game has it built in (Cyberpunk does), costs the same as FSR 3 here: "
            "97.7 against 97.8 fps at 1080p Balanced. The community sees it ahead only with ray tracing."))
        nota.setWordWrap(True)
        nota.setStyleSheet("color:%s;font-size:11px;" % style.TESTO_2)
        self.c_fsr.aggiungi(nota)
        self.c_fsr.bottoni((L("Guida", "Guide"), lambda: sh("xdg-open https://github.com/MTSistemi/SkillFishOS/wiki &", 5), False))
        v.addWidget(griglia_schede(self.c_mesa, self.c_scx, self.c_fsr, colonne=3))

        # --- Proton
        self.c_proton = Scheda("Proton", L("Le GE-Proton 11 di GloriousEggroll: Installa scarica 500 MB per Steam e Heroic, Predefinita la sceglie. Steam va chiuso.",
            "GloriousEggroll's GE-Proton 11: Install downloads 500 MB for Steam and Heroic, Default picks it. Steam must be closed."))
        self.lista = QListWidget()
        self.lista.setMinimumHeight(200)
        self.c_proton.aggiungi(self.lista, 1)
        r = QHBoxLayout()
        self.p_steam = QCheckBox("Steam")
        self.p_steam.setChecked(os.path.isdir(os.path.dirname(STEAM_TOOLS)))
        self.p_heroic = QCheckBox("Heroic")
        self.p_heroic.setChecked(os.path.isdir(os.path.dirname(HEROIC_TOOLS)))
        r.addWidget(QLabel(L("Per:", "For:")))
        r.addWidget(self.p_steam)
        r.addWidget(self.p_heroic)
        r.addStretch(1)
        self.c_proton.aggiungi(r)
        self.barra = QProgressBar()
        self.barra.hide()
        self.c_proton.aggiungi(self.barra)
        self.e_proton = QLabel("")
        self.e_proton.setObjectName("quieto")
        self.e_proton.setWordWrap(True)
        self.c_proton.aggiungi(self.e_proton)
        self.b_installa, self.b_correggi, self.b_rimuovi, self.b_def_steam, self.b_def_heroic = self.c_proton.bottoni(
            (L("Installa", "Install"), self._installa, True),
            (L("Correggi Direct3D 12", "Fix Direct3D 12"), self._correggi, False),
            (L("Rimuovi", "Remove"), self._rimuovi, False),
            (L("Predefinita in Steam", "Default in Steam"), lambda: self._default("steam"), False),
            (L("Predefinita in Heroic", "Default in Heroic"), lambda: self._default("heroic"), False))
        v.addWidget(self.c_proton)

        # --- frame generation (FreeFG)
        self.c_ffg = Scheda(L("Frame generation", "Frame generation"), L(
            "FreeFG (daniel-h-0, licenza MIT) aggiunge al gioco la frame generation XeSS di Intel, con shader "
            "più veloci scritti per la BC-250, e FSR 4. In Cyberpunk a 1080p: circa 130 fps mostrati contro 90. "
            "Sono fotogrammi generati: il gioco resta sui suoi ~65 fps reali e la latenza sale un po'. Si installa "
            "gioco per gioco, con il lanciatore chiuso; in quel gioco l'FSR 4 di GE-Proton si spegne, perché "
            "FreeFG porta il suo. Nel gioco si sceglie DLSS, FSR o XeSS e si lascia spenta la sua frame generation.",
            "FreeFG (daniel-h-0, MIT licence) adds Intel's XeSS frame generation to a game, with faster shaders "
            "written for the BC-250, and FSR 4. In Cyberpunk at 1080p: about 130 fps shown against 90. They are "
            "generated frames: the game stays at its ~65 real fps and latency goes up a little. It is installed "
            "game by game, with the launcher closed; in that game GE-Proton's FSR 4 is turned off, because "
            "FreeFG brings its own. In the game, pick DLSS, FSR or XeSS and leave its own frame generation off."))
        self.b_ffg = Stato("", "quieto")
        self.c_ffg.testa.insertWidget(self.c_ffg.testa.count() - 1, self.b_ffg)
        self.ffg_lista = QListWidget()
        self.ffg_lista.setMinimumHeight(160)
        self.c_ffg.aggiungi(self.ffg_lista, 1)
        self.e_ffg = QLabel("")
        self.e_ffg.setObjectName("quieto")
        self.e_ffg.setWordWrap(True)
        self.c_ffg.aggiungi(self.e_ffg)
        self.b_ffg_scarica, self.b_ffg_installa, self.b_ffg_togli, self.b_ffg_elenco = self.c_ffg.bottoni(
            (L("Scarica FreeFG", "Download FreeFG"), self._ffg_scarica, False),
            (L("Installa nel gioco", "Install in the game"), self._ffg_installa, True),
            (L("Togli dal gioco", "Remove from the game"), self._ffg_togli, False),
            (L("Aggiorna elenco", "Refresh list"), self._ffg_elenca, False))
        self._ffg_occupato = False
        self._ffg_scaricato = False
        v.addWidget(self.c_ffg)
        v.addStretch(1)
        self._proton_elenca()
        in_sfondo(self._scarica_elenco, self._elenco_pronto, self)
        self._ffg_stato()

    # ---- FreeFG ------------------------------------------------------------------
    def _ffg_bottoni(self):
        for b in (self.b_ffg_installa, self.b_ffg_togli, self.b_ffg_elenco):
            b.setEnabled(self._ffg_scaricato and not self._ffg_occupato)
        self.b_ffg_scarica.setEnabled(not self._ffg_scaricato and not self._ffg_occupato)

    def _ffg_stato(self):
        st = freefg("stato", timeout=20)
        self._ffg_scaricato = bool(st.get("scaricato"))
        self.b_ffg.setText(("FreeFG " + st.get("versione", "?")) if self._ffg_scaricato else L("non scaricato", "not downloaded"))
        self.b_ffg.tono("bene" if self._ffg_scaricato else "quieto")
        self._ffg_bottoni()
        if self._ffg_scaricato:
            self._ffg_elenca()
        else:
            self.ffg_lista.clear()
            self.e_ffg.setText(L("Scarica FreeFG %s (11 MB) per vedere quali giochi lo accettano.",
                                 "Download FreeFG %s (11 MB) to see which games take it.") % st.get("versione", "?"))

    def _ffg_lavora(self, testo, fn, poi):
        self._ffg_occupato = True
        self._ffg_bottoni()
        self.e_ffg.setText(testo)

        def fine(r):
            self._ffg_occupato = False
            poi(r)
            self._ffg_bottoni()
        in_sfondo(fn, fine, self)

    def _ffg_scarica(self):
        def poi(r):
            if r.get("ok"):
                self._ffg_stato()
            else:
                self.e_ffg.setText(L("Non riuscito: %s", "Failed: %s") % (r.get("errore") or r.get("err") or "?"))
        self._ffg_lavora(L("Scarico FreeFG e controllo lo sha256…", "Downloading FreeFG and checking its sha256…"),
                         lambda: freefg("scarica", timeout=600), poi)

    def _ffg_elenca(self):
        self._ffg_lavora(L("Cerco i giochi di Steam e Heroic…", "Looking for Steam and Heroic games…"),
                         lambda: freefg("giochi", timeout=300), self._ffg_elenco_pronto)

    def _ffg_elenco_pronto(self, r):
        self.ffg_lista.clear()
        if not r.get("ok"):
            self.e_ffg.setText(L("Non riuscito: %s", "Failed: %s") % (r.get("errore") or r.get("err") or "?"))
            return
        colore = __import__("PyQt6.QtGui", fromlist=["QColor"]).QColor
        giochi = r.get("giochi") or []
        for g in giochi:
            if g.get("dentro"):
                stato = L("attivo", "active")
            elif g.get("blocca"):
                stato = L("non adatto", "not suitable")
            else:
                stato = L("adatto", "suitable")
            it = QListWidgetItem("%s   ·   %s   ·   %s   ·   %s" % (g.get("nome") or "?", (g.get("store") or "").capitalize(),
                                                               stato, g.get("breve") or ""))
            it.setData(32, g)
            it.setToolTip(g.get("verdetto") or "")
            if g.get("dentro"):
                it.setForeground(colore(style.VERDE))
            elif g.get("blocca"):
                it.setForeground(colore(style.TESTO_2))
            self.ffg_lista.addItem(it)
        if not giochi:
            self.ffg_lista.addItem(L("nessun gioco trovato", "no game found"))
        self.e_ffg.setText(L("%d giochi, %d con FreeFG.", "%d games, %d with FreeFG.") % (
            len(giochi), sum(1 for g in giochi if g.get("dentro"))))

    def _ffg_scelto(self):
        it = self.ffg_lista.currentItem()
        g = it.data(32) if it else None
        if not isinstance(g, dict) or not g.get("exe"):
            self.toast(L("Scegli un gioco dell'elenco.", "Pick a game from the list."))
            return None
        return g

    def _ffg_installa(self):
        g = self._ffg_scelto()
        if not g:
            return
        if g.get("dentro"):
            self.toast(L("FreeFG è già in questo gioco.", "FreeFG is already in this game."))
            return
        if g.get("blocca"):
            QMessageBox.information(self, "FreeFG", g.get("verdetto") or "")
            return
        if QMessageBox.question(self, L("Installare FreeFG?", "Install FreeFG?"), L(
                "FreeFG entra in %s: frame generation XeSS e FSR 4. La prima volta scarica il runtime di Intel e "
                "l'FSR 4 per la BC-250 (circa 60 MB). In questo gioco l'FSR 4 di GE-Proton si spegne. Steam e "
                "Heroic devono essere chiusi. Procedere?",
                "FreeFG goes into %s: XeSS frame generation and FSR 4. The first time it downloads Intel's runtime "
                "and the BC-250 FSR 4 (about 60 MB). In this game GE-Proton's FSR 4 is turned off. Steam and "
                "Heroic must be closed. Go ahead?") % g.get("nome")) != QMessageBox.StandardButton.Yes:
            return
        self._ffg_lavora(L("Installo FreeFG in %s…", "Installing FreeFG in %s…") % g.get("nome"),
                         lambda: freefg("installa", g["exe"]), self._ffg_fatto)

    def _ffg_togli(self):
        g = self._ffg_scelto()
        if not g:
            return
        if not g.get("dentro"):
            self.toast(L("FreeFG non è in questo gioco.", "FreeFG is not in this game."))
            return
        self._ffg_lavora(L("Tolgo FreeFG da %s…", "Removing FreeFG from %s…") % g.get("nome"),
                         lambda: freefg("togli", g["exe"]), self._ffg_fatto)

    def _ffg_fatto(self, r):
        if r.get("ok"):
            self._ffg_elenca()
        else:
            self.e_ffg.setText(L("Non riuscito: %s", "Failed: %s") % (r.get("errore") or "?")[-500:])

    # ---- Mesa ---------------------------------------------------------------------
    def aggiorna(self, di_nuovo=False):
        """The state of Mesa is read off the window: it asks for the libraries of the
        driver one by one, and with a game running that takes seconds. `di_nuovo` after
        a click, when what is being read is already old."""
        if di_nuovo or not self._mesa_legge:
            self._mesa_giro += 1
            self._mesa_legge = True
            in_sfondo(lambda n=self._mesa_giro: (n, self._mesa_leggi()), self._mesa_letta, self)
        for cb, app in ((self.f_steam, STEAM_APP), (self.f_heroic, HEROIC_APP)):
            cb.blockSignals(True)
            cb.setChecked(_fsr4_stato(app))
            cb.blockSignals(False)
        self._scx_aggiorna()

    def _mesa_leggi(self):
        if _mesa_modulo() is None:
            return None
        # never through the helper: it answers one command at a time, and a
        # snapshot or a kernel being removed would keep us waiting
        return dict(self._mesa_sistema_senza_root(),
                    lanciatori={a: bool(_mesa_stato(a)) for a in (STEAM_APP, HEROIC_APP)})

    def _mesa_letta(self, r):
        giro, st = r
        if giro != self._mesa_giro:
            return                  # a click came after it
        self._mesa_legge = False
        if st is None:
            self.b_mesa.setText(L("non installata", "not installed"))
            self.b_mesa.tono("quieto")
            for cb in (self.m_steam, self.m_heroic, self.m_sistema):
                cb.setEnabled(False)
        else:
            for cb, app in ((self.m_steam, STEAM_APP), (self.m_heroic, HEROIC_APP)):
                cb.blockSignals(True)
                cb.setChecked(st["lanciatori"][app])
                cb.blockSignals(False)
            self.m_sistema.blockSignals(True)
            if not self._mesa_in_corso:
                self.m_sistema.setChecked(bool(st.get("attivo")))
            self.m_sistema.blockSignals(False)
            # With the system half on, the launchers get the driver from there
            # and the two boxes have nothing left to decide: they are shown
            # ticked and locked, rather than pretending to be a choice.
            sistema_on = bool(st.get("attivo"))
            for cb in (self.m_steam, self.m_heroic):
                # what is refused cannot be ticked, what is on can always go off
                cb.setEnabled(not sistema_on and (cb.isChecked() or not st.get("motivo")))
            # what the last click said stays: this comes a moment after it
            if sistema_on and not self._mesa_in_corso and not self.e_mesa.text():
                self.e_mesa.setText(L("Con il driver di sistema acceso, i lanciatori lo prendono da lì.",
                                      "With the system driver on, the launchers take it from there."))
            self.r_mesa_ver.setText(st.get("versione") or "?")
            self.r_mesa_kernel.setText(os.uname().release)
            self.r_mesa_kernel.setStyleSheet("font-weight:600;color:%s;" % (style.VERDE if st.get("kernel_nostro") else style.ARANCIO))
            dove = [n for n, on in (("Steam", self.m_steam.isChecked()), ("Heroic", self.m_heroic.isChecked()), (L("sistema", "system"), self.m_sistema.isChecked())) if on]
            self.b_mesa.setText(L("nostra: %s", "ours: %s") % ", ".join(dove) if dove else L("di serie", "stock"))
            self.b_mesa.tono("bene" if dove else "quieto")

    def _mesa_sistema_senza_root(self):
        """What can be known without the helper: reading the state needs no root."""
        rc, out, _ = sh("%s json 2>/dev/null" % MESA_CLI, 15)
        try:
            return json.loads(out)
        except ValueError:
            return {"attivo": False, "kernel_nostro": "skillfishos" in os.uname().release,
                    "versione": sh("dpkg-query -W -f='${Version}' skillfish-mesa-gfx1013 2>/dev/null", 5)[1]}

    def _mesa_lanciatore(self):
        m = _mesa_modulo()
        if m is None:
            return
        said = L("Vale dal prossimo avvio del lanciatore.", "Takes effect the next time the launcher starts.")
        for cb, app in ((self.m_steam, STEAM_APP), (self.m_heroic, HEROIC_APP)):
            if cb is not self.sender():
                continue            # the other one may have been set by hand
            try:
                (m.accendi if cb.isChecked() else m.spegni)(app)
            except Exception as e:
                said = str(e)
        self.e_mesa.setText(said)
        self.aggiorna(True)

    def _mesa_sistema(self, on):
        if on and QMessageBox.question(self, L("Driver di sistema", "System driver"), L(
                "Da adesso TUTTO quello che disegna passa dalla nostra Mesa, desktop compreso: "
                "Vulkan e OpenGL. Il 32 bit resta al driver di serie. Procedere?",
                "From now on EVERYTHING that draws goes through our Mesa, desktop included: "
                "Vulkan and OpenGL. 32-bit stays on the stock driver. Proceed?")) != QMessageBox.StandardButton.Yes:
            self.m_sistema.setChecked(False)
            return
        # it diverts the driver files of the whole system: up to a minute or two
        self._mesa_in_corso = True
        self.m_sistema.setEnabled(False)
        self.e_mesa.setText(L("Cambio il driver di sistema…", "Changing the system driver…"))
        in_sfondo(lambda: self.demone.cmd(cmd="mesa-sistema-set", on=bool(on)), self._mesa_sistema_fatto, self)

    def _mesa_sistema_fatto(self, r):
        self._mesa_in_corso = False
        self.m_sistema.setEnabled(True)
        self.aggiorna(True)         # puts the box back to what the system really runs
        if r.get("ok"):
            self.e_mesa.setText(L("Vale per i programmi avviati da adesso.", "Applies to programs started from now on."))
        else:
            self.e_mesa.setText("")
            self.toast(r.get("err", "?"), 8)

    # ---- scheduler --------------------------------------------------------------
    def _scx_aggiorna(self):
        st = self._scx_senza_root()
        self.s_armato.blockSignals(True)
        self.s_armato.setChecked(bool(st.get("abilitato")))
        self.s_armato.setEnabled(bool(st.get("kernel")) and bool(st.get("installato")))
        self.s_armato.blockSignals(False)
        if not st.get("kernel"):
            self.b_scx.setText(L("kernel senza sched_ext", "kernel without sched_ext"))
            self.b_scx.tono("quieto")
        elif not st.get("installato"):
            self.b_scx.setText(L("skillfish-scx non installato", "skillfish-scx not installed"))
            self.b_scx.tono("quieto")
        elif st.get("caricato"):
            self.b_scx.setText(L("caricato adesso", "loaded now"))
            self.b_scx.tono("bene")
        else:
            self.b_scx.setText(L("armato", "armed") if st.get("abilitato") else L("spento", "off"))
            self.b_scx.tono("ottone" if st.get("abilitato") else "quieto")
        self.r_scx_nome.setText(st.get("nome") or L("di serie", "stock"))
        self.r_scx_esp.setText("%d / 2" % int(st.get("espulsioni", 0)))

    def _scx_senza_root(self):
        rc, en, _ = sh("systemctl is-enabled skillfish-scx.path 2>/dev/null", 5)
        conta = ""
        try:
            with open("/var/lib/skillfish/scx-espulsioni") as f:
                conta = f.read().strip()
        except OSError:
            # counter file missing (kernel without sched_ext): keep the "" above
            pass
        ops = ""
        try:
            with open("/sys/kernel/sched_ext/root/ops") as f:
                ops = f.read().strip()
        except OSError:
            # nothing loaded, or no sched_ext support: keep the "" above
            pass
        stato = ""
        try:
            with open("/sys/kernel/sched_ext/state") as f:
                stato = f.read().strip()
        except OSError:
            # no sched_ext support: keep the "" above
            pass
        return {"kernel": os.path.isdir("/sys/kernel/sched_ext"), "installato": os.path.exists("/usr/lib/skillfish-scx/scx_bpfland"),
                "abilitato": en == "enabled", "caricato": stato == "enabled", "nome": ops,
                "espulsioni": int(conta) if conta.isdigit() else 0}

    def _scx_set(self, on):
        r = self.demone.cmd(cmd="scx-set", on=bool(on))
        if not r.get("ok"):
            self.toast(r.get("err", "?"))
        self._scx_aggiorna()

    def _scx_azzera(self):
        r = self.demone.cmd(cmd="scx-azzera")
        self.toast(L("contatore azzerato", "counter reset") if r.get("ok") else r.get("err", "?"))
        self._scx_aggiorna()

    # ---- FSR 4 -----------------------------------------------------------------------
    def _fsr4(self):
        for cb, app in ((self.f_steam, STEAM_APP), (self.f_heroic, HEROIC_APP)):
            if cb is not self.sender():
                continue            # the other one may have been set by hand
            try:
                _fsr4_set(app, cb.isChecked())
            except Exception as e:
                # said once and alone: the line below used to cover it at once
                self.toast(L("Non riuscito per %s: %s", "Failed for %s: %s") % (cb.text(), e), 8)
                cb.setChecked(_fsr4_stato(app))
                return
        self.toast(L("Vale dal prossimo avvio del lanciatore. Nel gioco scegli DLSS.",
                     "Takes effect the next time the launcher starts. In the game pick DLSS."), 6)

    # ---- Proton ----------------------------------------------------------------------
    def _scarica_elenco(self):
        try:
            req = urllib.request.Request(GE_API, headers={"User-Agent": "SkillFishOS-Control-Center"})
            with urllib.request.urlopen(req, timeout=20) as r:
                dati = json.load(r)
            out = []
            for rel in dati:
                nome = rel.get("tag_name", "")
                assets = rel.get("assets", [])
                asset = next((a for a in assets if a["name"].endswith(".tar.gz") and "aarch64" not in a["name"]), None)
                somma = next((a for a in assets if a["name"].endswith(".sha512sum") and "aarch64" not in a["name"]), None)
                if asset and nome:
                    out.append({"nome": nome, "url": asset["browser_download_url"], "mb": asset["size"] >> 20,
                                "sha": somma["browser_download_url"] if somma else None,
                                "data": (rel.get("published_at") or "")[:10]})
            return {"ok": True, "versioni": out}
        except Exception as e:
            return {"ok": False, "err": str(e)}

    def _elenco_pronto(self, r):
        if r.get("ok"):
            self.versioni = r["versioni"]
        else:
            self.e_proton.setText(L("Elenco da GitHub non disponibile: %s", "GitHub list unavailable: %s") % r.get("err", "?"))
        self._proton_elenca()

    def _proton_elenca(self):
        if self.bc250 is None:
            self.bc250 = e_bc250()
        inst = proton_installati()
        ds, dh = steam_default(), heroic_default()
        scelto = self.lista.currentItem().data(32) if self.lista.currentItem() else None
        self.lista.clear()
        nomi = [v["nome"] for v in self.versioni]
        # what is only on this disk comes first, a corrected copy too: at the end of
        # the list of GitHub nobody saw it. A folder of a listed release is on its row.
        nomi = [n for n in dict.fromkeys(inst["steam"] + inst["heroic"])
                if not any(cartella_di(r, [n]) for r in nomi)] + nomi
        for n in nomi:
            dove = []
            cs, ch = cartella_di(n, inst["steam"]), cartella_di(n, inst["heroic"])
            if cs:
                dove.append("Steam" + (" ★" if ds in (cs, nome_interno(STEAM_TOOLS, cs)) else ""))
            if ch:
                dove.append("Heroic" + (" ★" if ch == dh else ""))
            v = next((x for x in self.versioni if x["nome"] == n), None)
            testo = n
            if v:
                testo += "   ·   %s   ·   %d MB" % (v["data"], v["mb"])
            testo += ("   ·   " + L("installata in ", "installed in ") + ", ".join(dove)) if dove else ("   ·   " + L("non installata", "not installed"))
            if self.bc250 and d3d12_dubbia(n):
                testo += "   ·   " + L("Direct3D 12 può dare disturbi sulla BC-250", "Direct3D 12 may glitch on the BC-250")
            elif n.endswith("-SkillFish"):
                testo += "   ·   " + L("Direct3D 12 corretto da SkillFishOS", "Direct3D 12 fixed by SkillFishOS")
            it = QListWidgetItem(testo)
            it.setData(32, n)
            if dove:
                it.setForeground(__import__("PyQt6.QtGui", fromlist=["QColor"]).QColor(style.VERDE))
            self.lista.addItem(it)
            if n == scelto:
                self.lista.setCurrentItem(it)
        if not self.lista.count():
            self.lista.addItem(L("nessuna versione trovata", "no version found"))
        self.r_default = (ds, dh)

    def _scelta(self):
        it = self.lista.currentItem()
        return it.data(32) if it else None

    def _cartelle_scelte(self):
        out = []
        if self.p_steam.isChecked():
            out.append(STEAM_TOOLS)
        if self.p_heroic.isChecked():
            out.append(HEROIC_TOOLS)
        return out

    def _installa(self):
        n = self._scelta()
        v = next((x for x in self.versioni if x["nome"] == n), None)
        if not v:
            self.toast(L("Scegli una versione dell'elenco di GitHub.", "Pick a version from the GitHub list."))
            return
        cartelle = self._cartelle_scelte()
        if not cartelle:
            self.toast(L("Scegli almeno un lanciatore.", "Pick at least one launcher."))
            return
        if self._scarica is not None:
            return
        self.b_installa.setEnabled(False)
        self.barra.setValue(0)
        self.barra.show()
        self.e_proton.setText(L("Scarico %s (%d MB)…", "Downloading %s (%d MB)…") % (n, v["mb"]))
        self._scarica = Scarica(v["url"], n, cartelle, v.get("sha"), self)
        self._scarica.avanzamento.connect(self._avanza)
        self._scarica.finito.connect(self._scaricato)
        self._scarica.start()

    def _avanza(self, pct, testo):
        self.barra.setValue(pct)
        self.e_proton.setText(testo)

    def _scaricato(self, ok, msg):
        self._scarica = None
        self.b_installa.setEnabled(True)
        self.barra.hide()
        self.e_proton.setText(L("Installata %s.", "Installed %s.") % msg if ok else L("Non riuscito: %s", "Failed: %s") % msg)
        self._proton_elenca()

    def _correggi(self):
        """A copy next to the chosen release, with our d3d12core.dll in it."""
        n = self._scelta()
        inst = proton_installati()
        c = n and cartella_di(n, inst["steam"] + inst["heroic"])
        if not c:
            self.toast(L("Prima scegli una versione installata.", "Pick an installed version first."))
            return
        self.b_correggi.setEnabled(False)
        self.e_proton.setText(L("Preparo la copia corretta…", "Making the corrected copy…"))

        def lavoro():
            if c not in protonfix("stato").get("correggibili", []):
                return {"ok": False, "errore": L("per questa versione non serve, oppure la copia corretta c'è già",
                                                 "this version does not need it, or its corrected copy is already there")}
            return protonfix("correggi", c)

        in_sfondo(lavoro, self._corretta, self)

    def _corretta(self, r):
        self.b_correggi.setEnabled(True)
        self.e_proton.setText(L("%s è pronta: l'originale resta com'era.", "%s is ready: the original stays as it was.") % r["nome"]
                              if r.get("ok") else L("Non riuscito: %s", "Failed: %s") % (r.get("errore") or r.get("err") or "?"))
        self._proton_elenca()
        # the copy is at the bottom of a long list: bring it up, ready for "Default in …"
        for i in range(self.lista.count()):
            if r.get("ok") and self.lista.item(i).data(32) == r["nome"]:
                self.lista.setCurrentRow(i)

    def _rimuovi(self):
        n = self._scelta()
        if not n:
            return
        inst = proton_installati()
        dove = [(STEAM_TOOLS, "Steam", cartella_di(n, inst["steam"])),
                (HEROIC_TOOLS, "Heroic", cartella_di(n, inst["heroic"]))]
        dove = [x for x in dove if x[2]]
        if not dove:
            self.toast(L("Non è installata.", "It is not installed."))
            return
        ds, dh = self.r_default = steam_default(), heroic_default()
        usata = [chi for cartella, chi, c in dove
                 if (chi == "Steam" and ds in (c, nome_interno(cartella, c))) or (chi == "Heroic" and dh == c)]
        if usata:
            # with the default gone every game that uses it stops starting, and
            # the launchers do not say why
            self.toast(L("È la predefinita di %s: prima scegline un'altra.",
                         "It is the default of %s: choose another one first.") % ", ".join(usata), 7)
            return
        domanda = L("Tolgo %s da %s?", "Remove %s from %s?") % (n, ", ".join(d for _, d, _ in dove))
        quanti = sum(giochi_con(chi, cartella, c) for cartella, chi, c in dove)
        if quanti:
            domanda += "\n\n" + L("Giochi impostati su questa versione: %d. Non partiranno finché non ne scegli un'altra.",
                                  "Games set to this version: %d. They will not start until you pick another one.") % quanti
        if QMessageBox.question(self, L("Rimuovere?", "Remove?"), domanda) != QMessageBox.StandardButton.Yes:
            return
        for cartella, _, sotto in dove:
            shutil.rmtree(os.path.join(cartella, sotto), ignore_errors=True)
        self._proton_elenca()

    def _default(self, dove):
        n = self._scelta()
        if not n:
            return
        inst = proton_installati()
        c = cartella_di(n, inst[dove])
        if not c:
            self.toast(L("Prima installala in %s.", "Install it in %s first.") % dove.capitalize())
            return
        n = c                       # the folder is what Heroic and Steam know
        if dove == "heroic":
            if steamconf.launcher_open("heroic"):
                self.toast(L("Chiudi Heroic prima: finché è aperto la scelta si perde.", "Close Heroic first: while it is open the choice is lost."), 7)
                return
            try:
                with open(HEROIC_CONFIG, encoding="utf-8") as f:
                    d = json.load(f)
                d.setdefault("defaultSettings", {})["wineVersion"] = {
                    "bin": os.path.join(HEROIC_TOOLS, n, "proton"), "name": n, "type": "proton"}
                scrivi_intero(HEROIC_CONFIG, json.dumps(d, indent=2, ensure_ascii=False))
                self.e_proton.setText(L("%s è la predefinita di Heroic.", "%s is Heroic's default.") % n)
            except Exception as e:
                self.toast(str(e))
        else:
            if steamconf.launcher_open("steam"):
                self.toast(L("Chiudi Steam prima: riscrive la configurazione all'uscita.", "Close Steam first: it rewrites its configuration on exit."), 7)
                return
            if not self._steam_default(nome_interno(STEAM_TOOLS, n)):
                self.toast(L("Non sono riuscito a scrivere config.vdf.", "Could not write config.vdf."))
            else:
                self.e_proton.setText(L("%s è la predefinita di Steam.", "%s is Steam's default.") % n)
        self._proton_elenca()

    def _steam_default(self, n):
        """Write CompatToolMapping "0" in config.vdf: the global default tool."""
        try:
            # a byte that is not UTF-8 goes back as it came
            with open(STEAM_CONFIG, encoding="utf-8", errors="surrogateescape") as f:
                t = steamconf.with_default(f.read(), n)
        except OSError:
            return False
        if t is None:
            return False
        shutil.copy2(STEAM_CONFIG, STEAM_CONFIG + ".skillfish.bak")
        scrivi_intero(STEAM_CONFIG, t)
        return True

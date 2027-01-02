# -*- coding: utf-8 -*-
"""Status: what the machine is doing right now, on one screen, nothing to set.

Four cards with one big number each (GPU, CPU, compute units, fan), then the
system card (kernel, governor, Mesa, scheduler) and the card that says whether
the last boot was clean. Everything here is read from files anyone can read:
opening this page never asks for a password.
"""
import json
import os
import re
import shlex
import subprocess
import time

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QIcon, QImageReader, QPixmap
from PyQt6.QtWidgets import (QHBoxLayout, QLabel, QMessageBox, QPushButton, QSizePolicy, QToolButton,
                             QVBoxLayout, QWidget)

from .. import style
from ..common import (CMD_TEMA, CU_STATO, FREEZE_FLAG, FREEZE_LOG, GOV_CONF, IMPOSTAZIONI, L,
                      battito, giri_ventola, governor_badge, governor_state, gradi_cpu, hwmon_valore,
                      leggi_json, leggi_testo, scrivi_json, sh,
                      temi_installati, theme_picture, ventola_viva, versione_pacchetto)
from ..helper import in_sfondo
from ..report import ReportWindow
from ..window import PaginaBase
from ..style import Anello, Numerone, Scheda, Stato, griglia_schede, intestazione

try:
    import health
except ImportError:
    # it comes with skillfish-base, which may be older than this window
    health = None

try:
    import next_release
except ImportError:
    next_release = None

CHECK_EVERY = 60            # seconds between two looks at what is out of place


def cpu_media_mhz():
    fs = [float(x) for x in re.findall(r'cpu MHz\s*:\s*([\d.]+)', leggi_testo("/proc/cpuinfo"))]
    return (sum(fs) / len(fs), len(fs)) if fs else (None, 0)


def scheduler_di_serie():
    """BORE in our kernel, unless it was turned off; EEVDF in the one of Debian."""
    return "BORE" if leggi_testo("/proc/sys/kernel/sched_bore").strip() == "1" else "EEVDF"


def os_release():
    d = {}
    for riga in leggi_testo("/etc/os-release").splitlines():
        if "=" in riga:
            k, v = riga.split("=", 1)
            d[k] = v.strip().strip('"')
    return d


class Pagina(PaginaBase):
    def __init__(self, finestra):
        super().__init__(finestra)
        self.intervallo_ms = 1500
        self._mesa_sistema = None
        self._mesa_giochi = None
        self._stat = None
        self._checked = None        # when, and what was found
        self._found = []

    def costruisci(self):
        v = self.corpo_scorrevole()
        v.addWidget(intestazione(L("Stato", "Status"), L(
            "Cosa sta facendo la macchina adesso. Qui non si imposta niente: si guarda.",
            "What the machine is doing right now. Nothing is set here: you look.")))

        # --- what is out of place, only when something is
        self.c_health = Scheda(L("Da sistemare", "Needs attention"))
        self.c_health.hide()
        self.in_health = None
        v.addWidget(self.c_health)

        # --- a release that apt cannot bring: another Debian underneath
        release = next_release.offered() if next_release else None
        if release:
            self.c_next = Scheda(L("SkillFishOS {} è pronta", "SkillFishOS {} is ready").format(release["version"]))
            e = QLabel(L("Poggia su Debian {}, quindi non arriva con i soliti aggiornamenti. Si mette al posto di questa tenendo utenti, file, giochi, programmi e impostazioni, e questa resta nel menu d'avvio finché vuoi.",
                         "It stands on Debian {}, so it does not come with the usual updates. It takes the place of this one and keeps users, files, games, programs and settings; this one stays in the boot menu as long as you like.").format(release["debian"]))
            e.setWordWrap(True)
            self.c_next.aggiungi(e)
            self.c_next.bottoni((L("Passa alla versione nuova", "Move to the new release"), lambda: self._lancia("skillfish-install", "--next"), True))
            v.addWidget(self.c_next)

        # --- the first thing to do on a new board, until it is done or refused
        self.c_consiglio = Scheda(L("La GPU può andare più veloce", "The GPU can go faster"))
        e = QLabel(L("Il governor della GPU è spento, quindi la GPU resta alla frequenza del driver. Accendilo nel Tuner con l'interruttore Governor: usa la nostra curva, fino a 2100 MHz, e abbassa la frequenza quando la scheda scalda.",
                     "The GPU governor is off, so the GPU stays at the clock of the driver. Turn it on in the Tuner with the Governor switch: it uses our curve, up to 2100 MHz, and lowers the clock when the board gets hot."))
        e.setWordWrap(True)
        self.c_consiglio.aggiungi(e)
        self.c_consiglio.bottoni((L("Vai al Tuner", "Open the Tuner"), lambda: self.finestra.mostra("tuner"), True),
                                 (L("Lascialo spento", "Leave it off"), self._niente_consiglio, False))
        self._consiglio_no = bool((leggi_json(IMPOSTAZIONI, {}) or {}).get("governor_hint_off"))
        self.c_consiglio.setVisible(self._serve_consiglio())
        v.addWidget(self.c_consiglio)

        # --- the four numbers
        self.c_gpu = Scheda("GPU", L("Frequenza forzata dal governor e tetto: sotto carico sale al tetto, che scende se la scheda scalda o tira troppo.",
            "Clock forced by the governor and its ceiling: under load it jumps to the ceiling, which drops when the board gets hot or draws too much."))
        self.n_gpu = Numerone(L("Frequenza", "Clock"), "MHz")
        self.a_gpu = self._con_anello(self.c_gpu, self.n_gpu, style.COL_MHZ, L("Carico della GPU", "GPU load"))
        self.r_tetto = self._riga_bc250(self.c_gpu, L("Tetto", "Ceiling"))
        self.r_gpu_mv = self.c_gpu.riga(L("Tensione", "Voltage"))
        self.r_gpu_c = self.c_gpu.riga(L("Temperatura", "Temperature"))
        # on the BC-250 the sensor reads the whole chip, CPU included
        self.r_gpu_w = self.c_gpu.riga(L("Watt dell'APU", "APU watts") if self.finestra.bc250 else "Watt")
        self.r_gpu_carico = self.c_gpu.riga(L("Carico", "Load"))
        self.b_gov = Stato("", "quieto")
        if self.finestra.bc250:
            self.c_gpu.testa.insertWidget(self.c_gpu.testa.count() - 1, self.b_gov)

        self.c_cpu = Scheda("CPU")
        self.n_cpu = Numerone(L("Frequenza media", "Average clock"), "MHz")
        self.a_cpu = self._con_anello(self.c_cpu, self.n_cpu, style.PALETTE["blue"], L("Carico della CPU", "CPU load"))
        self.r_cpu_thread = self.c_cpu.riga("Thread")
        self.r_cpu_c = self.c_cpu.riga(L("Temperatura", "Temperature"))
        self.r_cpu_oc = self._riga_bc250(self.c_cpu, L("Impostata", "Set to"))

        self.c_cu = Scheda(L("Unità di calcolo", "Compute units"), L("24 unità attive di serie: le altre 16 le accendiamo noi all'avvio.",
            "24 units on by default: we turn the other 16 on at boot."))
        self.n_cu = Numerone("CU", "/ 40")
        self.a_cu = self._con_anello(self.c_cu, self.n_cu, style.VERDE, L("Unità accese", "Units switched on"))
        self.r_cu_boot = self.c_cu.riga(L("All'avvio", "At boot"))
        self.r_cu_righe = self.c_cu.riga(L("Maschere", "Masks"))

        self.c_ventola = Scheda(L("Ventola", "Fan"))
        self.n_ventola = Numerone(L("Giri", "Speed"), "rpm")
        self.a_ventola = self._con_anello(self.c_ventola, self.n_ventola, style.COL_RPM, L("Spinta della ventola", "Fan duty"))
        self.r_duty = self.c_ventola.riga("PWM")
        self.r_ventola_chi = self.c_ventola.riga(L("Comanda", "In charge"))
        self.r_ventola_t = self.c_ventola.riga(L("Sorgente", "Source"))
        numeri = [self.c_gpu, self.c_cpu, self.c_cu, self.c_ventola]
        if not self.finestra.bc250:
            # the 40 units and their masks exist on the board only
            numeri.remove(self.c_cu)
        v.addWidget(griglia_schede(*numeri, colonne=len(numeri)))

        # --- the system
        self.c_sys = Scheda(L("Sistema", "System"))
        self.r_versione = self.c_sys.riga("SkillFishOS")
        self.r_kernel = self.c_sys.riga("Kernel")
        self.r_governor = self._riga_bc250(self.c_sys, "Governor")
        self.r_mesa_sys = self.c_sys.riga(L("Driver grafico di sistema", "System graphics driver"))
        self.r_mesa_giochi = self.c_sys.riga(L("Driver nei giochi", "Driver in games"))
        self.r_scx = self.c_sys.riga(L("Schedulatore", "Scheduler"))
        self.r_cc = self.c_sys.riga("Control Center")

        self.c_boot = Scheda(L("Ultimo avvio", "Last boot"), L("Se manca il segno dello spegnimento in ordine, l'ultima volta è andato giù da solo: con l'overclock è il sintomo che conta.",
            "If the orderly-shutdown mark is missing, the last time it went down on its own: with an overclock that is the symptom that counts."))
        self.e_boot = QLabel("")
        self.e_boot.setWordWrap(True)
        self.c_boot.aggiungi(self.e_boot)
        self.r_boot_n = self.c_boot.riga(L("Cadute registrate", "Recorded crashes"))
        self.r_boot_ultima = self.c_boot.riga(L("Ultima", "Last"))
        self.c_boot.bottoni((L("Vai al Tuner", "Open the Tuner"), lambda: self.finestra.mostra("tuner"), False))

        self.c_azioni = Scheda(L("Azioni", "Actions"))
        self.c_azioni.aggiungi(QLabel(L("Le altre finestre di SkillFishOS e lo spegnimento.",
                                        "The other SkillFishOS windows, and power.")))
        self.c_azioni.bottoni((L("Hub", "Hub"), lambda: self._lancia("skillfish-hub"), False),
                              (L("Remote Manager", "Remote Manager"),
                               lambda: self._lancia("skillfish-remote-manager"), False))
        self.c_azioni.bottoni((L("HUD", "HUD"), lambda: self._lancia("skillfish-hud-editor"), False),
                              (L("Terminale", "Terminal"), lambda: self._lancia("konsole"), False))
        self.c_azioni.bottoni((L("Riavvia", "Reboot"), lambda: self._spegni("riavvia"), False),
                              (L("Spegni", "Shut down"), lambda: self._spegni("spegni"), False))
        self.c_azioni.bottoni((L("Segnala un problema", "Report a problem"), self._report, False))
        v.addWidget(griglia_schede(self.c_sys, self.c_boot, self.c_azioni, colonne=3))
        self._scelta_tema(v)
        v.addStretch(1)
        self._statico()
        in_sfondo(self._leggi_mesa, self._mesa_letta, self)

    def _serve_consiglio(self):
        return bool(self.finestra.bc250) and not self._consiglio_no and governor_state() == "off"

    def _niente_consiglio(self):
        """"Leave it off" is an answer: do not ask again."""
        self._consiglio_no = True
        self.c_consiglio.hide()
        imp = leggi_json(IMPOSTAZIONI, {}) or {}
        imp["governor_hint_off"] = True
        scrivi_json(IMPOSTAZIONI, imp)

    def _riga_bc250(self, scheda, etichetta):
        """A row that means something on the board only: elsewhere it is not shown,
        and what gets written into it goes nowhere."""
        return scheda.riga(etichetta) if self.finestra.bc250 else QLabel()

    # ---- what is out of place -------------------------------------------------
    def _check(self):
        """In the background: one of the answers comes from dpkg and is not instant."""
        if health is None or (self._checked is not None and time.monotonic() - self._checked < CHECK_EVERY):
            return
        self._checked = time.monotonic()
        in_sfondo(lambda: [f for f in health.findings() if f["user"]], self._show_health, self)

    def _show_health(self, found):
        if not isinstance(found, list) or found == self._found:
            return                          # the check itself failed, or nothing is new
        self._found = found
        if self.in_health is not None:
            self.in_health.hide()
            self.in_health.deleteLater()
        self.in_health = QWidget()
        v = QVBoxLayout(self.in_health)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        for f in found:
            r = QHBoxLayout()
            r.setSpacing(12)
            text = L(f["it"], f["en"])
            e = QLabel(text % tuple(f["values"]) if f["values"] else text)
            e.setTextFormat(Qt.TextFormat.PlainText)
            e.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            e.setWordWrap(True)
            r.addWidget(e, 1)
            if f["page"] in self.finestra.bottoni:
                b = QPushButton(self.finestra.bottoni[f["page"]].text().strip())
                b.clicked.connect(lambda _c=False, p=f["page"]: self.finestra.mostra(p))
                r.addWidget(b)
            v.addLayout(r)
        self.c_health.aggiungi(self.in_health)
        self.c_health.setVisible(bool(found))

    # ---- readings ------------------------------------------------------------
    def _con_anello(self, scheda, numerone, colore, cosa):
        """The big number with a ring beside it: the number says how much, the
        ring how close to full."""
        r = QHBoxLayout()
        r.addWidget(numerone, 1)
        a = Anello(colore)
        a.setToolTip(cosa)
        r.addWidget(a, 0, Qt.AlignmentFlag.AlignTop)
        scheda.aggiungi(r)
        return a

    def _carico_cpu(self):
        """How busy the CPU was since the last call, 0-100, or None the first time."""
        try:
            t = [int(x) for x in leggi_testo("/proc/stat").split("\n", 1)[0].split()[1:9]]
        except ValueError:
            return None
        if len(t) < 5:
            return None
        prima, self._stat = self._stat, (sum(t), t[3] + t[4])
        if not prima or self._stat[0] <= prima[0]:
            return None
        return 100.0 * (1 - (self._stat[1] - prima[1]) / float(self._stat[0] - prima[0]))

    def _statico(self):
        osr = os_release()
        self.r_versione.setText(osr.get("VERSION") or osr.get("PRETTY_NAME", "?"))
        k = os.uname().release
        self.r_kernel.setText(k)
        self.r_kernel.setStyleSheet("font-weight:600;color:%s;" % (style.VERDE if "skillfishos" in k else style.ARANCIO))
        self.r_governor.setText(("skillfish-vf-governor %s" % versione_pacchetto("skillfish-vf-governor")).strip())
        self.r_cc.setText(versione_pacchetto("skillfish-control-center") or "?")
        rc, out, _ = sh("systemctl is-enabled skillfish-cu.service 2>/dev/null", 5)
        self.r_cu_boot.setText(L("40 CU (sblocco attivo)", "40 CU (unlock on)") if out == "enabled" else L("come da firmware", "as the firmware leaves them"))
        rc, out, _ = sh("systemctl is-enabled skillfish-scx.path 2>/dev/null", 5)
        self.r_scx.setText(L("bpfland nei giochi", "bpfland while gaming") if out == "enabled" else L("di serie (%s)", "stock (%s)") % scheduler_di_serie())
        # last boot
        caduto = os.path.exists(FREEZE_FLAG)
        righe = [r for r in leggi_testo(FREEZE_LOG).splitlines() if r.strip()]
        self.r_boot_n.setText(str(len(righe)))
        self.r_boot_ultima.setText(righe[-1].split(" ")[0].replace("T", " ")[:16] if righe else "—")
        if caduto:
            self.e_boot.setText(L("Questo avvio segue uno spegnimento non pulito.",
                                  "This boot follows an unclean shutdown."))
            self.e_boot.setObjectName("male")
        else:
            self.e_boot.setText(L("Spegnimento precedente in ordine.", "Previous shutdown was orderly."))
            self.e_boot.setObjectName("bene")
        self.e_boot.setStyleSheet("")
        self.e_boot.style().polish(self.e_boot)

    @staticmethod
    def _driver_grafico(testo):
        """The driver of the first real card in `vulkaninfo --summary`. When there
        is only llvmpipe the processor is drawing, and that is what to say."""
        schede = [dict(re.findall(r"(\w+)\s*=\s*(.*\S)", s)) for s in re.split(r"(?m)^GPU\d+:", testo)[1:]]
        vere = [s for s in schede if s.get("driverName") != "llvmpipe"]
        if schede and not vere:
            return L("nessuno: disegna il processore", "none: the processor draws")
        info = vere[0].get("driverInfo", "") if vere else ""
        return (L("nostra", "ours") + " (%s)" % info) if "git-" in info else info

    def _leggi_mesa(self):
        out = {"sistema": "?", "giochi": "?"}
        try:
            r = subprocess.run(["timeout", "10", "vulkaninfo", "--summary"], capture_output=True, text=True, timeout=15)
            out["sistema"] = self._driver_grafico(r.stdout) or "?"
        except (OSError, subprocess.SubprocessError):
            # vulkaninfo missing or timed out: leave the "?" placeholder set above
            out["sistema"] = "?"
        try:
            # ⚠️ "json" AND NOT "stato". The readable output gained a line for
            # the system half in 26.09.4, and reading it by eye turned that line
            # into a launcher called "sistema": the row then said "ours in
            # sistema, Steam, Heroic". The machine-readable answer has the two
            # apart and cannot drift like that.
            r = subprocess.run(["/usr/bin/skillfish-mesa", "json"], capture_output=True, text=True, timeout=10)
            d = json.loads(r.stdout)
            nomi = {"com.valvesoftware.Steam": "Steam", "com.heroicgameslauncher.hgl": "Heroic"}
            nostro = [nomi.get(a, a) for a, on in sorted(d.get("app", {}).items()) if on]
            out["giochi"] = (L("nostra in %s", "ours in %s") % ", ".join(nostro)) if nostro else L("di serie", "stock")
        except Exception:
            out["giochi"] = L("di serie", "stock")
        return out

    def _mesa_letta(self, d):
        self.r_mesa_sys.setText(d.get("sistema", "?"))
        self.r_mesa_giochi.setText(d.get("giochi", "?"))

    def aggiorna(self):
        self._check()
        b = battito()
        vivo = False
        if b:
            self.n_gpu.imposta(b["mhz"])
            self.r_tetto.setText("%d MHz" % b["tetto"])
            self.r_gpu_c.setText("%d °C" % b["gradi"])
            self.r_gpu_w.setText("%d W" % b["watt"])
            self.r_gpu_carico.setText("%d %%" % b["carico"])
            self.a_gpu.imposta(b["carico"])
            vivo = time.time() - b["quando"] < 5
        else:
            self.a_gpu.imposta(None)
            mhz = hwmon_valore("amdgpu", "freq1_input")
            self.n_gpu.imposta(mhz // 1000000 if mhz else None)
            t = hwmon_valore("amdgpu", "temp1_input")
            self.r_gpu_c.setText("%d °C" % (t // 1000) if t else "—")
            w = hwmon_valore("amdgpu", "power1_average") or hwmon_valore("amdgpu", "power1_input")
            self.r_gpu_w.setText("%.0f W" % (w / 1e6) if w else "—")
            # the ceiling is the governor's: with the governor off there is none
            conf = leggi_json(GOV_CONF, {}) if governor_state() == "on" else {}
            self.r_tetto.setText("%s MHz" % conf["freq_max"] if conf.get("freq_max") else "—")
            self.r_gpu_carico.setText("—")
        testo, tono = governor_badge(vivo)
        self.b_gov.setText(testo)
        self.b_gov.tono(tono)
        self.c_consiglio.setVisible(not vivo and self._serve_consiglio())
        mv = hwmon_valore("amdgpu", "in0_input")
        self.r_gpu_mv.setText("%d mV" % mv if mv else "—")

        media, n = cpu_media_mhz()
        self.n_cpu.imposta(int(media) if media else None)
        self.a_cpu.imposta(self._carico_cpu())
        self.r_cpu_thread.setText("%d %s" % (n, L("attivi", "online")))
        t = gradi_cpu()
        self.r_cpu_c.setText("%.0f °C" % (t / 1000.0) if t else "—")
        # what was applied since power on, not what is written for the next boot
        m = re.search(r"frequency\s*=\s*(\d+)", leggi_testo("/run/skillfish-cpu-applied"))
        self.r_cpu_oc.setText("%s MHz" % m.group(1) if m else "—")

        cu = leggi_json(CU_STATO, {})
        self.n_cu.imposta(cu.get("active_cu") if cu else None)
        accese, tutte = cu.get("active_cu"), cu.get("max_cu") or 40
        self.a_cu.imposta(100.0 * accese / tutte if accese else None)
        righe = cu.get("rows") or {}
        self.r_cu_righe.setText(" ".join("%x" % righe[k] for k in sorted(righe)) if righe else "—")

        s = ventola_viva()
        if s:
            giri = next((x.get("value") for x in s.get("sensori", []) if x.get("type") == "fan" and x.get("value")), None)
            self.n_ventola.imposta(int(giri) if giri else None)
            self.r_duty.setText("%.0f %%" % float(s.get("duty") or 0))
            self.a_ventola.imposta(float(s.get("duty") or 0))
            self.r_ventola_chi.setText(L("la curva", "the curve") if s.get("in_controllo") else L("il firmware", "the firmware"))
            t = s.get("temperatura")
            self.r_ventola_t.setText("%.1f °C" % t if t is not None else "—")
        else:
            self.a_ventola.imposta(None)
            rpm = giri_ventola()
            self.n_ventola.imposta(rpm)
            self.r_duty.setText("—")
            self.r_ventola_t.setText("—")
            self.r_ventola_chi.setText(L("controllo non attivo", "controller not running"))

    # ---- the theme -------------------------------------------------------------
    def _scelta_tema(self, page):
        """A card with one button per installed theme, the one in use pressed. With a
        single theme there is nothing to choose, so nothing is shown."""
        self.b_temi = {}
        temi = temi_installati()
        if len(temi) < 2:
            return
        r = QHBoxLayout()
        r.setSpacing(8)
        for nome, testo in temi:
            b = QToolButton()
            b.setObjectName("theme")
            b.setText(testo)
            b.setAccessibleName(L("Tema", "Theme") + " " + testo)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)     # never wider than the page
            reader = QImageReader(theme_picture(nome))
            reader.setScaledSize(QSize(256, 144))
            b.setIcon(QIcon(QPixmap.fromImage(reader.read())))
            b.setIconSize(QSize(128, 72))
            b.setCheckable(True)
            b.setChecked(style.PALETTE["name"] == nome)
            b.setToolTip(L("Cambia il tema del desktop. Questa finestra si riapre con i colori nuovi; "
                           "gli altri programmi aperti li prendono quando ripartono.",
                           "Changes the desktop theme. This window opens again in the new colours; "
                           "the other open programs take them when they start again."))
            b.clicked.connect(lambda _c=False, n=nome: self._cambia_tema(n))
            self.b_temi[nome] = b
            r.addWidget(b, 1)
        card = Scheda(L("Tema", "Theme"))
        card.aggiungi(r)
        page.addWidget(card)

    def _segna_tema(self, attivi=True):
        for n, b in self.b_temi.items():
            b.setChecked(style.PALETTE["name"] == n)
            b.setEnabled(attivi)

    def _cambia_tema(self, nome):
        if style.PALETTE["name"] == nome:
            self._segna_tema()
            return
        self._segna_tema(attivi=False)
        self.toast(L("Cambio il tema…", "Changing the theme…"), 30)
        # as the user, never through the helper: the theme belongs to the session
        in_sfondo(lambda: sh("%s %s" % (CMD_TEMA, shlex.quote(nome)), 60), self._tema_cambiato, self)

    def _tema_cambiato(self, r):
        rc, _out, err = r if isinstance(r, tuple) else (1, "", str(r.get("err", "?")))
        if rc != 0:
            self._segna_tema()
            self.toast(err or L("Il tema non è cambiato.", "The theme did not change."), 8)
            return
        if not self.finestra.riapri():
            self._segna_tema()

    # ---- actions ---------------------------------------------------------------
    def _lancia(self, cmd, *arguments):
        try:
            subprocess.Popen([cmd, *arguments], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            self.toast(L("%s non è installato", "%s is not installed") % cmd)

    def _report(self):
        ReportWindow(self.demone, self).show()

    def _spegni(self, cosa):
        titolo = L("Riavviare?", "Reboot?") if cosa == "riavvia" else L("Spegnere?", "Shut down?")
        if QMessageBox.question(self, titolo, L("Chiudi prima quello che stai facendo.",
                                                "Close what you are doing first.")) != QMessageBox.StandardButton.Yes:
            return
        r = self.demone.cmd(cmd=cosa)
        if not r.get("ok"):
            self.toast(r.get("err", "?"))

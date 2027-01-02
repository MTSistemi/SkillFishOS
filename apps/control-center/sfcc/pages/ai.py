# -*- coding: utf-8 -*-
"""AI: Unsloth Studio on Vulkan, driven from here.

The engine is a service; Studio is its web interface on port 8888. This page
talks to Studio's own API with an API key, so it can do what the old panel
could not: show the version and update it, list the models on disk and
download new ones from the Hub, run a quick chat with a measured speed, open
the engine to the local network, and walk the user through the first sign-in
(Unsloth generates a random password at install and shuts itself down after an
hour if it is not changed).

What needs root goes through the helper: service on/off and autostart, the
bind address and parallel slots in /etc/default/skillfish-unsloth, the copy of
the key the Remote Manager reads, the GTT limit (a kernel parameter, reboot).
"""
import glob
import json
import os
import re
import subprocess
import threading
import time
import urllib.error
import urllib.request

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QTextCursor
from PyQt6.QtWidgets import (QDialog, QDialogButtonBox, QApplication, QCheckBox, QComboBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                             QPlainTextEdit, QProgressBar, QPushButton, QSlider, QSpinBox,
                             QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, QHeaderView,
                             QAbstractItemView)

import ai_fit
import chat_stream

from ..cluster import Cluster, in_words
from ..common import L, leggi_testo, sh
from ..helper import in_sfondo
from ..window import PaginaBase
from ..style import Scheda, Stato, griglia_schede, intestazione, TESTO_3

UNSLOTH_BIN = "/usr/local/bin/skillfish-unsloth"
UNSLOTH_UPDATE = "/usr/local/bin/skillfish-unsloth-update"
LLAMA = "/usr/local/bin/skillfish-llama"
UNSLOTH_SVC = "skillfish-unsloth.service"
PORTA = 8888
UNSLOTH_URL = "http://127.0.0.1:%d" % PORTA
# Written by skillfish-cluster.service: readable by everyone, no pkexec.
CLUSTER_STATO = "/run/skillfish/cluster.json"
CASA = os.path.expanduser("~")
BIN_UTENTE = os.path.join(CASA, ".unsloth", "studio", "unsloth_studio", "bin", "unsloth")
BOOTSTRAP = os.path.join(CASA, ".unsloth", "studio", "auth", ".bootstrap_password")
CHIAVE_F = os.path.join(CASA, ".config", "skillfish", "unsloth.key")
DEFAULT_F = "/etc/default/skillfish-unsloth"
# Repositories on Hugging Face that fit the shared memory of the board; the
# box is editable, any repo id works.
SUGGERITI = ("unsloth/Qwen3-1.7B-GGUF", "unsloth/Qwen3-4B-GGUF", "unsloth/Qwen3-8B-GGUF",
             "unsloth/gemma-3-4b-it-GGUF", "unsloth/Qwen2.5-Coder-7B-Instruct-GGUF")


# ---------------------------------------------------------------- readings
def _int(path):
    try:
        return int(leggi_testo(path))
    except ValueError:
        return None


def _drm():
    for p in sorted(glob.glob("/sys/class/drm/card[0-9]/device")):
        if os.path.exists(os.path.join(p, "mem_info_vram_total")):
            return p
    return None


def rete_della_sessione():
    """The connection this machine is on, when it belongs to the desktop user alone:
    NetworkManager closes it together with the session. "" when all is well."""
    rc, out, _ = sh("LC_ALL=C nmcli -g UUID,NAME connection show --active 2>/dev/null", 5)
    reti = [r.split(":", 1) for r in out.splitlines() if ":" in r]
    private = []
    for uuid, nome in reti:
        rc, chi, _ = sh("LC_ALL=C nmcli -g connection.type,connection.permissions connection show uuid %s 2>/dev/null"
                        % uuid, 5)
        righe = chi.splitlines() + ["", ""]
        if righe[0] in ("loopback", "bridge", "tun"):
            continue
        if not righe[1].strip():
            return ""           # another way in stays up
        private.append(nome.replace("\\:", ":"))
    return private[0] if private else ""


def gb(n):
    return "?" if n is None else "%.1f GB" % (n / 1e9)


def gtt_richiesto():
    tok = {}
    for pezzo in leggi_testo("/proc/cmdline").split():
        if "=" in pezzo:
            k, v = pezzo.split("=", 1)
            tok[k] = v
    if tok.get("amdgpu.gttsize", "").isdigit():
        return int(tok["amdgpu.gttsize"]), "amdgpu.gttsize"
    if tok.get("ttm.pages_limit", "").isdigit():
        return int(tok["ttm.pages_limit"]) // 256, "ttm.pages_limit"
    return None, None


def meminfo():
    out = {}
    for line in leggi_testo("/proc/meminfo").splitlines():
        k = line.split(":")[0]
        if k in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree"):
            out[k] = int(line.split()[1]) * 1024
    return out


def chiave():
    try:
        with open(CHIAVE_F) as f:
            return f.read().strip()
    except OSError:
        return ""


def salva_chiave(valore):
    os.makedirs(os.path.dirname(CHIAVE_F), mode=0o700, exist_ok=True)
    if not valore:
        try:
            os.remove(CHIAVE_F)
        except OSError:
            # already gone, or not readable: either way there is nothing left to remove
            pass
        return
    fd = os.open(CHIAVE_F, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(valore.strip() + "\n")


def bootstrap_password():
    try:
        with open(BOOTSTRAP) as f:
            return f.read().strip()
    except OSError:
        return ""


def studio_apri(path, dati=None, key=None, t=8, metodo=None):
    """One call to Studio's API, its answer still to be read. The dictionary of the
    refusal when it says no, {} when it does not answer."""
    testa = {"Accept": "application/json"}
    if key:
        testa["Authorization"] = "Bearer " + key
    corpo = None
    if dati is not None:
        corpo = json.dumps(dati).encode()
        testa["Content-Type"] = "application/json"
    req = urllib.request.Request(UNSLOTH_URL + path, data=corpo, headers=testa,
                                 method=metodo or ("POST" if dati is not None else "GET"))
    try:
        return urllib.request.urlopen(req, timeout=t)
    except urllib.error.HTTPError as e:
        try:
            return {"_errore": e.code, **json.loads(e.read().decode())}
        except Exception:
            return {"_errore": e.code}
    except Exception:
        return {}


def studio(path, dati=None, key=None, t=8, metodo=None):
    """One call to Studio's API; JSON in, JSON out, None on any failure."""
    r = studio_apri(path, dati, key, t, metodo)
    if isinstance(r, dict):
        return r or None
    try:
        with r:
            return json.loads(r.read().decode() or "{}")
    except Exception:
        return None


def perche(r, ripiego):
    """The reason in a reply of Studio, as text. `detail` is a sentence, or a list
    of {"msg": ...} when a field of the request was refused, or a dictionary."""
    r = r if isinstance(r, dict) else {}
    d = r.get("detail") or r.get("error") or ""
    if isinstance(d, list):
        d = "; ".join(str(x.get("msg") or x) if isinstance(x, dict) else str(x) for x in d)
    elif isinstance(d, dict):
        d = d.get("message") or d.get("msg") or json.dumps(d, ensure_ascii=False)
    return str(d).strip() or ripiego


def troppo_grande(frase, peso, posto):
    """Why a model is not loaded: the sentences of ai_fit, in the language of the page."""
    parole = {
        ai_fit.NEVER: L(
            "Questo modello è troppo grande per questa scheda: occupa %s GB e ce ne stanno al massimo %s. Scegline uno più piccolo.",
            "This model is too large for this board: it takes %s GB, and at most %s GB fit. Choose a smaller one."),
        ai_fit.MORE_GPU: L(
            "Questo modello occupa %s GB e col limite attuale della GPU ce ne stanno al massimo %s. Alza il limite GTT "
            "nella sezione AI del Control Center e riavvia, oppure scegline uno più piccolo.",
            "This model takes %s GB, and with the present limit of the GPU at most %s GB fit. Raise the GTT limit "
            "in the AI section of the Control Center and restart, or choose a smaller one."),
        ai_fit.NOT_NOW: L(
            "Adesso per questo modello non c'è posto: occupa %s GB e ne sono liberi %s. Chiudi gli altri programmi, "
            "accendi l'AI mode o scegline uno più piccolo.",
            "There is no room for this model now: it takes %s GB and %s GB are free. Close the other programs, "
            "turn on AI mode, or choose a smaller one.")}
    return parole.get(frase, frase) % (peso, posto)


def dim_n(n):
    """12862655 -> 12,9M. Nobody reads a seven-digit number."""
    try:
        n = int(n)
    except (TypeError, ValueError):
        return "?"
    for soglia, suff in ((1000000000, "G"), (1000000, "M"), (1000, "k")):
        if n >= soglia:
            return ("%.1f%s" % (n / soglia, suff)).replace(".0", "")
    return str(n)


CARTELLE_MODELLI = ("modelli", "models", ".unsloth/models", ".cache/unsloth/models")


def quant_dal_nome(nome):
    """The quantization, read from the tail of the name: Q4_K_M, UD-Q6_K, IQ3_XXS.

    ⚠️ We do not ask Studio because Studio does not have it: /v1/models returns
    id, loaded and display_name and nothing else.
    """
    m = re.search(r"((?:UD-)?(?:IQ|Q)\d+(?:_[A-Za-z0-9]+)*)$", nome or "")
    return m.group(1) if m else ""


_GGUF = {}


def _gguf_sul_disco(rinfresca=False):
    """File name (without .gguf) -> how much space it takes.

    ⚠️ Look in the folders where models really end up, not in the Hub:
    /api/hub/cached-gguf only knows those downloaded from there, and whoever
    copies a .gguf by hand - the normal case on a test board - would never
    show up.
    """
    if _GGUF and not rinfresca:
        return _GGUF
    _GGUF.clear()
    viste = set()
    for base in CARTELLE_MODELLI:
        d = os.path.join(CASA, base)
        if not os.path.isdir(d) or d in viste:
            continue
        viste.add(d)
        # ⚠️ Two levels, no more: inside .unsloth there is the uv cache with tens
        # of thousands of files, and scanning it every time the page opens would
        # be noticeable.
        for radice, cartelle, file in os.walk(d):
            if radice[len(d):].count(os.sep) >= 2:
                cartelle[:] = []
            for n in file:
                if not n.endswith(".gguf"):
                    continue
                try:
                    _GGUF[n[:-5]] = os.path.getsize(os.path.join(radice, n))
                except OSError:
                    # gone between the listing and the stat: not a fault
                    pass
    # Issue #105: Studio downloads into the Hugging Face cache, three levels
    # deeper than the walk above goes (models--x/snapshots/<rev>/file.gguf,
    # sometimes inside one more folder). The name lives on the symlink there.
    for schema in ("models--*/snapshots/*/*.gguf", "models--*/snapshots/*/*/*.gguf"):
        for f in glob.glob(os.path.join(CASA, ".cache/huggingface/hub", schema)):
            try:
                _GGUF[os.path.basename(f)[:-5]] = os.path.getsize(f)
            except OSError:
                # a broken link: the download never finished
                pass
    return _GGUF


def cerca_hf(q, limite=40):
    """The Hugging Face GGUFs that look like what was typed.

    Returns (list, error). Each entry is (repo_id, downloads, likes).

    ⚠️ No key: this API answers anyone in the clear, which is good, because it
    means search also works on a board where Studio is not configured yet.

    ⚠️ filter=gguf, always. Otherwise safetensors models show up, which
    llama.cpp does not open: they would appear in the list, tens of gigabytes
    would be downloaded and you would find out afterwards.
    """
    q = (q or "").strip()
    if not q:
        return [], L("scrivi qualcosa da cercare", "type something to look for")
    url = ("https://huggingface.co/api/models?search=%s&filter=gguf"
           "&sort=downloads&direction=-1&limit=%d"
           % (urllib.request.quote(q), max(1, min(100, limite))))
    try:
        with urllib.request.urlopen(url, timeout=25) as r:
            dati = json.loads(r.read().decode("utf-8"))
    except Exception as e:                       # rete assente, HF giu', ...
        return [], str(e)
    fuori = []
    for m in dati:
        rid = m.get("id") or m.get("modelId")
        if rid:
            fuori.append((rid, m.get("downloads") or 0, m.get("likes") or 0))
    if not fuori:
        return [], L("nessun modello trovato", "no model found")
    return fuori, None


def crea_chiave(password):
    """Sign in with the Studio password and mint an API key for this machine."""
    r = studio("/api/auth/login", {"username": "unsloth", "password": password})
    if not r or not r.get("access_token"):
        return None, L("password di Studio non accettata", "Studio password not accepted")
    tok = r["access_token"]
    r = studio("/api/auth/api-keys", {"name": "SkillFishOS Control Center"}, key=tok)
    if not r or not r.get("key"):
        return None, L("Studio non ha rilasciato la chiave", "Studio did not issue the key")
    # Without this, a request for a model that is not loaded gets "No model
    # loaded" from the API: with it, Studio loads the model that is asked for.
    studio("/api/settings/openai-auto-switch", {"enabled": True}, key=tok, metodo="PUT")
    return r["key"], ""


def primo_accesso(nuova):
    """The first sign-in done for the user: bootstrap password in, their
    password set, an API key minted. Returns (key, error)."""
    vecchia = bootstrap_password()
    if not vecchia:
        return None, L("password iniziale non trovata", "initial password not found")
    r = studio("/api/auth/login", {"username": "unsloth", "password": vecchia})
    if not r or not r.get("access_token"):
        return None, L("la password iniziale non è più valida: entra in Studio", "the initial password is no longer valid: sign in to Studio")
    r2 = studio("/api/auth/change-password", {"current_password": vecchia, "new_password": nuova}, key=r["access_token"])
    if not r2 or r2.get("_errore"):
        return None, perche(r2, L("cambio password rifiutato", "password change refused"))
    return crea_chiave(nuova)


def leggi_default():
    out = {"bind": "127.0.0.1", "parallel": 4}
    for line in leggi_testo(DEFAULT_F).splitlines():
        line = line.strip()
        if line.startswith("UNSLOTH_BIND="):
            out["bind"] = line.split("=", 1)[1].strip().strip('"')
        elif line.startswith("UNSLOTH_PARALLEL="):
            try:
                out["parallel"] = int(line.split("=", 1)[1].strip().strip('"'))
            except ValueError:
                # malformed value: fall back to the default set above
                out["parallel"] = 4
    return out


def ip_locale():
    rc, out, _ = sh("hostname -I", 5)
    return (out.split() or ["?"])[0]


def dim(n):
    try:
        n = float(n)
    except (TypeError, ValueError):
        return "?"
    return "%.1f GB" % (n / 1e9) if n >= 1e9 else "%.0f MB" % (n / 1e6)


class Aggiornatore(QThread):
    """skillfish-unsloth-update through pkexec, one line at a time."""
    lungo = L("l'aggiornamento di Unsloth Studio", "the update of Unsloth Studio")
    riga = pyqtSignal(str)
    fine = pyqtSignal(int)

    def run(self):
        try:
            p = subprocess.Popen(["pkexec", UNSLOTH_UPDATE], stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, bufsize=1)
            for ln in iter(p.stdout.readline, ""):
                if ln:
                    self.riga.emit(ln.rstrip())
            p.wait(3600)
            self.fine.emit(p.returncode)
        except Exception as e:
            self.riga.emit(str(e))
            self.fine.emit(1)


# ---------------------------------------------------------------- the page
class Pagina(PaginaBase):
    pezzo = pyqtSignal(int, str)        # a piece of the answer, and the chat it belongs to

    def chiudi(self):
        if self._scrive:
            self._scrive.set()          # the window is closing: nobody reads the rest

    def __init__(self, finestra):
        super().__init__(finestra)
        self.intervallo_ms = 5000
        self.occupato = False
        self._agg = None
        self._giro = 0
        self.attivo = False
        self.chiave = chiave()
        self.msgs = []
        self._chat = 0
        self._scrive = None         # set while an answer is coming: what tells it to stop
        self._detto = ""
        self.pezzo.connect(self._pezzo_arrivato)
        self.modelli = []
        self._chiave_morta = False
        self.varianti = []
        self._accesso_st = None         # what Studio said about the sign-in, None until it does
        self._accesso_chiesto = False

    # ---- build
    def costruisci(self):
        v = self.corpo_scorrevole()
        v.addWidget(intestazione("AI", L(
            "Unsloth Studio sulla GPU, con llama.cpp su Vulkan: modelli, chat e API restano su questa macchina.",
            "Unsloth Studio on the GPU, llama.cpp on Vulkan: models, chat and API stay on this machine."),
            doc="ai"))

        # -- engine
        self.c_motore = Scheda(L("Motore", "Engine"), L(
            "Acceso tiene la memoria della GPU: spegnilo prima di giocare. L'aggiornamento è l'installatore ufficiale, rilanciato.",
            "On, it holds GPU memory: turn it off before gaming. Update reruns the official installer."))
        self.b_stato = Stato("", "quieto")
        self.c_motore.testa.insertWidget(self.c_motore.testa.count() - 1, self.b_stato)
        r = QHBoxLayout()
        self.acceso = QCheckBox(L("Acceso", "On"))
        self.acceso.clicked.connect(self._accendi)
        r.addWidget(self.acceso)
        self.autostart = QCheckBox(L("All'avvio", "At boot"))
        self.autostart.clicked.connect(self._autostart)
        r.addWidget(self.autostart)
        r.addStretch(1)
        self.c_motore.aggiungi(r)
        self.r_versione = self.c_motore.riga(L("Versione", "Version"), "—")
        self.r_backend = self.c_motore.riga("Backend", "—")
        self.r_api = self.c_motore.riga("API", UNSLOTH_URL + "/v1")
        self.b_apri, self.b_aggiorna = self.c_motore.bottoni(
            (L("Apri Studio", "Open Studio"), lambda: sh("xdg-open %s &" % UNSLOTH_URL, 5), True),
            (L("Aggiorna", "Update"), self._aggiorna, False))

        # -- access: first sign-in, then the key
        self.c_accesso = Scheda(L("Accesso", "Access"), L(
            "Studio ha un suo utente. La chiave API serve a questa finestra e al Remote Manager per parlare col motore.",
            "Studio has its own user. The API key is how this window and the Remote Manager talk to the engine."))
        self.r_utente = self.c_accesso.riga(L("Utente", "User"), "unsloth")
        self.r_chiave = self.c_accesso.riga(L("Chiave API", "API key"), "—")
        self.w_primo = QWidget()
        pv = QVBoxLayout(self.w_primo)
        pv.setContentsMargins(0, 0, 0, 0)
        pv.setSpacing(6)
        e = QLabel(L("Primo accesso: scegli la password di Studio. La chiave API viene creata insieme.",
                     "First sign-in: choose the Studio password. The API key is created with it."))
        e.setWordWrap(True)
        e.setObjectName("quieto")
        pv.addWidget(e)
        self.pw1 = QLineEdit()
        self.pw1.setEchoMode(QLineEdit.EchoMode.Password)
        self.pw1.setPlaceholderText(L("nuova password", "new password"))
        self.pw2 = QLineEdit()
        self.pw2.setEchoMode(QLineEdit.EchoMode.Password)
        self.pw2.setPlaceholderText(L("ripeti", "repeat"))
        pv.addWidget(self.pw1)
        pv.addWidget(self.pw2)
        b = QPushButton(L("Imposta e crea la chiave", "Set and create the key"))
        b.setObjectName("primario")
        b.clicked.connect(self._primo_accesso)
        pv.addWidget(b)
        self.w_primo.hide()
        self.c_accesso.aggiungi(self.w_primo)
        self.w_chiave = QWidget()
        kv = QVBoxLayout(self.w_chiave)
        kv.setContentsMargins(0, 0, 0, 0)
        kv.setSpacing(6)
        r = QHBoxLayout()
        self.pw_studio = QLineEdit()
        self.pw_studio.setEchoMode(QLineEdit.EchoMode.Password)
        self.pw_studio.setPlaceholderText(L("password di Studio", "Studio password"))
        r.addWidget(self.pw_studio, 1)
        b = QPushButton(L("Crea la chiave", "Create the key"))
        b.clicked.connect(self._crea_chiave)
        r.addWidget(b)
        kv.addLayout(r)
        r = QHBoxLayout()
        self.chiave_in = QLineEdit()
        self.chiave_in.setPlaceholderText(L("oppure incolla una chiave sk-unsloth-…", "or paste a key sk-unsloth-…"))
        r.addWidget(self.chiave_in, 1)
        b = QPushButton(L("Salva", "Save"))
        b.clicked.connect(self._salva_chiave)
        r.addWidget(b)
        kv.addLayout(r)
        self.w_chiave.hide()
        self.c_accesso.aggiungi(self.w_chiave)
        bottoni = self.c_accesso.bottoni(
            (L("Dimentica la chiave", "Forget the key"), self._togli_chiave, False),
            (L("Reimposta la password", "Reset the password"), self._reset_password, False))
        self.b_togli_chiave = bottoni[0]
        self.b_reset = bottoni[1]

        # -- memory
        self.c_mem = Scheda(L("Memoria", "Memory"), L(
            "Sul BC-250 VRAM e RAM sono lo stesso chip: il GTT è la quota di RAM che il modello può usare oltre alla VRAM. Parametro del kernel: serve un riavvio.",
            "On the BC-250 VRAM and RAM are the same chip: the GTT is the share of RAM the model may use on top of VRAM. Kernel parameter: a reboot is needed."))
        self.r_vram = self.c_mem.riga("VRAM")
        # ⚠️ With the mode on this window is gone: the desktop shuts down. To go
        # back there is the Remote Manager from another computer, or ssh. The
        # text says so before doing it.
        self.r_ai_mode = self.c_mem.riga(
            L("Modalità AI", "AI mode"), L("desktop acceso", "desktop running"))
        # --- the level: how much gets switched off ------------------------
        # ⚠️ Measured on the .32 on 13/09/2026: with Studio on, the system holds
        # 567 MB, without it 115. The whole difference is Unsloth Studio idling,
        # which while the model runs only forwards requests to llama-server.
        # Whoever wants those 450 MB for the model takes them, knowing what is
        # lost.
        w = QWidget()
        rl = QHBoxLayout(w)
        rl.setContentsMargins(0, 4, 0, 0)
        rl.setSpacing(6)
        rl.addWidget(QLabel(L("Livello", "Level")))
        self.livello = QComboBox()
        self.livello.addItem(L("Studio acceso (tutto)", "Studio on (everything)"), "studio")
        self.livello.addItem(L("Solo il motore, con pagina web", "Engine only, with web page"), "motore")
        self.livello.addItem(L("Solo il motore, solo API", "Engine only, API only"), "motore-api")
        self.livello.currentIndexChanged.connect(self._livello_scelto)
        rl.addWidget(self.livello, 1)
        self.c_mem.aggiungi(w)

        w = QWidget()
        rl = QHBoxLayout(w)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(6)
        rl.addWidget(QLabel(L("Modello", "Model")))
        self.modello_motore = QComboBox()
        self.modello_motore.currentIndexChanged.connect(self._livello_scelto)
        rl.addWidget(self.modello_motore, 1)
        self.w_modello_motore = w
        self.c_mem.aggiungi(w)
        w = QWidget()
        rl = QHBoxLayout(w)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(6)
        rl.addWidget(QLabel(L("Contesto", "Context")))
        self.contesto = QComboBox()
        self.contesto.addItem(L("Quanto ce ne sta", "As much as fits"), 0)
        for n in (8192, 16384, 32768, 65536, 131072):
            self.contesto.addItem("%dk" % (n // 1024), n)
        self.contesto.setToolTip(L(
            "Quanto testo il modello tiene a mente. Gli strumenti per programmare ne vogliono almeno 32k; un contesto più lungo occupa memoria.",
            "How much text the model can keep in mind. Coding tools want 32k or more; a longer context takes memory."))
        self.contesto.currentIndexChanged.connect(self._livello_scelto)
        rl.addWidget(self.contesto, 1)
        self.w_contesto = w
        self.c_mem.aggiungi(w)
        self.per_codice = QCheckBox(L("Più veloce quando modifica codice", "Faster when it edits code"))
        self.per_codice.setToolTip(L(
            "Indovina le parole che seguono e tiene quelle giuste. Molto più veloce quando modifica codice che gli hai dato, più lento con tutto ciò che è nuovo. Solo per i modelli che hanno questa funzione.",
            "It guesses the next words and keeps the right ones. Much faster when it changes code you gave it, slower with anything new. Only for models that carry this function."))
        self.per_codice.setVisible(False)
        self.per_codice.toggled.connect(self._livello_scelto)
        self.c_mem.aggiungi(self.per_codice)
        self.ricorda = QCheckBox(L("Ricorda sull'SSD quello che ha già letto", "Remember on the SSD what it has already read"))
        self.ricorda.setToolTip(L(
            "Un testo lungo o un progetto che ha già letto torna subito, anche dopo un riavvio. Le conversazioni restano su questo SSD, leggibili da chi può aprire i tuoi file, fino a 16 GB. Se lo spegni vengono cancellate.",
            "A long text or a project it has already read comes back at once, even after a restart. The conversations stay on this SSD, readable by whoever can open your files, up to 16 GB. Turning it off deletes them."))
        self.ricorda.setVisible(False)
        self.ricorda.toggled.connect(self._livello_scelto)
        self.c_mem.aggiungi(self.ricorda)

        # Shown only when it matters: the engine alone, and no key.
        self.senza_chiave = QLabel(L(
            "Senza una chiave API il motore risponde solo da questa macchina. "
            "Creala per usarlo da altri computer.",
            "Without an API key the engine answers only from this machine. "
            "Create one to use it from other computers."))
        self.senza_chiave.setWordWrap(True)
        self.senza_chiave.setVisible(False)
        self.c_mem.aggiungi(self.senza_chiave)

        self.b_ai_mode = self.c_mem.bottoni(
            (L("Spegni il desktop per l'AI", "Shut the desktop down for AI"),
             self._ai_mode, False))[0]
        self.r_gtt = self.c_mem.riga("GTT")
        self.r_ram = self.c_mem.riga("RAM")
        self.r_swap = self.c_mem.riga("Swap")
        self.r_budget = self.c_mem.riga(L("Budget del modello", "Model budget"))
        r = QHBoxLayout()
        self.gtt = QSlider(Qt.Orientation.Horizontal)
        self.gtt.setRange(2, 14)
        self.gtt_et = QLabel("— GB")
        self.gtt_et.setMinimumWidth(56)
        self.gtt.valueChanged.connect(lambda x: self.gtt_et.setText("%d GB" % x))
        r.addWidget(QLabel(L("Limite GTT", "GTT limit")))
        r.addWidget(self.gtt, 1)
        r.addWidget(self.gtt_et)
        self.c_mem.aggiungi(r)
        self.c_mem.bottoni((L("Massimo", "Maximum"), lambda: self.gtt.setValue(self.gtt.maximum()), False),
                           (L("Applica e riavvia", "Apply and reboot"), self._gtt, True))
        v.addWidget(griglia_schede(self.c_motore, self.c_accesso, self.c_mem, colonne=3))

        # -- models
        self.c_modelli = Scheda(L("Modelli", "Models"), L(
            "I GGUF scaricati dall'Hub di Hugging Face. Fino a circa 11 GB di pesi ci stanno; oltre, il resto del sistema soffre.",
            "The GGUFs downloaded from the Hugging Face Hub. Up to about 11 GB of weights fit; past that the rest of the system suffers."))
        self.tab = QTableWidget(0, 3)
        self.tab.setHorizontalHeaderLabels([L("Modello", "Model"), L("Quantizzazione", "Quantization"), L("Dimensione", "Size")])
        self.tab.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tab.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tab.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.tab.verticalHeader().hide()
        self.tab.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tab.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tab.setMinimumHeight(120)
        self.tab.setMaximumHeight(180)
        self.c_modelli.aggiungi(self.tab)
        # The Hugging Face search: above the drop-down, because that is where
        # you start when you do not already know the model's name.
        r = QHBoxLayout()
        self.cerca_txt = QLineEdit()
        self.cerca_txt.setPlaceholderText(
            L("cerca su Hugging Face: qwen…", "search Hugging Face: qwen…"))
        self.cerca_txt.returnPressed.connect(self._cerca_hf)
        r.addWidget(self.cerca_txt, 2)
        b = QPushButton(L("Cerca modelli", "Search models"))
        b.clicked.connect(self._cerca_hf)
        r.addWidget(b)
        self.c_modelli.aggiungi(r)
        self.r_trovati = self.c_modelli.riga(L("Trovati", "Found"), "—")

        r = QHBoxLayout()
        self.repo = QComboBox()
        self.repo.setEditable(True)
        self.repo.addItems(SUGGERITI)
        self.repo.lineEdit().setPlaceholderText(L("utente/Modello-GGUF", "user/Model-GGUF"))
        r.addWidget(self.repo, 2)
        b = QPushButton(L("Cerca", "Look up"))
        b.clicked.connect(self._cerca_varianti)
        r.addWidget(b)
        self.c_modelli.aggiungi(r)
        r = QHBoxLayout()
        self.variante = QComboBox()
        r.addWidget(self.variante, 2)
        self.b_scarica = QPushButton(L("Scarica", "Download"))
        self.b_scarica.setObjectName("primario")
        self.b_scarica.clicked.connect(self._scarica)
        self.b_scarica.setEnabled(False)
        r.addWidget(self.b_scarica)
        self.c_modelli.aggiungi(r)
        self.barra = QProgressBar()
        self.barra.setRange(0, 100)
        self.barra.setTextVisible(True)
        self.barra.hide()
        self.c_modelli.aggiungi(self.barra)
        self.c_modelli.bottoni((L("Apri l'Hub", "Open the Hub"), lambda: sh("xdg-open %s/hub &" % UNSLOTH_URL, 5), False),
                               (L("Aggiorna l'elenco", "Refresh the list"), lambda: self._modelli(True), False))

        # -- chat
        self.c_chat = Scheda("Chat", L(
            "Una prova rapida sull'API: la risposta arriva con i token al secondo misurati. La chat completa, con file e ricerca, è dentro Studio.",
            "A quick run over the API: the reply comes with the measured tokens per second. The full chat, with files and search, is inside Studio."))
        r = QHBoxLayout()
        self.modello = QComboBox()
        r.addWidget(self.modello, 1)
        b = QPushButton(L("Nuova", "New"))
        b.clicked.connect(self._nuova_chat)
        r.addWidget(b)
        self.c_chat.aggiungi(r)
        self.risposta = QPlainTextEdit()
        self.risposta.setReadOnly(True)
        self.risposta.setMinimumHeight(120)
        self.risposta.setMaximumHeight(220)
        self.risposta.setPlaceholderText(L("La risposta compare qui.", "The reply appears here."))
        self.c_chat.aggiungi(self.risposta, 1)
        r = QHBoxLayout()
        self.domanda = QLineEdit()
        self.domanda.setPlaceholderText(L("Scrivi e premi Invio", "Type and press Enter"))
        self.domanda.returnPressed.connect(self._invia)
        r.addWidget(self.domanda, 1)
        self.b_invia = QPushButton(L("Invia", "Send"))
        self.b_invia.setObjectName("primario")
        self.b_invia.clicked.connect(self._premuto)
        r.addWidget(self.b_invia)
        self.c_chat.aggiungi(r)
        self.r_velocita = self.c_chat.riga(L("Velocità", "Speed"), "—")

        # -- network
        self.c_rete = Scheda(L("Rete", "Network"), L(
            "Aperto sulla rete locale, Studio risponde anche agli altri dispositivi di casa, con il suo utente e la sua password. Le chat in parallelo sono i posti di llama-server.",
            "Open on the local network, Studio answers the other devices at home too, with its own user and password. Parallel chats are llama-server's slots."))
        self.lan = QCheckBox(L("Raggiungibile dalla rete locale", "Reachable from the local network"))
        self.c_rete.aggiungi(self.lan)
        self.r_indirizzo = self.c_rete.riga(L("Indirizzo", "Address"), "—")
        r = QHBoxLayout()
        r.addWidget(QLabel(L("Chat in parallelo", "Parallel chats")))
        self.slot = QSpinBox()
        self.slot.setRange(1, 16)
        r.addWidget(self.slot)
        r.addStretch(1)
        self.c_rete.aggiungi(r)
        self.c_rete.bottoni((L("Applica", "Apply"), self._rete, True))
        # --- the cluster -----------------------------------------------
        # ⚠️ THE CLUSTER DOES NOT MAKE THINGS FASTER. Measured between .32 and
        # .40 on 12/09/2026: a model that fits in one board loses 35% when split
        # (35,7 against 23,3 tokens per second), because every boundary between
        # layers is a trip over the network. It is for running what does not run
        # alone: the 27B at Q6 does not even load on one board, on two it does
        # 7,6 tokens per second. The card text says so, because it is the first
        # thing one must know before turning it on.
        self.c_cluster = Scheda(L("Cluster", "Cluster"), L(
            "Più schede BC-250 che si dividono un modello troppo grande per una "
            "sola. NON va più veloce: la rete costa. Serve per i modelli che "
            "su una scheda non entrano.",
            "Several BC-250 boards sharing a model too large for one. It is NOT "
            "faster: the network costs. It is for models that do not fit on a "
            "single board."))
        self.cluster = Cluster()
        self.c_cluster.aggiungi(self.cluster)

        # the panel to add one, closed until needed
        self.w_agg = QWidget()
        ag = QVBoxLayout(self.w_agg)
        ag.setContentsMargins(0, 6, 0, 0)
        ag.setSpacing(6)
        r = QHBoxLayout()
        self.cl_ip = QLineEdit()
        self.cl_ip.setPlaceholderText(L("indirizzo, es. 192.168.1.40", "address, e.g. 192.168.1.40"))
        r.addWidget(self.cl_ip, 2)
        self.cl_utente = QLineEdit("root")
        self.cl_utente.setPlaceholderText(L("utente", "user"))
        r.addWidget(self.cl_utente, 1)
        ag.addLayout(r)
        r = QHBoxLayout()
        self.cl_pw = QLineEdit()
        self.cl_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.cl_pw.setPlaceholderText(L("password (serve una volta sola)",
                                        "password (needed once)"))
        r.addWidget(self.cl_pw, 2)
        b = QPushButton(L("Aggiungi", "Add"))
        b.setObjectName("primario")
        b.clicked.connect(self._cluster_aggiungi)
        r.addWidget(b)
        ag.addLayout(r)
        r = QHBoxLayout()
        self.cl_quale = QComboBox()
        r.addWidget(self.cl_quale, 1)
        self.b_togli = QPushButton(L("Togli dal cluster", "Take out of the cluster"))
        self.b_togli.clicked.connect(self._cluster_togli)
        r.addWidget(self.b_togli)
        self.w_togli = QWidget()
        r.setContentsMargins(0, 0, 0, 0)
        self.w_togli.setLayout(r)
        self.w_togli.hide()
        ag.addWidget(self.w_togli)
        self.w_agg.hide()
        self.c_cluster.aggiungi(self.w_agg)

        # outside the panel: starting and stopping the nodes answer here too, and
        # with the panel closed the answer was never seen
        self.cl_esito = QLabel("")
        self.cl_esito.setWordWrap(True)
        self.cl_esito.setStyleSheet("color: %s;" % TESTO_3)
        self.c_cluster.aggiungi(self.cl_esito)

        self.c_cluster.bottoni(
            (L("Aggiungi o togli", "Add or remove"),
             lambda: self.w_agg.setVisible(not self.w_agg.isVisible()), False),
            (L("Accendi i nodi", "Start the nodes"), self._cluster_avvia, False),
            (L("Spegni i nodi", "Stop the nodes"), self._cluster_ferma, False))
        v.addWidget(self.c_cluster)

        v.addWidget(griglia_schede(self.c_modelli, self.c_chat, self.c_rete, colonne=3))

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(200)
        self.log.hide()
        v.addWidget(self.log)
        v.addStretch(1)
        self._hw()
        self._rete_leggi()

    def attiva(self):
        super().attiva()
        self._giro = 0

    # ---- readings
    def _hw(self):
        d = _drm()
        vt = _int(os.path.join(d, "mem_info_vram_total")) if d else None
        vu = _int(os.path.join(d, "mem_info_vram_used")) if d else None
        gt = _int(os.path.join(d, "mem_info_gtt_total")) if d else None
        gu = _int(os.path.join(d, "mem_info_gtt_used")) if d else None
        m = meminfo()
        self.r_vram.setText("%s %s / %s" % (gb((vt or 0) - (vu or 0)), L("libera", "free"), gb(vt)) if vt else L("n/d", "n/a"))
        self.r_gtt.setText("%s %s / %s" % (gb(gu), L("usato", "used"), gb(gt)) if gt else L("n/d", "n/a"))
        self.r_ram.setText("%s %s / %s" % (gb(m.get("MemAvailable")), L("libera", "free"), gb(m.get("MemTotal"))))
        self.r_swap.setText(L("%s libera / %s", "%s free / %s") % (gb(m.get("SwapFree")), gb(m.get("SwapTotal"))) if m.get("SwapTotal") else L("nessuno", "none"))
        # on the board the one the models are checked against, elsewhere what the GPU can reach
        self.r_budget.setText(gb(ai_fit.largest() or (vt or 0) + (gt or 0)) if (vt and gt) else "—")
        if not getattr(self, "_gtt_pronto", False):
            cur, leva = gtt_richiesto()
            # the same limit as skillfish-gtt, which refuses what goes over it:
            # all but the last GB, in units of 1024
            self.gtt.setMaximum(max(1, min(60, (int(m.get("MemTotal", 14e9)) // 1048576 - 1024) // 1024)))
            if cur is not None:
                self.gtt.setValue(max(1, min(self.gtt.maximum(), round(cur / 1024))))
                self.gtt_et.setText("%d GB" % self.gtt.value())
            else:
                self.gtt.setEnabled(False)
            self._gtt_pronto = True

    def _rete_leggi(self):
        d = leggi_default()
        self.lan.setChecked(d["bind"] not in ("127.0.0.1", "localhost", "::1"))
        self.slot.setValue(d["parallel"])
        self.r_indirizzo.setText("http://%s:%d" % (ip_locale() if self.lan.isChecked() else "127.0.0.1", PORTA))

    def aggiorna(self):
        if self.occupato:
            return
        self._hw()
        inst = os.path.exists(UNSLOTH_BIN) and os.path.exists(BIN_UTENTE)
        rc, out, _ = sh("systemctl is-active %s; systemctl is-enabled %s" % (UNSLOTH_SVC, UNSLOTH_SVC), 8)
        righe = out.split()
        on = bool(righe) and righe[0] == "active"
        self.acceso.blockSignals(True)
        self.acceso.setChecked(on)
        self.acceso.setEnabled(inst)
        self.acceso.blockSignals(False)
        self.autostart.blockSignals(True)
        self.autostart.setChecked(len(righe) > 1 and righe[1] == "enabled")
        self.autostart.setEnabled(inst)
        self.autostart.blockSignals(False)
        self.b_aggiorna.setText(L("Aggiorna", "Update") if inst else L("Installa", "Install"))
        self.b_apri.setEnabled(on)
        self.b_reset.setVisible(inst)
        # without the engine the button to press is Install
        if self.b_aggiorna.objectName() != ("" if inst else "primario"):
            self.b_aggiorna.setObjectName("" if inst else "primario")
            self.b_aggiorna.style().unpolish(self.b_aggiorna)
            self.b_aggiorna.style().polish(self.b_aggiorna)
        if not inst:
            self.b_stato.setText(L("non installato", "not installed"))
            self.b_stato.tono("quieto")
            self.r_versione.setText("—")
        elif on:
            self.b_stato.setText(L("acceso", "on"))
            self.b_stato.tono("bene")
        else:
            self.b_stato.setText(L("spento: GPU libera per i giochi", "off: GPU free for games"))
            self.b_stato.tono("quieto")
        self.attivo = on
        self._accesso(on)
        # Studio's own API, off the GUI thread and not on every tick
        if on and self._giro % 6 == 0:
            in_sfondo(self._leggi_studio, self._studio_letto, self)
        if on and self.barra.isVisible() and self._giro % 1 == 0:
            in_sfondo(self._leggi_download, self._download_letto, self)
        # ⚠️ The cluster is re-read in the loop, not only at opening. The first
        # version read it once in the constructor: at that point the helper is
        # not authenticated yet (pkexec still has to ask for the password), the
        # answer is an error and the chart stayed at zero boards forever.
        # Every five turns: telemetry goes over ssh and a powered-off board
        # costs an eight-second wait, which you do not want every second.
        if self._giro % 5 == 0:
            self._cluster_leggi()
            self._llama_leggi()
        self._giro += 1

    def _accesso(self, on):
        # Off the GUI thread: while it loads a model Studio can take seconds, and
        # the window stood still for as long, every five.
        if on and not self._accesso_chiesto:
            self._accesso_chiesto = True
            in_sfondo(lambda: studio("/api/auth/status", t=3) or {}, self._accesso_letto, self)
        elif not on:
            self._accesso_st = None
        self._accesso_mostra(on)

    def _accesso_letto(self, st):
        self._accesso_chiesto = False
        if self.attivo:
            self._accesso_st = st
            self._accesso_mostra(True)

    def _accesso_mostra(self, on):
        st = self._accesso_st
        primo = bool(st and st.get("requires_password_change"))
        self.w_primo.setVisible(on and primo and bool(bootstrap_password()))
        self.w_chiave.setVisible(on and st is not None and not primo and not self.chiave)
        self.b_togli_chiave.setVisible(bool(self.chiave))
        if self.chiave:
            self.r_chiave.setText(L("impostata", "set") + " (%s…)" % self.chiave[:14])
        elif on and primo:
            self.r_chiave.setText(L("dopo il primo accesso", "after the first sign-in"))
        elif getattr(self, "_chiave_morta", False):
            self.r_chiave.setText(L("non vale più", "no longer valid"))
        else:
            self.r_chiave.setText(L("manca", "missing"))
        if st:
            self.r_utente.setText(st.get("default_username") or "unsloth")

    def _leggi_studio(self):
        k = self.chiave
        out = {"chiave": k,
               "agg": studio("/api/studio/update-status", key=k, t=6) if k else None,
               "backend": studio("/api/llama/backend", key=k, t=6) if k else None,
               "v1": studio("/v1/models", key=k, t=6) if k else None,
               "cache": studio("/api/hub/cached-gguf", key=k, t=8) if k else None}
        if not k or not out["agg"] or out["agg"].get("_errore"):
            rc, ver, _ = sh("%s --version" % BIN_UTENTE, 20) if os.path.exists(BIN_UTENTE) else (1, "", "")
            out["ver"] = ver.split()[-1] if ver else ""
        return out

    def _studio_letto(self, r):
        # The four reads take up to 26 seconds: a key set or removed meanwhile makes this
        # answer an old one. A late 401 about the old key used to wipe the new one.
        if r.get("chiave", self.chiave) != self.chiave:
            return
        agg = r.get("agg") or {}
        if agg.get("current_version"):
            v = agg["current_version"]
            if agg.get("update_available") and agg.get("latest_version"):
                v += "  →  %s %s" % (agg["latest_version"], L("disponibile", "available"))
            self.r_versione.setText(v)
        elif r.get("ver"):
            self.r_versione.setText(r["ver"])
        elif not self.chiave:
            self.r_versione.setText(L("serve la chiave", "needs the key"))
        be = r.get("backend") or {}
        if be.get("backend"):
            self.r_backend.setText("llama.cpp %s (%s)" % (be["backend"], be.get("installed_tag") or ""))
        v1 = r.get("v1") or {}
        # ⚠️ 401 = the key has been revoked (usually by a password reset, even
        # one done from elsewhere). Without this check the page stays silent:
        # empty cards, "no model downloaded" with the models on disk, and the
        # key row saying "set".
        if isinstance(v1, dict) and v1.get("_errore") in (401, 403):
            self.chiave = ""
            salva_chiave("")
            self._chiave_morta = True
            self.r_backend.setText("—")
            self.modelli = []
            self.modello.clear()
            self._riempi_modelli([], [])
            return
        # ⚠️ Only a successful read with a key in hand clears the flag. Always
        # clearing it made it vanish on the next turn, when the revoked key had
        # already been removed and the 401 no longer came: the message lasted
        # six seconds and then an innocent "no model downloaded" came back.
        if self.chiave:
            self._chiave_morta = False
        dati = [m for m in v1.get("data", []) if m.get("id")]
        ids = sorted(m["id"] for m in dati)
        if ids != self.modelli:
            self.modelli = ids
            cur = self.modello.currentText()
            self.modello.clear()
            self.modello.addItems(ids)
            if cur in ids:
                self.modello.setCurrentText(cur)
        cache = r.get("cache") or {}
        self._riempi_modelli(dati, cache.get("cached") or [])

    def _riempi_modelli(self, dati, repos):
        """/v1/models says what can be served (and what is loaded), the Hub
        cache says how big each repository is on disk."""
        dimensioni = {rp.get("repo_id"): rp.get("size_bytes") for rp in repos}
        # What the Hub does not know, the disk does.
        sul_disco = _gguf_sul_disco(rinfresca=True)
        righe = []
        massimo = ai_fit.largest()
        for m in sorted(dati, key=lambda x: x["id"]):
            q = m.get("quant") or quant_dal_nome(m["id"])
            if m.get("loaded"):
                q += ("  ·  " if q else "") + L("in memoria", "loaded")
            peso = dimensioni.get(m["id"]) or sul_disco.get(m["id"])
            # only for a single file: a repository counts all its versions together
            no = massimo and sul_disco.get(m["id"], 0) > massimo
            righe.append((m["id"], q, dim(peso) + (" · " + L("troppo grande", "too large") if no else "")))
        self.tab.setRowCount(len(righe))
        for i, (a, b, c) in enumerate(righe):
            for j, t in enumerate((a, b, c)):
                it = QTableWidgetItem(t)
                if j:
                    it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tab.setItem(i, j, it)
        if not righe:
            self.tab.setRowCount(1)
            if getattr(self, "_chiave_morta", False):
                vuoto = L("la chiave API non vale più: rientra con la password",
                          "the API key is no longer valid: sign in again")
            elif not self.chiave:
                vuoto = L("serve la chiave API: entra qui sopra",
                          "the API key is missing: sign in above")
            else:
                vuoto = L("nessun modello scaricato", "no model downloaded")
            self.tab.setItem(0, 0, QTableWidgetItem(vuoto))
            self.tab.setSpan(0, 0, 1, 3)
        else:
            self.tab.clearSpans()

    def _modelli(self, ora=False):
        if self.attivo:
            in_sfondo(self._leggi_studio, self._studio_letto, self)

    # ---- engine
    def _servizio(self, azione):
        """Off the GUI thread: stopping an engine with a model loaded takes up to a
        minute and a half, and the window looked dead all that time."""
        self.occupato = True
        self.acceso.setEnabled(False)
        self.autostart.setEnabled(False)

        def fatto(r):
            self.occupato = False
            if not r.get("ok"):
                self.toast(r.get("err") or L("non riuscito", "failed"))
            self.aggiorna()
        # insisti: a click, so a prompt cancelled earlier must not answer for it (#109)
        in_sfondo(lambda: self.demone.cmd(cmd="servizio", insisti=True, azione=azione, unit=UNSLOTH_SVC), fatto, self)

    def _accendi(self, on):
        self._servizio("start" if on else "stop")

    def _autostart(self, on):
        self._servizio("enable" if on else "disable")

    def _aggiorna(self):
        if self._agg is not None:
            return
        if os.path.exists(BIN_UTENTE):
            if QMessageBox.question(self, "AI", L("Rilancio l'installatore ufficiale di Unsloth (qualche GB, il motore si riavvia)?",
                                                  "Rerun the official Unsloth installer (a few GB, the engine restarts)?")) != QMessageBox.StandardButton.Yes:
                return
        self.log.clear()
        self.log.show()
        self.log.appendPlainText(L("Scarico Unsloth Studio (backend Vulkan)…", "Downloading Unsloth Studio (Vulkan backend)…"))
        self._agg = Aggiornatore(self)
        self._agg.riga.connect(self.log.appendPlainText)
        self._agg.fine.connect(self._aggiornato)
        self._agg.start()

    def _aggiornato(self, rc):
        self._agg = None
        self.log.appendPlainText(L("Fatto.", "Done.") if rc == 0 else L("Non riuscito (uscita %d).", "Failed (exit %d).") % rc)
        self._giro = 0
        self.aggiorna()

    # ---- access
    def _primo_accesso(self):
        p1, p2 = self.pw1.text(), self.pw2.text()
        if len(p1) < 8:
            self.toast(L("Almeno 8 caratteri.", "At least 8 characters."))
            return
        if p1 != p2:
            self.toast(L("Le due password non coincidono.", "The two passwords do not match."))
            return
        self.occupato = True
        in_sfondo(lambda: primo_accesso(p1), self._chiave_arrivata, self)

    def _crea_chiave(self):
        pw = self.pw_studio.text()
        if not pw:
            return
        self.occupato = True
        in_sfondo(lambda: crea_chiave(pw), self._chiave_arrivata, self)

    def _chiave_arrivata(self, r):
        self.occupato = False
        k, err = r if isinstance(r, tuple) else (None, str(r))
        if not k:
            self.toast(err or L("non riuscito", "failed"), 6)
            return
        self.pw1.clear()
        self.pw2.clear()
        self.pw_studio.clear()
        self._imposta_chiave(k)
        self.toast(L("Chiave creata e salvata.", "Key created and saved."))

    def _salva_chiave(self):
        k = self.chiave_in.text().strip()
        if not k.startswith("sk-"):
            self.toast(L("Una chiave di Studio comincia con sk-.", "A Studio key starts with sk-."))
            return
        self.chiave_in.clear()
        self._imposta_chiave(k)
        self.toast(L("Chiave salvata.", "Key saved."))

    def _imposta_chiave(self, k):
        salva_chiave(k)
        self.chiave = k
        # the Remote Manager reads its own copy, written by root
        self.demone.cmd(cmd="unsloth-key-set", key=k)
        self._giro = 0
        self.aggiorna()

    def _llama_leggi(self):
        """The chosen level and the models on disk.

        ⚠️ Read without root: skillfish-llama looks at a file in /etc and at the
        model folder, and both are readable. Going through the helper would mean
        a password prompt just to show a drop-down.
        """
        import json as _json
        if not os.path.exists(LLAMA):
            return
        rc, out, _ = sh("%s conf" % LLAMA, 10)
        try:
            c = _json.loads(out or "{}")
        except ValueError:
            return
        rc, out, _ = sh("%s modelli" % LLAMA, 20)
        try:
            elenco = (_json.loads(out or "{}") or {}).get("modelli") or []
        except ValueError:
            elenco = []

        self.livello.blockSignals(True)
        i = self.livello.findData(c.get("livello") or "studio")
        self.livello.setCurrentIndex(max(0, i))
        self.livello.blockSignals(False)

        self.modello_motore.blockSignals(True)
        # With no model the list holds one line saying so, whose data is "":
        # compared against a bare [] it would never be written in the first place.
        attesi = [m["file"] for m in elenco] or [""]
        if [self.modello_motore.itemData(i) for i in range(self.modello_motore.count())] != attesi:
            self.modello_motore.clear()
            for m in elenco:
                self.modello_motore.addItem("%s  (%s%s)" % (
                    m["nome"], dim(m["byte"]), "" if m.get("fits", True) else ", " + L(
                        "troppo grande", "too large")), m["file"])
            if not elenco:
                # Issue #105: an empty drop-down looked like the page had not
                # loaded, and the engine then had nothing to start.
                self.modello_motore.addItem(L(
                    "Nessun modello sul disco: scaricane uno da Studio o copia un .gguf in ~/modelli",
                    "No model on the disk: download one from Studio or copy a .gguf into ~/modelli"), "")
        scelto = c.get("modello") or ""
        i = self.modello_motore.findData(scelto)
        if i < 0 and scelto and os.path.exists(scelto):
            # written by hand in ai-mode.json, from a folder that is not looked in:
            # shown, or the next change on this page would save another in its place
            self.modello_motore.addItem(os.path.basename(scelto)[:-5], scelto)
            i = self.modello_motore.count() - 1
        if i >= 0:
            self.modello_motore.setCurrentIndex(i)
        self.modello_motore.blockSignals(False)
        self.w_modello_motore.setVisible((c.get("livello") or "studio") != "studio")
        self.contesto.blockSignals(True)
        context = c.get("contesto", 8192)
        if isinstance(context, int) and context > 0 and self.contesto.findData(context) < 0:
            # written by hand in ai-mode.json: shown as it is, or the next change
            # on this page would save another one in its place
            self.contesto.addItem("%dk" % (context // 1024) if context % 1024 == 0 else str(context), context)
        self.contesto.setCurrentIndex(max(0, self.contesto.findData(context)))
        self.contesto.blockSignals(False)
        self.w_contesto.setVisible((c.get("livello") or "studio") != "studio")
        self.con_mtp = {m["file"] for m in elenco if m.get("mtp")}
        self.per_codice.blockSignals(True)
        self.per_codice.setChecked(bool(c.get("code")))
        self.per_codice.blockSignals(False)
        self.per_codice.setVisible((c.get("livello") or "studio") != "studio"
                                   and self.modello_motore.currentData() in self.con_mtp)
        self.puo_ricordare = bool(c.get("can_remember"))
        self.ricorda.blockSignals(True)
        self.ricorda.setChecked(bool(c.get("remember")))
        self.ricorda.blockSignals(False)
        self.ricorda.setVisible((c.get("livello") or "studio") != "studio"
                                and (self.puo_ricordare or self.ricorda.isChecked()))
        self.con_chiave = bool(c.get("key", True))
        self.senza_chiave.setVisible(self.livello.currentData() != "studio" and not self.con_chiave)

    def _livello_scelto(self):
        liv = self.livello.currentData() or "studio"
        mod = self.modello_motore.currentData() or ""
        self.w_modello_motore.setVisible(liv != "studio")
        self.w_contesto.setVisible(liv != "studio")
        self.per_codice.setVisible(liv != "studio" and mod in getattr(self, "con_mtp", ()))
        self.ricorda.setVisible(liv != "studio" and (getattr(self, "puo_ricordare", False) or self.ricorda.isChecked()))
        self.senza_chiave.setVisible(liv != "studio" and not getattr(self, "con_chiave", True))
        r = self.demone.cmd(cmd="ai-livello", livello=liv, modello=mod,
                            contesto=self.contesto.currentData(), code=self.per_codice.isChecked(),
                            remember=self.ricorda.isChecked(),
                            insisti=True)
        if not r.get("ok"):
            self.toast(r.get("errore") or r.get("err") or L("non riuscito", "failed"))

    def _ai_mode(self):
        """Shuts down the desktop to leave the memory to the model.

        ⚠️ From here it can only be turned ON. Turning it off would take a window
        that, a second later, no longer exists: the way back is from the Remote
        Manager on another computer, or from ssh. Saying so first is the only
        honest thing to do.
        """
        testo = (L("Spengo il desktop?\n\n"
                  "Si chiude tutto quello che hai aperto, senza salvare, e "
                  "liberi circa mezzo giga per il modello. Lo schermo diventa "
                  "nero.\n\n"
                  "Per tornare al desktop: dal Remote Manager di un altro "
                  "computer, oppure `skillfish-ai-mode off` da ssh.",
                  "Shut the desktop down?\n\n"
                  "Everything you have open closes without saving, and about "
                  "half a gigabyte goes to the model. The screen goes "
                  "black.\n\n"
                  "To come back: from the Remote Manager on another computer, "
                  "or `skillfish-ai-mode off` over ssh."))
        if (self.livello.currentData() or "studio") == "studio" and not self.acceso.isChecked():
            testo += "\n\n" + L(
                "Attenzione: il livello scelto è «Studio acceso», ma Unsloth Studio è spento. Spento il desktop, nessun modello risponde: accendilo prima, o scegli un livello con il solo motore.",
                "Careful: the level chosen is “Studio on”, but Unsloth Studio is off. With the desktop off no model will answer: turn it on first, or choose a level with the engine alone.")
        rete = rete_della_sessione()
        if rete:
            testo += "\n\n" + L(
                "Attenzione: la rete «%s» è salvata solo per il tuo utente. Con il "
                "desktop si spegne anche lei, e la scheda non si raggiunge più. Prima, "
                "nelle connessioni di rete, spunta «Tutti gli utenti possono collegarsi».",
                "Careful: the network “%s” is saved for your user only. It goes down "
                "with the desktop, and the board can no longer be reached. First, in the "
                "network connections, tick “All users may connect to this network”.") % rete
        if QMessageBox.question(self, L("Modalità AI", "AI mode"), testo) != QMessageBox.StandardButton.Yes:
            return
        # ⚠️ Look at the answer. It used to be thrown away: if the helper did not
        # start (password cancelled) the button did nothing and said nothing,
        # and that is exactly how the fault reached the people using the machine.
        r = self.demone.cmd(cmd="ai-mode", azione="on", insisti=True)
        if not r.get("ok"):
            QMessageBox.warning(self, L("Modalità AI", "AI mode"),
                                r.get("errore") or r.get("err") or L(
                                    "non ci sono riuscito", "could not do it"))
            return
        # If the desktop is still up after the answer, something did not work:
        # better say so than leave a button that looks dead.
        if not r.get("attiva"):
            QMessageBox.warning(self, L("Modalità AI", "AI mode"), L(
                "La modalità AI non si è accesa. Da ssh: "
                "`skillfish-ai-mode on` dice perché.",
                "AI mode did not come on. Over ssh, `skillfish-ai-mode on` "
                "says why."))

    def _cluster_leggi(self):
        """The telemetry of all the boards, read from /run.

        ⚠️ NOT through the helper. Asking root for telemetry means pkexec, i.e. a
        password: the box stayed empty until the user typed it for some other
        reason, and it said "0 boards" with two boards on and working (seen on
        the .32 on 12/09/2026). skillfish-cluster.service does the collection
        and leaves the result in a file everyone can read.
        """
        try:
            with open(CLUSTER_STATO, encoding="utf-8") as f:
                dati = json.load(f)
        except (OSError, ValueError):
            # No board, no service, no file: the picture says "no board", also
            # after the last one was taken out.
            dati = {"schede": []}
        self.cluster.aggiorna(dati)
        altre = [(s.get("nome") or s["ip"], s["ip"]) for s in dati.get("schede") or []
                 if s.get("ip") and not s.get("locale")]
        if [self.cl_quale.itemData(i) for i in range(self.cl_quale.count())] != [ip for _, ip in altre]:
            self.cl_quale.clear()
            for nome, ip in altre:
                self.cl_quale.addItem("%s  (%s)" % (nome, ip) if nome != ip else ip, ip)
        self.w_togli.setVisible(bool(altre))

    def _cluster_togli(self):
        ip = self.cl_quale.currentData()
        if not ip or QMessageBox.question(self, "Cluster", L(
                "Tolgo %s dal cluster? Il suo nodo si ferma e la nostra chiave viene cancellata da lì.",
                "Take %s out of the cluster? Its node stops and our key is deleted from there.")
                % ip) != QMessageBox.StandardButton.Yes:
            return
        self.cl_esito.setText(L("un momento...", "a moment..."))
        in_sfondo(lambda: self.demone.cmd(cmd="cluster", azione="togli", insisti=True, ip=ip),
                  lambda r: self._cluster_tolta(r, ip), self)

    def _cluster_tolta(self, r, ip):
        if not r.get("ok"):
            self.cl_esito.setText(r.get("errore") or r.get("err") or L("non riuscito", "failed"))
        elif r.get("pulita"):
            self.cl_esito.setText(L("%s tolta dal cluster.", "%s taken out of the cluster.") % ip)
        else:
            self.cl_esito.setText(L(
                "%s tolta dall'elenco, ma non ha risposto: là il nodo può essere ancora acceso, e la nostra chiave c'è ancora.",
                "%s taken off the list, but it did not answer: the node there may still be running, and our key is still in place.") % ip)
        self._cluster_leggi()

    def _cluster_aggiungi(self):
        ip = self.cl_ip.text().strip()
        if not ip:
            return
        self.cl_esito.setText(L("controllo...", "checking..."))
        ut = self.cl_utente.text().strip() or "root"
        pw = self.cl_pw.text()
        in_sfondo(lambda: self.demone.cmd(cmd="cluster", azione="aggiungi", insisti=True,
                                          ip=ip, utente=ut, password=pw),
                  self._cluster_aggiunta, self)

    def _cluster_aggiunta(self, r):
        # ⚠️ The password is cleared from the field RIGHT AWAY: it was needed to
        # set the key, from now on it is of no use and must not stay on screen.
        self.cl_pw.clear()
        passi = r.get("passi") or []
        righe = []
        for x in passi:
            segno = "ok" if x.get("ok") else "no"
            nota = (" - " + in_words(x["nota"])) if x.get("nota") else ""
            righe.append("%s  %s%s" % (segno, in_words(x.get("passo", "")), nota))
        if not r.get("ok"):
            righe.append(in_words(r.get("errore") or "") or r.get("err") or L("non riuscito", "failed"))
        elif not r.get("ha_nodo"):
            righe.append(L(
                "La scheda è nell'elenco, ma il nodo RPC non c'è ancora: va "
                "installato su quella macchina in /opt/skillfish-rpc.",
                "The board is in the list, but the RPC node is not there yet: "
                "it has to be installed on that machine in /opt/skillfish-rpc."))
        self.cl_esito.setText("\n".join(x for x in righe if x))
        if r.get("ok"):
            self.cl_ip.clear()
        self._cluster_leggi()

    def _cluster_avvia(self):
        if QMessageBox.question(self, "Cluster", L(
                "Accendo i nodi? Il protocollo di llama.cpp non ha password: ogni nodo risponde "
                "solo all'indirizzo di questa scheda, ma chi sta sulla stessa rete e sa fingersi "
                "lei potrebbe usare quella GPU. Fallo solo su una rete di casa tua, e spegnili "
                "quando hai finito.",
                "Start the nodes? The protocol of llama.cpp has no password: each node answers "
                "only to the address of this board, but whoever is on the same network and can "
                "pretend to be it could use that GPU. Do it only on a network of your own, and "
                "stop them when you are done.")) != QMessageBox.StandardButton.Yes:
            return
        self.cl_esito.setText(L("un momento... dopo un aggiornamento di llama.cpp il nodo va "
                                "ricompilato, e ci vogliono alcuni minuti",
                                "a moment... after an update of llama.cpp the node has to be "
                                "built again, and that takes a few minutes"))
        in_sfondo(lambda: self.demone.cmd(cmd="cluster", azione="avvia", insisti=True),
                  lambda r: self._cluster_esito(r, True), self)

    def _cluster_ferma(self):
        in_sfondo(lambda: self.demone.cmd(cmd="cluster", azione="ferma", insisti=True),
                  lambda r: self._cluster_esito(r, False), self)

    def _cluster_esito(self, r, acceso):
        if not r.get("ok"):
            ferme = ["%s  %s" % (x.get("ip"), in_words(x.get("nota") or ""))
                     for x in r.get("schede") or [] if not x.get("ok")]
            self.cl_esito.setText(L("non riuscito su: %s", "failed on: %s") % "\n".join(ferme) if ferme
                                  else r.get("errore") or r.get("err") or L("non riuscito", "failed"))
            self._cluster_leggi()
            return
        quante = len(r.get("schede") or [])
        self.cl_esito.setText(
            (L("nodi accesi su %d schede", "nodes started on %d boards")
             if acceso else
             L("nodi spenti su %d schede", "nodes stopped on %d boards")) % quante)
        self._cluster_leggi()

    def _reset_password(self):
        """Rotates the Studio password and shows it only once.

        ⚠️ Ask for confirmation first: rotating it throws out whoever was logged
        in, and preview links already shared stay valid (they have to be
        regenerated from Studio's settings).
        """
        # The user of the machine chooses the password. Left empty, the random
        # one generated by Studio is used, and gets copied.
        d = QDialog(self)
        d.setWindowTitle(L("Password di Studio", "Studio password"))
        g = QVBoxLayout(d)
        t = QLabel(L("Scegli la password nuova per Unsloth Studio (utente "
                     "unsloth).\n\nQuella di adesso smette di funzionare "
                     "subito e chi sta usando Studio viene scollegato.\n"
                     "Lascia vuoto per farne generare una a caso.",
                     "Choose the new password for Unsloth Studio (user "
                     "unsloth).\n\nThe current one stops working right away "
                     "and anyone using Studio is signed out.\n"
                     "Leave empty to have a random one generated."))
        t.setWordWrap(True)
        g.addWidget(t)
        p1 = QLineEdit(); p1.setEchoMode(QLineEdit.EchoMode.Password)
        p1.setPlaceholderText(L("password nuova", "new password"))
        p2 = QLineEdit(); p2.setEchoMode(QLineEdit.EchoMode.Password)
        p2.setPlaceholderText(L("ripetila", "repeat it"))
        g.addWidget(p1); g.addWidget(p2)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                              | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(d.accept); bb.rejected.connect(d.reject)
        g.addWidget(bb)
        if d.exec() != QDialog.DialogCode.Accepted:
            return
        scelta = p1.text()
        if scelta and scelta != p2.text():
            QMessageBox.warning(self, "AI", L("le due password non coincidono",
                                              "the two passwords do not match"))
            return
        # ⚠️ In the background: reset, login retries and new key add up to more
        # than a minute, and a window that does not repaint for a minute gets
        # closed on the belief that it is stuck.
        self.b_reset.setEnabled(False)
        self.b_reset.setText(L("Cambio la password…", "Changing the password…"))
        in_sfondo(lambda: self.demone.cmd(cmd="unsloth-password-reset", scelta=scelta, insisti=True),
                  lambda r: self._reset_fatto(r, scelta), self)

    def _reset_fatto(self, r, scelta):
        self.b_reset.setEnabled(True)
        self.b_reset.setText(L("Reimposta la password", "Reset the password"))
        if r.get("chiave"):
            self.chiave = r["chiave"]
            salva_chiave(self.chiave)
            self._chiave_morta = False
        if not r.get("ok"):
            # ⚠️ `errore` is set by our function, `err` by the daemon when it is
            # the daemon that does not start (pkexec cancelled, no polkit agent).
            # Without the latter all you saw was a mute "I could not do it".
            QMessageBox.warning(self, "AI", r.get("errore") or r.get("err") or L(
                "non ci sono riuscito", "could not do it"))
            return
        nuova = r.get("password") or ""
        if r.get("scelta"):
            QMessageBox.information(self, "AI", L(
                "Fatto. Entra in Studio con l'utente unsloth e la password che "
                "hai scelto.",
                "Done. Sign in to Studio with user unsloth and the password "
                "you chose."))
            return
        if nuova and r.get("errore"):
            # The random one is valid, the chosen one is not: say how things
            # stand instead of pretending it worked.
            QMessageBox.warning(self, "AI", L(
                "La password è stata cambiata, ma NON in quella che hai "
                "scelto:\n\n%s\n\nUsa quella qui sotto.",
                "The password was changed, but NOT to the one you chose:"
                "\n\n%s\n\nUse the one below.") % r["errore"])
        if nuova:
            m = QMessageBox(self)
            m.setWindowTitle(L("Password di Studio", "Studio password"))
            m.setText(L("La password nuova è:\n\n%s\n\nUtente: unsloth",
                        "The new password is:\n\n%s\n\nUser: unsloth") % nuova)
            m.setInformativeText(L("Non la salviamo da nessuna parte.",
                                   "We do not store it anywhere."))
            # A button to copy it: nobody retypes thirty characters by hand.
            copia = m.addButton(L("Copia", "Copy"), QMessageBox.ButtonRole.ActionRole)
            m.addButton(QMessageBox.StandardButton.Ok)
            m.exec()
            if m.clickedButton() is copia:
                QApplication.clipboard().setText(nuova)
        else:
            QMessageBox.information(self, "AI", L(
                "Password cambiata, ma non sono riuscito a leggerla "
                "dall'uscita del comando:\n\n%s",
                "Password changed, but I could not read it from the command "
                "output:\n\n%s") % (r.get("uscita") or ""))

    def _togli_chiave(self):
        if QMessageBox.question(self, "AI", L("Dimentico la chiave qui e nel Remote Manager? In Studio resta valida.",
                                              "Forget the key here and in the Remote Manager? It stays valid in Studio.")) != QMessageBox.StandardButton.Yes:
            return
        salva_chiave("")
        self.chiave = ""
        self.demone.cmd(cmd="unsloth-key-set", key="")
        self.modelli = []
        self.modello.clear()
        self.aggiorna()

    # ---- memory
    def _gtt(self):
        mb = self.gtt.value() * 1024
        if QMessageBox.question(self, "GTT", L("Imposto %d GB e riavvio?", "Set %d GB and reboot?") % self.gtt.value()) != QMessageBox.StandardButton.Yes:
            return
        r = self.demone.cmd(cmd="gtt", mb=mb)
        if r.get("ok"):
            self.demone.cmd(cmd="riavvia")
        else:
            self.toast(r.get("out") or r.get("err") or "?")

    # ---- models
    def _cerca_hf(self):
        """Searches Hugging Face and fills the drop-down with the results."""
        q = self.cerca_txt.text().strip()
        if not q:
            return
        self.r_trovati.setText(L("cerco...", "searching..."))
        in_sfondo(lambda: cerca_hf(q), self._trovati_hf, self)

    def _trovati_hf(self, r):
        elenco, errore = r
        if errore:
            self.r_trovati.setText(errore)
            return
        # ⚠️ After a search show the FIRST RESULT, not what was there before. The
        # first version kept the previous value so as not to wipe what was being
        # typed: tried on the board, the drop-down did not change and the search
        # seemed to have done nothing.
        self.repo.clear()
        for rid, scar, like in elenco:
            # Downloads are the only useful clue to tell, among ten repositories
            # with the same name, which one people use.
            self.repo.addItem("%s   (%s ↓)" % (rid, dim_n(scar)), rid)
        self.r_trovati.setText(L("%d modelli", "%d models") % len(elenco))
        self.repo.setCurrentIndex(0)
        # and look up the first one's quantizations right away: it is the next
        # step, and doing it by hand would be an extra click for no reason.
        self._cerca_varianti()

    def _cerca_varianti(self):
        # ⚠️ The drop-down label has the download count appended: Unsloth gets
        # the bare id, which is in the item data.
        repo = (self.repo.currentData() or self.repo.currentText().split("   ")[0]).strip()
        if not repo or "/" not in repo:
            self.toast(L("Indica il repository come utente/nome.", "Give the repository as user/name."))
            return
        if not self.chiave or not self.attivo:
            self.toast(L("Serve il motore acceso e la chiave.", "Needs the engine on and the key."))
            return
        self.variante.clear()
        self.variante.addItem(L("cerco…", "looking up…"))
        self.b_scarica.setEnabled(False)
        in_sfondo(lambda: studio("/api/hub/gguf-variants?repo_id=" + urllib.request.quote(repo, safe=""), key=self.chiave, t=40),
                  self._varianti_lette, self)

    def _varianti_lette(self, r):
        self.variante.clear()
        vs = (r or {}).get("variants") or []
        self.varianti = vs
        if not vs:
            self.variante.addItem(perche(r, L("nessun GGUF trovato", "no GGUF found")))
            return
        for v in vs:
            self.variante.addItem("%s  ·  %s%s" % (v.get("quant") or v.get("filename"), dim(v.get("size_bytes")),
                                                   ("  ·  " + L("già scaricato", "already downloaded")) if v.get("downloaded") else ""))
        # the first Unsloth Dynamic 4-bit, or the first one that fits, is a sensible default
        for i, v in enumerate(vs):
            if (v.get("quant") or "").upper().startswith(("UD-Q4", "Q4_K_M")):
                self.variante.setCurrentIndex(i)
                break
        self.b_scarica.setEnabled(True)

    def _scarica(self):
        i = self.variante.currentIndex()
        if i < 0 or i >= len(self.varianti):
            return
        v = self.varianti[i]
        # ⚠️ The drop-down label has the download count appended: Unsloth gets
        # the bare id, which is in the item data.
        repo = (self.repo.currentData() or self.repo.currentText().split("   ")[0]).strip()
        self._dl_repo = repo
        self.b_scarica.setEnabled(False)
        self.barra.setValue(0)
        self.barra.setFormat("%s · %s" % (repo, v.get("quant") or ""))
        self.barra.show()
        in_sfondo(lambda: studio("/api/hub/download", {"repo_id": repo, "gguf_variant": v.get("quant")}, key=self.chiave, t=40),
                  self._scaricamento_avviato, self)

    def _scaricamento_avviato(self, r):
        if not r or not r.get("accepted", r.get("state") == "running"):
            self.barra.hide()
            self.b_scarica.setEnabled(True)
            self.toast(perche(r, L("Studio non ha accettato il download", "Studio did not accept the download")), 6)
            return
        self.toast(L("Download avviato.", "Download started."))
        self.timer.setInterval(2000)

    def _leggi_download(self):
        repo = getattr(self, "_dl_repo", "")
        return {"attivi": studio("/api/hub/active-downloads", key=self.chiave, t=6),
                "prog": studio("/api/hub/download-progress?repo_id=" + urllib.request.quote(repo, safe=""), key=self.chiave, t=6) if repo else None}

    def _download_letto(self, r):
        attivi = (r.get("attivi") or {}).get("downloads")
        if attivi is None:
            # Studio did not answer, or answered with an error: that says nothing
            # about the download. Ask again at the next round.
            return
        prog = r.get("prog") or {}
        pct = None
        tot = prog.get("expected_bytes") or prog.get("total_bytes")
        if prog.get("downloaded_bytes") and tot:
            pct = 100.0 * prog["downloaded_bytes"] / tot
        elif isinstance(prog.get("progress"), (int, float)):
            pct = float(prog["progress"]) * (100.0 if prog["progress"] <= 1 else 1.0)
        if pct is not None:
            self.barra.setValue(max(0, min(100, int(pct))))
        if not attivi:
            self.barra.hide()
            self.b_scarica.setEnabled(True)
            self.timer.setInterval(self.intervallo_ms)
            self.toast(L("Download finito.", "Download finished.") if pct is not None and pct >= 99 else
                       L("Studio non sta più scaricando: guarda nell'elenco se il modello c'è.",
                         "Studio is no longer downloading: check the list to see if the model is there."), 6)
            self._giro = 0
            self._modelli(True)

    # ---- chat
    def _nuova_chat(self):
        self.msgs = []
        self._libera()              # a reply still on its way belongs to the old one
        self.risposta.clear()
        self.r_velocita.setText("—")

    def _invia(self):
        q = self.domanda.text().strip()
        if not q or self._scrive:
            return                      # Enter, with an answer still on its way
        if not self.attivo or not self.chiave:
            self.toast(L("Serve il motore acceso e la chiave.", "Needs the engine on and the key."))
            return
        modello = self.modello.currentText().strip()
        if not modello:
            self.toast(L("Scarica un modello prima.", "Download a model first."))
            return
        self.domanda.clear()
        self.msgs.append({"role": "user", "content": q})
        self.risposta.appendPlainText("> " + q)
        self.risposta.appendPlainText("…")
        self._detto = ""
        self._scrive = ferma = threading.Event()
        self.b_invia.setText(L("Ferma", "Stop"))
        msgs, chiave, quale = list(self.msgs), self.chiave, self._chat

        def chiama():
            # thinking off: a quick test wants the answer, not the reasoning
            t0 = time.time()
            no = ai_fit.refusal(modello)
            if no:
                return {"err": troppo_grande(*no), "chat": quale}
            r = studio_apri("/v1/chat/completions",
                            {"model": modello, "messages": msgs, "stream": True,
                             "chat_template_kwargs": {"enable_thinking": False}}, key=chiave, t=600)
            if isinstance(r, dict):
                return {"r": r, "chat": quale}
            fine = {}
            with r:                     # closing it is what tells the engine to stop
                for p in chat_stream.pieces(r):
                    if ferma.is_set():
                        break
                    if "text" in p or "think" in p:
                        self.pezzo.emit(quale, p.get("text") or p.get("think"))
                    else:
                        fine = p
            return {"fine": fine, "s": time.time() - t0, "chat": quale}
        in_sfondo(chiama, self._risposta_arrivata, self)

    def _premuto(self):
        """The same button sends, and stops the answer that is coming."""
        if not self._scrive:
            self._invia()
            return
        self._libera()
        self._chiudi_risposta()

    def _libera(self):
        """No answer is awaited any more: the one on its way is told to stop, and what
        still comes from it is not ours."""
        if self._scrive:
            self._scrive.set()
        self._scrive = None
        self._chat += 1
        self.b_invia.setText(L("Invia", "Send"))

    def _scrivi(self, testo, al_posto=False):
        """Text at the end of the answers; the view follows only who is at the bottom."""
        barra = self.risposta.verticalScrollBar()
        in_fondo, dove = barra.value() >= barra.maximum() - 2, barra.value()
        cur = self.risposta.textCursor()
        cur.movePosition(QTextCursor.MoveOperation.End)
        if al_posto:                    # in the place of the waiting marker
            cur.select(QTextCursor.SelectionType.LineUnderCursor)
            cur.removeSelectedText()
        cur.insertText(testo)
        barra.setValue(barra.maximum() if in_fondo else dove)

    def _pezzo_arrivato(self, quale, testo):
        if quale != self._chat:
            return
        primo = not self._detto
        if primo:
            testo = testo.lstrip()      # many models start with an empty line
            if not testo:
                return
        self._detto += testo
        self._scrivi(testo, al_posto=primo)

    def _chiudi_risposta(self, perche_no=""):
        """The answer is over: whole, stopped or failed."""
        if self._detto:
            self.msgs.append({"role": "assistant", "content": self._detto})
            if perche_no:
                self._scrivi("\n⚠ " + perche_no)
        else:
            if self.msgs:
                self.msgs.pop()         # the question that got no answer
            self._scrivi(perche_no or "—", al_posto=True)
        self.risposta.appendPlainText("")

    def _risposta_arrivata(self, out):
        if out.get("chat", self._chat) != self._chat:
            return
        self._libera()
        fine = out.get("fine") or {}
        if fine.get("done"):
            self._chiudi_risposta("" if self._detto else L("nessuna risposta", "no reply"))
        elif fine.get("cut"):
            self._chiudi_risposta(L("La risposta si è interrotta: il motore AI si è fermato.",
                                    "The answer was cut short: the AI engine stopped."))
        else:
            self._chiudi_risposta(fine.get("error") or out.get("err") or
                                  perche(out.get("r"), L("nessuna risposta", "no reply")))
        if fine.get("speed"):
            self.r_velocita.setText("%d token · %.0f tok/s · %.1f s" % (fine["count"], fine["speed"], out["s"]))
        elif out.get("s"):
            self.r_velocita.setText("%.1f s" % out["s"])

    # ---- network
    def _rete(self):
        # the engine restarts, which can take a minute: off the GUI thread
        lan, slot = self.lan.isChecked(), self.slot.value()
        in_sfondo(lambda: self.demone.cmd(cmd="unsloth-conf-set", lan=lan, parallel=slot), self._rete_fatta, self)

    def _rete_fatta(self, r):
        if not r.get("ok"):
            self.toast(r.get("errore") or r.get("err") or L("non riuscito", "failed"), 8)
            self._rete_leggi()
            return
        self._rete_leggi()
        self.toast(L("Applicato; il motore è stato riavviato se era acceso.", "Applied; the engine was restarted if it was on."))

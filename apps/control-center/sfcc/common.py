# -*- coding: utf-8 -*-
"""Things every page needs: the language, the help button, small file helpers.

The translation rule of the project: Italian is written in the code as the
first argument of L(), English is the second and is also the key of the shared
dictionary in /usr/share/skillfish/i18n/<lang>.json. Anything not translated
falls back to English, never to Italian.
"""
import glob
import io
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, "/usr/share/skillfish")


def _lingua():
    val = (os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES")
           or os.environ.get("LANG") or os.environ.get("LANGUAGE") or "")
    v = val.lower()
    if v.startswith("it"):
        return "it"
    # "uk" is Ukrainian; "ua" is the country and turns up in hand-written locales.
    if v.startswith("ua"):
        return "uk"
    codice = v.replace("-", "_").split(".")[0].split("@")[0].split("_")[0].strip()
    if len(codice) == 2 and codice.isalpha():
        return codice
    return "en"


LANG = _lingua()

# The shared dictionary must never keep the window from opening.
try:
    from i18n import traduttore as _traduttore
    _TR = _traduttore(LANG)
except Exception:
    def _TR(en):
        return en


def L(it, en):
    """Italian from the code, anything else through the shared dictionary.

    Both strings must be constants: format AFTER translating, or the key
    looked up already contains the value and is never found.
    """
    return it if LANG == "it" else _TR(en)


# The "?" button shared by every SkillFishOS application. base and this package
# are different .debs, so the import is guarded: without it the explanation is
# shown as a tooltip and nothing else changes.
try:
    import aiuto
    Aiuto = aiuto.Aiuto
except Exception:
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QToolButton, QMessageBox

    class Aiuto(QToolButton):
        def __init__(self, testo, titolo="", parent=None):
            super().__init__(parent)
            self.setText("?")
            self.setToolTip(testo)
            self.setCursor(Qt.CursorShape.WhatsThisCursor)
            self._t, self._ti = testo, titolo
            self.clicked.connect(lambda: QMessageBox.information(
                self.window(), self._ti or L("Aiuto", "Help"), self._t))


# ---------------------------------------------------------------- paths
E_BC250 = "/usr/local/bin/skillfish-is-bc250"
ICONE = "/usr/share/icons/hicolor/256x256/apps"
ICONA = ICONE + "/skillfish-control-center.png"
HELPER = "/usr/local/bin/skillfish-cc-helper"
GOV_CONF = "/etc/skillfish-vf-governor.json"
GOV_BATTITO = "/run/skillfish-vf-governor.battito"
GOV_UNIT_FILE = "skillfish-vf-governor.service"
VENTOLA_STATO = "/run/skillfish/ventola.json"
VENTOLA_VECCHIA = 10        # seconds without a new reading: the service is not running
VENTOLA_CONF = "/etc/skillfish/ventola.json"
FREEZE_LOG = "/var/log/skillfish-freeze.log"
FREEZE_FLAG = "/run/skillfish-freeze-detected"
CU_STATO = "/run/skillfish/cu_active.json"
PROFILI_UTENTE = os.path.expanduser("~/.config/skillfish/profili.json")
PROFILI_SISTEMA = "/usr/share/skillfish/profili.json"
IMPOSTAZIONI = os.path.expanduser("~/.config/skillfish/control-center.json")


def e_bc250():
    """True on the board. The tools that talk to the SMU must not run elsewhere."""
    try:
        return subprocess.run([E_BC250], capture_output=True, timeout=5).returncode == 0
    except Exception:
        return False


def sh(cmd, t=30, **kw):
    """(rc, stdout, stderr) of a shell command that must never raise."""
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=t, **kw)
        return r.returncode, (r.stdout or "").strip(), (r.stderr or "").strip()
    except Exception as e:
        return 1, "", str(e)


def leggi_json(percorso, ripiego=None):
    try:
        with io.open(percorso, encoding="utf-8") as f:
            d = json.load(f)
        return d if d is not None else ripiego
    except (IOError, OSError, ValueError):
        return ripiego


def scrivi_json(percorso, dati):
    """Write a user-owned JSON file atomically (the settings, the profiles)."""
    os.makedirs(os.path.dirname(percorso), exist_ok=True)
    tmp = percorso + ".tmp"
    with io.open(tmp, "w", encoding="utf-8") as f:
        json.dump(dati, f, indent=1, ensure_ascii=False)
    os.replace(tmp, percorso)


def data_file(percorso):
    """When a file last changed, 0 when it is not there."""
    try:
        return os.stat(percorso).st_mtime_ns
    except OSError:
        return 0


def leggi_testo(percorso):
    try:
        with io.open(percorso, encoding="utf-8") as f:
            return f.read().strip()
    except (IOError, OSError):
        return ""


def governor_state():
    """"" when our governor is not installed, "off" when nobody turned it on (that is
    how a new installation starts), "on" when it is meant to run. Read from the files
    systemd keeps, because the Status page asks every second and a half."""
    if not any(os.path.exists(d + "/systemd/system/" + GOV_UNIT_FILE) for d in ("/usr/lib", "/lib", "/etc")):
        return ""
    return "on" if glob.glob("/etc/systemd/system/*.wants/" + GOV_UNIT_FILE) else "off"


def governor_badge(alive):
    """(text, tone) of the governor badge, the same on every page."""
    if alive:
        return L("governor attivo", "governor running"), "bene"
    state = governor_state()
    if state == "off":
        return L("governor spento", "governor off"), "quieto"
    if not state:
        return L("governor assente", "no governor"), "quieto"
    return L("governor fermo", "governor stopped"), "male"


def battito():
    """The governor heartbeat: (epoch, MHz, ceiling, degrees, watts, load) or None."""
    t = leggi_testo(GOV_BATTITO)
    try:
        p = t.split()
        return {"quando": float(p[0]), "mhz": int(p[1]), "tetto": int(p[2]),
                "gradi": int(p[3]), "watt": int(p[4]), "carico": int(p[5])}
    except (IndexError, ValueError):
        return None


def hwmon_valore(nome_chip, voce):
    """One hwmon reading by chip name, or None."""
    base = "/sys/class/hwmon"
    try:
        for h in sorted(os.listdir(base)):
            p = os.path.join(base, h)
            if leggi_testo(p + "/name") == nome_chip:
                v = leggi_testo(os.path.join(p, voce))
                return int(v) if v.lstrip("-").isdigit() else None
    except OSError:
        # chip gone or unreadable: fall through to the None below
        pass
    return None


def regulators():
    """What the voltage regulators of the BC-250 measure, {} where they cannot be
    read: the module comes with kernel 7.4.1. Degrees of the hottest one, volts that
    come in from the power supply, millivolts and amperes of the processor and
    amperes of the GPU."""
    chip = "bc250_vrm"
    vin = hwmon_valore(chip, "in0_input")
    if vin is None:
        return {}
    r = {"vin": vin / 1000.0, "cpu_mv": hwmon_valore(chip, "in1_input")}
    hot = [t for t in (hwmon_valore(chip, "temp1_input"), hwmon_valore(chip, "temp2_input")) if t]
    if hot:
        r["vrm_temp"] = max(hot) / 1000.0
    for key, n in (("cpu_a", 1), ("gpu_a", 2)):
        a = hwmon_valore(chip, "curr%d_input" % n)
        r[key] = None if a is None else a / 1000.0
    return r


def gradi_cpu():
    """The CPU temperature in thousandths of a degree, or None: k10temp on an
    AMD, coretemp on an Intel (its first reading is the whole package)."""
    for chip in ("k10temp", "coretemp", "zenpower"):
        v = hwmon_valore(chip, "temp1_input")
        if v is not None:
            return v
    return None


def ventola_viva():
    """What skillfish-fand publishes, or {} when it has stopped publishing.

    The file outlives the service: stopped during the session, it leaves its last
    readings behind, and drawing those shows a frozen temperature and a curve in
    charge as if they were current. The service writes about once a second."""
    try:
        if time.time() - os.stat(VENTOLA_STATO).st_mtime > VENTOLA_VECCHIA:
            return {}
    except OSError:
        return {}
    return leggi_json(VENTOLA_STATO, {})


def giri_ventola(stato=None):
    """The rpm of the first fan that turns, or None. `stato` is the file written
    by our fan service, which on the board knows more than hwmon does."""
    for s in (stato or {}).get("sensori") or []:
        if s.get("type") == "fan" and s.get("value"):
            return s["value"]
    base, fermo = "/sys/class/hwmon", None
    try:
        for h in sorted(os.listdir(base)):
            p = os.path.join(base, h)
            for f in sorted(os.listdir(p)):
                if f.startswith("fan") and f.endswith("_input"):
                    v = leggi_testo(os.path.join(p, f))
                    if v.isdigit() and int(v) > 0:
                        return int(v)
                    if v.isdigit():
                        fermo = 0
    except OSError:
        # no hwmon, or a chip that went away while being read
        pass
    return fermo


# The desktop themes the image can carry: name for skillfish-theme, the
# directory that says it is installed, the name to show.
TEMI = [("steampunk", "org.skillfish.steampunk", "Steampunk"),
        ("abyss", "org.skillfish.abyss", "Abyss"),
        ("coral", "org.skillfish.coral", "Coral"),
        ("medusa", "org.skillfish.medusa", "Medusa"),
        ("pearl", "org.skillfish.pearl", "Pearl")]
CMD_TEMA = "/usr/local/bin/skillfish-theme"


LOOKS = "/usr/share/plasma/look-and-feel"


def theme_picture(name, base=LOOKS):
    """The preview of a theme: the one Plasma shows in its settings."""
    return next((os.path.join(base, d, "contents/previews/preview.png") for n, d, _t in TEMI if n == name), "")


def temi_installati(base=LOOKS):
    """The themes that can be chosen here, as (name, label)."""
    if not os.path.exists(CMD_TEMA):
        return []
    return [(n, t) for n, d, t in TEMI if os.path.isdir(os.path.join(base, d))]


def versione_pacchetto(nome):
    rc, out, _ = sh("dpkg-query -W -f='${Version}' %s 2>/dev/null" % nome, 10)
    return out if rc == 0 else ""

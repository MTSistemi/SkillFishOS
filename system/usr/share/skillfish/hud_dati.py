# -*- coding: utf-8 -*-
u"""The HUD data, read once for everybody.

WHO USES IT
  - skillfish-hud-editor, the desktop window
  - skillfish-dashboardd, which serves the same page remotely

⚠️ WHY IT IS HERE AND NOT INSIDE THE APPLICATION.
The two roads must say the SAME thing. If the desktop configurator and the web one
each computed on their own which entries the machine can provide, at the first new
sensor one would say yes and the other no — and the user would have no way of
telling which one is right. A copy of the logic is a copy that diverges; it is
only a matter of when.

⚠️ NOTHING IS TRANSLATED HERE. Labels belong to whoever draws: the window has its
L(), the web page its dictionary. This module handles keys, which are the same
for everyone and in all languages.
"""
from __future__ import unicode_literals

import glob
import io
import json
import os
import subprocess

VAL = "/usr/local/bin/skillfish-hud-val"
GEN = "/usr/local/bin/skillfish-hud-config"

# The entries skillfish-hud-config can write. ⚠️ The keys are the same there, here
# and in the preferences file: changing one in only one place means a written
# order nobody understands.
CHIAVI = ["titolo", "kernel", "cpu", "barre", "gpu", "gpubar", "volt", "vrm",
          "vram", "ram", "fan", "disco", "rete", "uptime", "bluetooth"]

ORDINE_PREDEFINITO = ["titolo", "kernel", "cpu", "barre", "gpu", "gpubar",
                      "volt", "vram", "ram", "fan", "disco", "bluetooth"]

POSIZIONI = ["top_right", "top_left", "bottom_right", "bottom_left",
             "middle_right", "middle_left"]

# The entries that are always there: they do not depend on a sensor.
SEMPRE = ("titolo", "cpu", "barre", "ram", "disco", "uptime")


def val(chiave):
    u"""A value read by skillfish-hud-val, or an empty string if there is none."""
    try:
        p = subprocess.run([VAL, chiave], capture_output=True, text=True, timeout=6)
        v = (p.stdout or "").strip()
        return v if v and v not in ("?", "0") else ""
    except Exception:
        return ""


def c_e_util():
    u"""The GPU load exists as DATA even when it is zero.

    ⚠️ `val()` discards zero, because for almost every key zero means «I do not
    know». Not for load: an idle machine really is at zero percent. By looking at
    the value, the preview hid the GPU bar on an idle board while the real HUD
    showed it — that is, the preview said one thing and the screen another, the
    worst fault a preview can have. We look at the SOURCE, exactly as
    skillfish-hud-config does.
    """
    if os.path.exists("/run/skillfish-gpu-util"):
        return True
    return bool(glob.glob("/sys/class/drm/card[0-9]/device/gpu_busy_percent"))


def dati():
    u"""The real values of this machine, now."""
    d = {}
    for k in ("kernel", "cpu_temp", "gpu_freq", "gpu_temp", "gpu_util",
              "gpu_mv", "apu_power", "vrm", "vram", "vram_tot", "fan", "fan_all"):
        v = val(k)
        if v:
            d[k] = v
    try:
        with io.open("/proc/cpuinfo", encoding="utf-8") as f:
            mhz = [float(r.split(":")[1]) for r in f if r.startswith("cpu MHz")]
        d["cpu_mhz_g"] = "%.2f" % (max(mhz) / 1000.0) if mhz else "—"
        d["thread"] = len(mhz) or os.cpu_count() or 8
    except Exception:
        d["thread"] = os.cpu_count() or 8
    try:
        with io.open("/proc/loadavg", encoding="utf-8") as f:
            carico = float(f.read().split()[0])
        d["cpu_use"] = "%d" % min(100, carico / max(1, d["thread"]) * 100)
    except Exception:
        pass
    try:
        with io.open("/proc/meminfo", encoding="utf-8") as f:
            m = {}
            for r in f:
                p = r.split()
                if p[0][:-1] in ("MemTotal", "MemAvailable"):
                    m[p[0][:-1]] = int(p[1])
        tot, disp = m.get("MemTotal", 0), m.get("MemAvailable", 0)
        if tot:
            d["ram"] = "%.1f / %.1f GiB   %d%%" % ((tot - disp) / 1048576.0,
                                                   tot / 1048576.0,
                                                   (tot - disp) * 100 // tot)
    except Exception:
        pass
    try:
        s = os.statvfs("/")
        usati = (s.f_blocks - s.f_bfree) * s.f_frsize / 1073741824.0
        tot = s.f_blocks * s.f_frsize / 1073741824.0
        d["disco"] = "%.0f / %.0f GiB   %d%%" % (usati, tot, usati * 100 // max(1, tot))
    except Exception:
        pass
    try:
        with io.open("/proc/uptime", encoding="utf-8") as f:
            sec = float(f.read().split()[0])
        d["uptime"] = "%dd %dh" % (sec // 86400, (sec % 86400) // 3600)
    except Exception:
        pass
    d["gpu_util_c_e"] = c_e_util()
    d["rete"] = "0,0 ↓  0,0 ↑" if os.path.isdir("/sys/class/net") else ""
    try:
        d["bluetooth"] = bool(os.listdir("/sys/class/bluetooth"))
    except OSError:                          # no adapter, or just unplugged
        d["bluetooth"] = False
    return d


def disponibili(d=None):
    u"""Which entries this machine can really provide.

    ⚠️ The others stay SELECTABLE, just greyed out. They are off because the data
    is not there now — the fans are not visible until the Super-I/O driver is
    loaded, and a video card can be plugged in tomorrow. Removing them from the
    list would make the system look poorer than it is, and there would be no way
    to know where to look when the data appears.
    """
    if d is None:
        d = dati()
    c_e = {
        "kernel": bool(d.get("kernel")),
        "gpu": bool(d.get("gpu_freq") or d.get("gpu_temp") or d.get("gpu_util_c_e")),
        "gpubar": bool(d.get("gpu_util_c_e")),
        "volt": bool(d.get("gpu_mv") or d.get("apu_power")),
        "vrm": bool(d.get("vrm")),
        "vram": bool(d.get("vram") or d.get("vram_tot")),
        "fan": bool(d.get("fan") or d.get("fan_all")),
        "rete": bool(d.get("rete")),
        "bluetooth": bool(d.get("bluetooth")),
    }
    return dict((k, bool(c_e.get(k, True))) for k in CHIAVI)


# ------------------------------------------------------------- the preferences
def percorso_pref(home):
    return os.path.join(home, ".config", "skillfish", "hud.json")


def percorso_autostart(home):
    return os.path.join(home, ".config", "autostart", "skillfish-conky.desktop")


def leggi_pref(percorso):
    try:
        with io.open(percorso, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (IOError, OSError, ValueError):
        return {}


def acceso(percorso_auto):
    u"""Will the HUD start at the next login?

    We look at the autostart, not at whether conky is running now: whoever turns
    it off wants it to stay off after a reboot too, and whoever turns it on wants
    to find it again. `Hidden=true` is the standard's way of disabling an
    autostart without deleting the file — deleting it would mean no longer
    knowing how to put it back.
    """
    try:
        with io.open(percorso_auto, encoding="utf-8") as f:
            return "hidden=true" not in f.read().lower()
    except (IOError, OSError):
        return False


def normalizza(pref):
    u"""Makes preferences coming from outside safe.

    ⚠️ From the web page anything can arrive. Made-up keys, a position that does
    not exist, a width of three pixels: here only what skillfish-hud-config can
    write is kept, and the rest is thrown away. The generator only runs names
    matching one of its functions, but relying on a single check when there can
    be two is an odd choice to make.
    """
    voci = [v for v in (pref.get("voci") or []) if v in CHIAVI]
    pos = pref.get("posizione")
    def _int(chiave, minimo, massimo, quando_manca):
        try:
            return max(minimo, min(massimo, int(pref.get(chiave, quando_manca))))
        except (TypeError, ValueError):
            return quando_manca
    return {
        "versione": 1,
        "mostra": bool(pref.get("mostra", True)),
        # ⚠️ An EMPTY list and a missing key are two different things: empty means
        # «I want nothing», missing means «I have not chosen». Flattening them
        # put the whole HUD back for those who had emptied it on purpose.
        "voci": voci,
        "posizione": pos if pos in POSIZIONI else "top_right",
        "larghezza": _int("larghezza", 160, 800, 240),
        "opacita": _int("opacita", 0, 255, 165),
        "font": _int("font", 6, 20, 9),
        "intervallo": _int("intervallo", 1, 60, 2),
    }

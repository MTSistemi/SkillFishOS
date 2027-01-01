# -*- coding: utf-8 -*-
u"""The sensors the machine REALLY reads, separated from the ones it fakes.

WHY IT EXISTS
Any fan panel lists everything the Super-I/O chip declares. Measured on our two
machines, that list is mostly false:

  BC-250, nct6686 chip
    fans      8 channels declared, ONE really reads (fan2, "Pump Fan", 1324 rpm)
    voltages  14 declared, THREE read (+3,3V 3,42 / AVSB 3,42 / VBat 2,03)
              ⚠️ +12V and +5V give 0,00: on this board the power supply rails are
              not wired to the chip and cannot be monitored from here.
    temperatures 7 declared, THREE read (CPU 51, System 50, VRM MOS 50)

  Fujitsu D3521-A1, nct6792 chip
    temperatures 12 declared. CPUTIN says 127.5 degrees while coretemp says 47:
              it is the value the chip returns when nothing is attached to the
              pin. AUXTIN1/2/3 say -128, which is the same message written from
              the other side. PCH_* say 0.
              ONE reads plausibly.
    fans      two, 967 and 2027 rpm, both real
    voltages  15 declared, six non-zero, and WITHOUT A LABEL: the driver does not
              know how they are wired, so they are called in0..in14 and that is
              it. That is why people must be able to write the labels.

So "show only the real sensors" is not a finishing touch: on the machines we
have, the fake stuff is the majority. And a panel showing 127 degrees next to a
fan that does not exist is not just ugly, it is dangerous: if a curve is then
attached to it, that curve is driven by a made-up number.

HOW IT IS DECIDED
Reading once is not enough. A channel is watched for a few seconds:

  temperature  outside -40..+120 degrees   -> fake (the -128 and 127.5 above)
               always exactly 0            -> fake (the PCH_* and M2_*)
  fan          always 0                    -> stopped or not connected: it is NOT
               thrown away, it is set aside. Really telling them apart means
               moving the PWM and seeing whether the tachometer answers, and that
               test touches the hardware: fan control does it when asked, not
               the discovery at startup.
  voltage      always below 50 mV          -> fake
  power        always 0                    -> fake

⚠️ WE ALSO LOOK AT WHETHER IT CHANGES, but nothing is thrown away for that: a
stopped fan and a room at constant temperature give motionless readings and are
real. The fact that it changes is just recorded, it is needed later to tell which
channel follows the load.

THE KEY OF A CHANNEL
`hwmon3` is the Nuvoton today and tomorrow may be the NVMe: the numbering depends
on the order in which the drivers load. To remember the labels written by the
user we need a key that does not change, and it is derived from the `device`
link:

  nct6687.2592     the ISA address of the Super-I/O on the BC-250
  nct6775.2576     the same on the Fujitsu
  0000:01:00.0     the PCI address of the GPU

So the key is `<device>:<type><index>`, for example `nct6687.2592:fan2`.
"""
from __future__ import unicode_literals

import glob
import io
import json
import os
import time

BASE = "/sys/class/hwmon"
ETICHETTE = "/etc/skillfish/sensori.json"

# How the raw value of each type is read, and how it is written.
#   divisore  the kernel exposes thousandths for degrees, millivolts and microwatts
#   unita     the one shown
TIPI = {
    "temp":  {"divisore": 1000.0,    "unita": "C",   "decimali": 1},
    "fan":   {"divisore": 1.0,       "unita": "rpm", "decimali": 0},
    "in":    {"divisore": 1000.0,    "unita": "V",   "decimali": 3},
    "power": {"divisore": 1000000.0, "unita": "W",   "decimali": 2},
    "curr":  {"divisore": 1000.0,    "unita": "A",   "decimali": 3},
}

# The plausibility limits, one per type. They are the values measured on our two
# machines, not numbers picked by feel: see the comment at the top.
LIMITI = {
    "temp":  (-40.0, 120.0),
    "fan":   (0.0, 60000.0),
    "in":    (0.05, 30.0),
    "power": (0.0, 2000.0),
    "curr":  (0.0, 300.0),          # the GPU of the BC-250 may draw 200
}


def _leggi(percorso):
    try:
        with io.open(percorso, encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except (IOError, OSError):
        return None


class Canale(object):
    u"""An input of a chip: a temperature, a fan, a voltage."""

    def __init__(self, chip, chiave_chip, tipo, indice, percorso, etichetta_driver):
        self.chip = chip
        self.chiave_chip = chiave_chip
        self.tipo = tipo
        self.indice = indice
        self.percorso = percorso
        self.etichetta_driver = etichetta_driver or ""
        self.campioni = []
        self.vero = None          # deciso da scopri()
        self.motivo = ""          # why not, when it is not
        self.cambia = False

    @property
    def chiave(self):
        return "%s:%s%d" % (self.chiave_chip, self.tipo, self.indice)

    @property
    def unita(self):
        return TIPI[self.tipo]["unita"]

    def leggi(self):
        g = _leggi(self.percorso)
        if g is None:
            return None
        try:
            return int(g) / TIPI[self.tipo]["divisore"]
        except ValueError:
            return None

    def valore(self):
        return self.campioni[-1] if self.campioni else None

    def asleep(self):
        """The device behind it is in runtime suspend, and answers with an error."""
        return _leggi(os.path.join(os.path.dirname(self.percorso),
                                   "device", "power", "runtime_status")) in ("suspended", "suspending")

    def etichetta(self, utente=None):
        u"""The one written by the user, if any; then the driver's; then the raw
        name. The fallback is never empty: a nameless row in a panel is worse
        than an ugly name."""
        if utente and utente.get(self.chiave):
            return utente[self.chiave]
        if self.etichetta_driver:
            return self.etichetta_driver
        return "%s%d" % (self.tipo, self.indice)

    def __repr__(self):
        return "<Canale %s %s>" % (self.chiave, self.etichetta_driver)


class Pwm(object):
    u"""An output you can write to in order to spin a fan."""

    def __init__(self, chip, chiave_chip, indice, percorso):
        self.chip = chip
        self.chiave_chip = chiave_chip
        self.indice = indice
        self.percorso = percorso

    @property
    def chiave(self):
        return "%s:pwm%d" % (self.chiave_chip, self.indice)

    @property
    def valore(self):
        g = _leggi(self.percorso)
        return int(g) if g and g.lstrip("-").isdigit() else None

    @property
    def modo(self):
        u"""0 = always at maximum, 1 = driven by hand, 2+ = driven by the chip.
        To write a value of our own, mode 1 is needed."""
        g = _leggi(self.percorso + "_enable")
        return int(g) if g and g.lstrip("-").isdigit() else None

    def __repr__(self):
        return "<Pwm %s>" % self.chiave


# ------------------------------------------------- what a fan starts from
GRAPHICS = ("amdgpu", "radeon", "nouveau", "nvidia")     # they look after their own fan
PROCESSORS = ("k10temp", "zenpower", "coretemp", "amdgpu")


def suggested(canali, pwm):
    """(output, sources) for who has not chosen yet; "" when it cannot be told.

    The output is the one with the same number as a fan that is turning. Not the
    one already in manual mode: on the BC-250 that is pwm6, with nothing attached,
    while the only fan is fan2 on pwm2. The sources are the processor and the GPU."""
    canali = list(canali)
    outputs = {}
    for p in pwm:
        if p.chip not in GRAPHICS and p.modo is not None:
            outputs.setdefault(p.chiave_chip, []).append(p.chiave)
    output = ""
    for c in canali:
        if c.tipo != "fan" or c.chiave_chip not in outputs or not c.leggi():
            continue
        same, mine = "%s:pwm%d" % (c.chiave_chip, c.indice), outputs[c.chiave_chip]
        if same in mine or len(mine) == 1:
            output = same if same in mine else mine[0]
            break
    sources = [c.chiave for c in canali if c.tipo == "temp" and c.indice == 1 and c.chip in PROCESSORS]
    return output, sources


def is_bc250(cpuinfo="/proc/cpuinfo"):
    """As skillfish-is-bc250 does: the processor says so."""
    return "AMD BC-250" in (_leggi(cpuinfo) or "")


def right_output(chosen, canali, pwm, seen=()):
    """The output to drive. Up to 26.12.7 the window chose pwm6 on the BC-250 and
    saved it: whoever has that one there gets the output of the fan that turns.

    Only on the BC-250, where nothing can be attached to pwm6. Elsewhere the same
    chip has a real fan there, that may stand still or have no speed wire: taking
    another one in its place could be the fan of the processor. seen: the fans that
    turned at least once since the start; one reading of zero is not a missing fan."""
    fan = chosen.replace(":pwm", ":fan")
    if chosen.startswith("nct6687.") and chosen.endswith(":pwm6") and fan not in seen and is_bc250():
        canali = list(canali)
        if not any(c.leggi() for c in canali if c.chiave == fan):
            return suggested(canali, pwm)[0] or chosen
    return chosen


def fan_of(output, fans):
    """Among the keys of the fans that turn, the one to watch while that output is
    tested: same chip and same number, else one of the same chip. Never one of
    another chip: it would not move, and the test would blame the output."""
    chip = output.rsplit(":", 1)[0] + ":"
    mine = [k for k in fans if k.startswith(chip)]
    same = output.replace(":pwm", ":fan")
    return same if same in mine else mine[0] if mine else ""


def _chiave_chip(cartella, nome):
    d = os.path.join(cartella, "device")
    if os.path.islink(d):
        b = os.path.basename(os.path.realpath(d))
        if b:
            return b
    return nome or os.path.basename(cartella)


def elenca():
    u"""All channels and all PWMs the system declares, without judgement."""
    canali, pwm = [], []
    for cartella in sorted(glob.glob(os.path.join(BASE, "hwmon*"))):
        nome = _leggi(os.path.join(cartella, "name")) or ""
        chiave = _chiave_chip(cartella, nome)
        for tipo in TIPI:
            for p in sorted(glob.glob(os.path.join(cartella, tipo + "*_input"))):
                base = os.path.basename(p)[:-len("_input")]
                cifre = "".join(c for c in base if c.isdigit())
                if not cifre:
                    continue
                et = _leggi(os.path.join(cartella, base + "_label"))
                canali.append(Canale(nome, chiave, tipo, int(cifre), p, et))
        for p in sorted(glob.glob(os.path.join(cartella, "pwm[0-9]"))):
            pwm.append(Pwm(nome, chiave, int(os.path.basename(p)[3:]), p))
    return canali, pwm


def scopri(durata=4.0, campioni=5):
    u"""Watches for a few seconds and decides which are real.

    Returns (veri, scartati, fermi, pwm):
      veri      to show
      scartati  with the reason, to show only to those who want to see everything
      fermi     fans at zero: they might exist and be stopped
    """
    canali, pwm = elenca()
    passo = durata / max(1, campioni - 1) if campioni > 1 else 0
    for i in range(campioni):
        for c in canali:
            v = c.leggi()
            if v is not None:
                c.campioni.append(v)
        if i < campioni - 1 and passo:
            time.sleep(passo)

    veri, scartati, fermi = [], [], []
    for c in canali:
        if not c.campioni:
            c.vero, c.motivo = False, "cannot be read"
            scartati.append(c)
            continue
        c.cambia = len(set(c.campioni)) > 1
        basso, alto = LIMITI[c.tipo]
        fuori = [v for v in c.campioni if v < basso or v > alto]
        if fuori:
            c.vero = False
            c.motivo = "out of range (%.1f %s)" % (fuori[0], c.unita)
            scartati.append(c)
        elif all(v == 0 for v in c.campioni):
            if c.tipo == "fan":
                # Not a verdict: it is an "I do not know". To know, the PWM has
                # to be moved to see whether it answers, and that test touches
                # the hardware, so it is not done here.
                c.vero = None
                c.motivo = "always zero: stopped, or nothing connected"
                fermi.append(c)
            else:
                c.vero = False
                c.motivo = "always zero"
                scartati.append(c)
        else:
            c.vero = True
            veri.append(c)

    _segna_sospetti(veri)
    return veri, scartati, fermi, pwm


# How much hotter than the others, and motionless, before we distrust it.
SCARTO_SOSPETTO = 25.0


def _segna_sospetti(veri):
    u"""Marks temperatures that pass the limits but are not convincing.

    On the Fujitsu SYSTIN declares 80 degrees while the four cores are at 38 and
    the GPU at 37, and it does not move by a tenth in any sample. It is not out
    of range, so no limit catches it: it is simply a pin with nothing attached
    that always returns the same number. If someone hooks a fan curve to it, that
    curve is driven by a constant — the fan will never speed up, or will stay at
    maximum forever.

    The rule is a comparison among peers, not a fixed threshold: suspicious is a
    temperature at least 25 degrees above the MEDIAN of the others that never
    changes during the whole window. The median because a second broken channel
    is enough to throw off a mean.

    ⚠️ It is not hidden: it is flagged. A temperature that is really high and
    really steady exists (a saturated passive heatsink), and hiding it would be
    worse than showing it with a warning. Whoever picks the curve source sees the
    flag and decides.
    """
    temp = [c for c in veri if c.tipo == "temp" and c.campioni]
    if len(temp) < 3:
        return                      # with only two temperatures there is no "rest"
    for c in temp:
        altre = sorted(x.campioni[-1] for x in temp if x is not c)
        n = len(altre)
        mediana = altre[n // 2] if n % 2 else (altre[n // 2 - 1] + altre[n // 2]) / 2.0
        if not c.cambia and c.campioni[-1] - mediana >= SCARTO_SOSPETTO:
            c.motivo = ("never changes and is %.0f C above the other sensors"
                        % (c.campioni[-1] - mediana))


def etichette_utente(percorso=ETICHETTE):
    try:
        with io.open(percorso, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (IOError, OSError, ValueError):
        return {}


def salva_etichette(d, percorso=ETICHETTE):
    cartella = os.path.dirname(percorso)
    if cartella and not os.path.isdir(cartella):
        os.makedirs(cartella)
    tmp = percorso + ".tmp"
    with io.open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps(d, indent=2, ensure_ascii=False, sort_keys=True))
    os.rename(tmp, percorso)


# --------------------------------------------------------------------------
# Command line: used to look at a new machine before trusting it.
# ⚠️ The text is in English, like all the base text of the project.
if __name__ == "__main__":
    import sys

    solo_json = "--json" in sys.argv
    veri, scartati, fermi, pwm = scopri()
    ut = etichette_utente()

    if solo_json:
        def d(c):
            return {"key": c.chiave, "chip": c.chip, "type": c.tipo,
                    "label": c.etichetta(ut), "driver_label": c.etichetta_driver,
                    "unit": c.unita, "value": c.valore(), "varies": c.cambia,
                    "suspect": bool(c.vero and c.motivo), "reason": c.motivo}
        print(json.dumps({
            "real": [d(c) for c in veri],
            "stopped": [d(c) for c in fermi],
            "rejected": [d(c) for c in scartati],
            "pwm": [{"key": p.chiave, "chip": p.chip, "value": p.valore,
                     "mode": p.modo} for p in pwm],
        }, indent=2, ensure_ascii=False))
        sys.exit(0)

    def riga(c):
        dec = TIPI[c.tipo]["decimali"]
        v = c.valore()
        v = ("%%.%df" % dec) % v if v is not None else "-"
        return "   %-22s %-13s %10s %-4s %s" % (
            c.chiave, c.etichetta(ut), v, c.unita,
            "varies" if c.cambia else "")

    print("REAL (%d)" % len(veri))
    for c in veri:
        print(riga(c))
    sospetti = [c for c in veri if c.motivo]
    if sospetti:
        print("\n   ! do not drive a fan curve from these:")
        for c in sospetti:
            print("     %-22s %-13s %s" % (c.chiave, c.etichetta(ut), c.motivo))
    if fermi:
        print("\nFANS READING ZERO (%d) - stopped, or nothing connected" % len(fermi))
        for c in fermi:
            print(riga(c))
    print("\nPWM OUTPUTS (%d)" % len(pwm))
    for p in pwm:
        # ⚠️ -1 is what the Fujitsu's nouveau writes: the output exists in sysfs
        # but the driver does not let it be driven. It counts as "not touchable",
        # not as an unknown mode: whoever picks the output to drive must not find
        # it.
        modo = {0: "always full", 1: "manual", 2: "chip controlled",
                -1: "NOT CONTROLLABLE", None: "unknown"}.get(p.modo, "chip controlled")
        print("   %-22s value=%-5s mode=%s (%s)" % (p.chiave, p.valore, p.modo, modo))
    print("\nHIDDEN (%d) - declared by the chip, not actually readable" % len(scartati))
    for c in scartati:
        print("   %-22s %-13s %s" % (c.chiave, c.etichetta_driver or "-", c.motivo))

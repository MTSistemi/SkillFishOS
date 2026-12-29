#!/usr/bin/env python3
# -*- coding: utf-8 -*-
u"""Makes Calamares show the RELEASE VERSION instead of the build date.
Also fixes the name of the bootloader entry.

   fix-eggs-calamares-version.py 26.06.5

⚠️ THE VERSION IS PASSED IN FROM OUTSIDE. It used to be written inside, in two
places - here as '26.06' and in the branding.desc files as '26.06.4' - and
neither was tied to the ISO being built. Result: the 26.06.5 produced on
19/08/2026 presented the installer as "SkillFishOS 26.06.4 Aetherium". A user
trying the new image reads the old number and cannot tell that they are
looking at the right thing.

Now build-iso.sh takes the number from the .iso file name and passes it here,
so there is no second place to remember to update.
"""
import os
import re
import shutil
import sys

if len(sys.argv) < 2:
    sys.exit("uso: fix-eggs-calamares-version.py <versione>   (esempio: 26.06.5)")
VER = sys.argv[1]
if not re.match(r"^\d+\.\d+(\.\d+)?$", VER):
    sys.exit("versione non riconosciuta: %r (attesa tipo 26.06.5)" % VER)
NOME = "SkillFishOS %s Aetherium" % VER
print("   versione da mostrare: %s" % NOME)

# --- 1. the eggs generator ----------------------------------------------------
f = "/usr/lib/penguins-eggs/dist/classes/incubation/branding.js"
if os.path.exists(f):
    if not os.path.exists(f + ".skfbak"):
        shutil.copy(f, f + ".skfbak")
    # ALWAYS start again from the original: patching an already patched file
    # would leave the previous release version inside.
    with open(f + ".skfbak", encoding="utf-8") as _f:
        s = _f.read()
    reps = [
        ("const version = today.toISOString().split('T')[0]; // 2021-09-30",
         "const version = '%s'; // SkillFishOS release (was build date)" % VER),
        ("const shortVersion = version.split('-').join('.'); // 2021.09.30",
         "const shortVersion = '%s';" % VER),
        ("const versionedName = remix.fullname + ' (' + shortVersion + ')';",
         "const versionedName = remix.fullname + ' %s Aetherium';" % VER),
        ("const shortVersionedName = remix.versionName + ' ' + version;",
         "const shortVersionedName = remix.fullname + ' %s Aetherium';" % VER),
        ("bootloaderEntryName = 'Skillfishos';",
         "bootloaderEntryName = 'SkillFishOS';"),
    ]
    ok = True
    for a, b in reps:
        if a in s:
            s = s.replace(a, b)
        else:
            print("   MANCA nel sorgente di eggs: %s" % a[:55])
            ok = False
    with open(f, "w", encoding="utf-8") as _f:
        _f.write(s)
    print("   branding.js aggiornato (tutte le sostituzioni: %s)" % ok)
else:
    print("   ATTENZIONE: non trovo branding.js di eggs")

# --- 2. the branding.desc files already generated -----------------------------
# eggs writes them before this script runs, so they still hold the previous
# release number. They are rewritten here, otherwise the installer shows the
# old one even with a correct branding.js.
campi = {
    "shortVersion": VER,
    "version": VER,
    "shortVersionedName": NOME,
    "versionedName": NOME,
}
tocchi = 0
for radice, _, files in os.walk("/etc/calamares/branding"):
    for nome in files:
        if nome != "branding.desc":
            continue
        p = os.path.join(radice, nome)
        with open(p, encoding="utf-8") as _f:
            righe = _f.read().split("\n")
        cambiato = False
        for i, r in enumerate(righe):
            m = re.match(r"^(\s*)([A-Za-z]+):\s*(.*)$", r)
            if m and m.group(2) in campi:
                nuovo = "%s%s: %s" % (m.group(1), m.group(2), campi[m.group(2)])
                if righe[i] != nuovo:
                    righe[i] = nuovo
                    cambiato = True
        if cambiato:
            with open(p, "w", encoding="utf-8", newline="\n") as _f:
                _f.write("\n".join(righe))
            tocchi += 1
            print("   aggiornato %s" % p)
print("   branding.desc aggiornati: %d" % tocchi)

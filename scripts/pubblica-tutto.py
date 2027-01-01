# -*- coding: utf-8 -*-
u"""Publishes to ALL mirrors with a single command, and checks they match.

WHY IT EXISTS. There were two mirrors, published with two different commands:
`skillfish-rilascio --pubblica` on the container for OVH, and
`scripts/sincronizza-ghpages.py` from Windows for GitHub Pages. While clients
used a single mirror, forgetting one was just untidy. Since apt tries all the
mirrors in turn, divergence becomes an ERROR IN THE USER'S FACE: if a mirror
serves a Release older than the one already cached, apt rejects it and the
update gets stuck.

WHY IT RUNS FROM WINDOWS AND NOT ON THE CONTAINER. The container has the
archive signing key; only this machine has the GitHub token. Putting the token
on the container too would mean one more credential to guard, for no gain: from
here both pieces are reachable.

⚠️ IT DOES NOT SAY «FATTO» WITHOUT HAVING LOOKED. At the end it downloads the
Release from all mirrors and compares the checksum. If they do not match it says
so and exits with an error: a command that declares success without checking is
exactly how we ended up with two mirrors out of step.
"""
from __future__ import unicode_literals, print_function
import hashlib
import os
import subprocess
import sys
import time
import urllib.request

CONTAINER = "192.168.5.210"
IMPRONTA = "SHA256:+jpokXzLD6d6Stn/FPyuStdtZWOrcS3gS3XkpEWvqA4"
PW = "47yk2d8r6c"
QUI = os.path.dirname(os.path.abspath(__file__))

# ⚠️ THE ORDER IS THE ONE CLIENTS SEE: OVH first, which is ours.
# ⚠️ OVH is no longer an apt mirror (13/09/2026): the web space is small and the
# archive filled it, with the fine result that on a full disk writes do not fail,
# they create empty files - and the first thing to break was the site.
MIRROR = [
    ("GitHub Pages", "https://mtsistemi.github.io/SkillFishOS"),
    ("casa", "https://deb.skillfishos.com"),
]


def sul_container(comando):
    return subprocess.run(["plink", "-batch", "-hostkey", IMPRONTA, "-pw", PW,
                           "root@" + CONTAINER, comando],
                          capture_output=True, text=True)


def impronta_release(base):
    u"""A mirror's Release, as a checksum. None if it does not answer."""
    try:
        with urllib.request.urlopen(base + "/dists/aetherium/Release", timeout=25) as f:
            return hashlib.sha256(f.read()).hexdigest()
    except Exception as e:
        print("      %s: %s" % (base, e))
        return None


def main():
    if len(sys.argv) < 2:
        sys.exit("uso: pubblica-tutto.py <versione>   (esempio: 26.08.55)")
    versione = sys.argv[1]

    print("=== 1. archivio e mirror di casa, dal container ===")
    r = sul_container("skillfish-rilascio --pubblica")
    coda = (r.stdout or r.stderr).strip().split("\n")
    for riga in coda[-6:]:
        print("   " + riga)
    if r.returncode != 0:
        sys.exit("   !! il rilascio dal container e' fallito, non proseguo")

    print()
    print("=== 2. GitHub Pages, da qui ===")
    sinc = os.path.join(QUI, "sincronizza-ghpages.py")
    if not os.path.exists(sinc):
        sys.exit("   !! manca %s" % sinc)
    r = subprocess.run([sys.executable, "-u", sinc, versione], capture_output=True, text=True)
    for riga in (r.stdout or r.stderr).strip().split("\n")[-8:]:
        print("   " + riga)
    if r.returncode != 0:
        sys.exit("   !! la sincronizzazione con Pages e' fallita")

    print()
    print("=== 3. sono davvero pari? ===")
    # Pages takes a moment to serve the new commit: we wait, but not forever.
    # Better to say «non combaciano» than to say «fatto» and hope.
    for tentativo in range(6):
        if tentativo:
            time.sleep(20)
        impronte = [(nome, impronta_release(url)) for nome, url in MIRROR]
        for nome, imp in impronte:
            print("   %-14s %s" % (nome, (imp or "non risponde")[:16]))
        valori = set(i for _, i in impronte if i)
        if len(valori) == 1 and all(i for _, i in impronte):
            print()
            print("   TUTTI PARI: %d mirror, stesso Release." % len(MIRROR))
            return 0
        if tentativo < 5:
            print("   ...non ancora, riprovo fra 20 secondi")
    print()
    print("   !! I MIRROR NON COMBACIANO.")
    print("      Con il ripiego attivo un client puo' prendere il Release vecchio")
    print("      da un mirror e vedersi rifiutare l'aggiornamento. Va sistemato")
    print("      prima di considerare pubblicata questa versione.")
    return 1


if __name__ == "__main__":
    sys.exit(main())

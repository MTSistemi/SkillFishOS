# -*- coding: utf-8 -*-
u"""Do the download buttons offer the same release the page announces?

WHY IT EXISTS. On 15/09/2026 Mattia: «sul sito i link di download puntano ancora
alla 26.06.4 e abbiamo rilasciato la 26.06.5». He was right, and it had been so
for three days.

The update round had moved everything that is READ: the texts in the nine
languages, the three URLs in i18n.ts, the size, the nine installazione.md, the
torrents, the magnets, the news item. It had not moved what is CLICKED. Every
button goes through /go.php?f=..., and in there the addresses of the previous
release were still in place.

⚠️ The point to remember: searching the sources for the version number answers
«do we say it?», not «do we deliver it?». They are two different questions and
that day they had two different answers.

WHAT IT CHECKS. Only internal consistency, no network, so it runs in one second
on every pull request:
  1. go.php offers the same version i18n.ts announces;
  2. go.php does not mix two different versions;
  3. the .torrent files go.php offers really exist in public/torrent;
  4. in .htaccess the short link WITHOUT a number (meaning «the current one»)
     leads to the current version.

⚠️ It does NOT check short links that SPELL a version number: those must keep
delivering the version they name, even an old one. Swapping it on the quiet
would be worse than a dated link.

Usage:
    python3 scripts/controlla-pulsanti.py
"""
from __future__ import unicode_literals, print_function

import io
import os
import re
import sys

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITO = os.path.join(RADICE, "website")

VERSIONE = re.compile(r"files/(\d+\.\d+\.\d+)-Aetherium")


def leggi(*pezzi):
    p = os.path.join(SITO, *pezzi)
    if not os.path.isfile(p):
        return None
    with io.open(p, encoding="utf-8") as f:
        return f.read()


def controlla():
    guai = []

    i18n = leggi("src", "i18n.ts")
    go = leggi("public", "go.php")
    htaccess = leggi("public", ".htaccess")

    if i18n is None or go is None:
        return ["Non trovo website/src/i18n.ts o website/public/go.php: "
                "controllo saltato, non fallito."]

    # --- 1. the version announced and the one delivered --------------------
    annunciate = VERSIONE.findall(i18n)
    if not annunciate:
        return ["i18n.ts non nomina nessuna release su SourceForge: "
                "controllo saltato, non fallito."]
    if len(set(annunciate)) > 1:
        guai.append("**i18n.ts** nomina piu' di una release: %s."
                    % ", ".join(sorted(set(annunciate))))
    annunciata = annunciate[0]

    consegnate = set(VERSIONE.findall(go))
    if not consegnate:
        guai.append("**go.php** non nomina nessuna release su SourceForge.")
    elif consegnate != {annunciata}:
        guai.append("**go.php** manda alla %s, ma la pagina annuncia la %s. "
                    "I pulsanti passano tutti da go.php, quindi il sito "
                    "annuncia una release e ne consegna un'altra."
                    % (", ".join(sorted(consegnate)), annunciata))

    # --- 2. a single version inside go.php ---------------------------------
    nei_nomi = set(re.findall(r"SkillFishOS-(\d+\.\d+\.\d+)-Aetherium", go))
    nelle_note = set(re.findall(r"RELEASE-NOTES-(\d+\.\d+\.\d+)\.md", go))
    mescolate = (nei_nomi | nelle_note) - {annunciata}
    if mescolate:
        guai.append("**go.php** contiene ancora nomi di file della %s mentre "
                    "annuncia la %s." % (", ".join(sorted(mescolate)), annunciata))

    # --- 3. the torrents we offer must exist -------------------------------
    # ⚠️ On 15/09/2026 the 26.06.5 .torrent files were on the server but NOT in
    # the repository: whoever republished from a clean clone would have put
    # online two links to missing files, and the site would not have noticed.
    for nome in re.findall(r"/torrent/([A-Za-z0-9._-]+\.torrent)", go):
        if not os.path.isfile(os.path.join(SITO, "public", "torrent", nome)):
            guai.append("**go.php** offre `%s`, che non esiste in "
                        "website/public/torrent." % nome)

    # --- 4. the short link without a number --------------------------------
    if htaccess:
        for riga in htaccess.split("\n"):
            if "dl/SkillFishOS-26" in riga and "RewriteRule" in riga:
                # the link WITHOUT a version number: ^dl/SkillFishOS-26\.06-Aetherium
                sinistra = riga.split()[1] if len(riga.split()) > 1 else ""
                if re.search(r"SkillFishOS-26\\\.06-Aetherium", sinistra):
                    dove = VERSIONE.search(riga)
                    if dove and dove.group(1) != annunciata:
                        guai.append("**.htaccess**: il collegamento breve senza "
                                    "numero porta alla %s, ma quella corrente "
                                    "e' la %s." % (dove.group(1), annunciata))

    return guai


def main():
    guai = controlla()
    if not guai:
        print("I pulsanti consegnano la release che la pagina annuncia.")
        return 0
    print("Trovate %d incoerenze fra quello che il sito dice e quello che da':\n"
          % len(guai))
    for g in guai:
        print(" - " + g.replace("**", ""))
    return 1


if __name__ == "__main__":
    sys.exit(main())

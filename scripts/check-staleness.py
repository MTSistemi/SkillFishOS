# -*- coding: utf-8 -*-
u"""Do the texts still tell the truth? Compare with what the archive serves.

WHY IT EXISTS. On 23/08/2026 Mattia browsed GitHub and found the wiki stuck two
and a half months back: kernel 7.0.11 when we shipped 7.2.0, the AI engine still
Ollama, four applications not mentioned. Nobody had noticed because nobody opens
the wiki while working. The rule «GitHub must be kept up to date» is right but
lives in someone's head; here it lives on a machine.

WHAT IT CHECKS, and why exactly this
Not every number: only those that, if wrong, tell the reader a lie.
  1. the kernel version quoted in the texts against the published one;
  2. the links to the kernel releases: do they point to an existing tag?
  3. the supported versions table in SECURITY.md against the archive;
  4. names of pieces we no longer ship (Ollama, OpenWebUI, Docker), outside the
     places where they are deliberately written as «superato»;
  5. the list of applications in the wiki against what the archive serves;
  6. where the site's download buttons really lead, against the last image
     published on SourceForge.

⚠️ Point 6 was born on 15/09/2026, when the site announced 26.06.5 and delivered
26.06.4 for three days. The texts had all been updated; the download step had
not. Searching the sources for the number answers «do we say it?», not «do we
deliver it?»: that day the two answers differed, and only the second is proven
with a request.

⚠️ IT DOES NOT FAIL ON NOISE. A CHANGELOG must name old versions, and a
«superseded» section must name Ollama: those places are excluded on purpose.
A check that always shouts is switched off after three days.

Usage:
    python3 scripts/check-staleness.py            # just look
    python3 scripts/check-staleness.py --rapporto # write rapporto.md
"""
from __future__ import unicode_literals, print_function

import io
import os
import re
import sys
import urllib.error
import urllib.request

# ⚠️ OVH no longer serves the archive since 13/09/2026: look at Pages.
ARCHIVIO = "https://mtsistemi.github.io/SkillFishOS"
WIKI = "https://raw.githubusercontent.com/wiki/MTSistemi/SkillFishOS"
SITO = "https://skillfishos.com"
SORGENTE_IMMAGINI = "https://sourceforge.net/projects/skillfishos/rss?path=/"

# The buttons of the download page. They are written out in full because they are
# exactly those go.php knows: if one day we add one and it is missing here, the
# check ignores it instead of getting it wrong on its own.
PULSANTI = ["bc250", "generic", "sha-bc250", "sha-generic",
            "note", "tutti", "tor-bc250", "tor-generic"]
RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# The files where a wrong number misleads the reader. NOT the CHANGELOG: old
# versions belong there, that is its job.
TESTI = ["README.md", "SECURITY.md", "CONTRIBUTING.md",
         "docs/AI.md", "docs/BUILD.md", "docs/DESKTOP.md",
         "docs/GAMING.md", "docs/OPTIMIZATIONS.md"]

PAGINE_WIKI = ["Home", "Installation", "Kernel", "Apps", "APT-Repository",
               "On-device-AI", "SkillFishOS-Control-Center", "SkillFishOS-Hub",
               "Building-from-Source", "Troubleshooting"]

# ⚠️ Looking for excuse words line by line is NOT enough: on the first run this
# check gave twelve reports of which ONE was real. What matters is WHERE the
# line is.
#
# 1. A heading about the past covers its whole section, up to the next heading:
#    inside «## Superseded: the Ollama stack» every line may name Ollama, and
#    indeed it does.
TITOLI_STORICI = re.compile(r"superseded|history|no longer|used to be|"
                            r"what changed|previously", re.I)
# 2. A MEASUREMENT refers to what it was taken with. Rewriting it to match the
#    latest version would be falsifying it.
MISURE = re.compile(r"measured|benchmark|tested on|as measured", re.I)
# 3. A table row carrying a verdict is doing its job: the supported versions
#    table MUST name the old ones, or it does not say how far back we go.
VERDETTI = re.compile(r"previous series|best effort|\|\s*no\s*\||superseded|"
                      r"upgrade to|pre-release", re.I)
# 4. And a line describing the contents of an already published image says what
#    is in that one, not what we ship today.
IMMAGINI = re.compile(r"\.iso|/files/|download", re.I)

SCUSANTI = re.compile(r"used to be|was here until|earlier releases|"
                      r"until 26\.|were here|it used to", re.I)


def righe_da_guardare(testo):
    u"""The lines where it makes sense to require everything to be current.

    Skips historical sections entirely, measurements, table verdicts and lines
    describing an already published image.
    """
    dentro_storia = False
    for n_, riga in enumerate(testo.split("\n"), 1):
        if riga.startswith("#"):
            dentro_storia = bool(TITOLI_STORICI.search(riga))
            continue
        if dentro_storia:
            continue
        if (SCUSANTI.search(riga) or MISURE.search(riga)
                or VERDETTI.search(riga) or IMMAGINI.search(riga)):
            continue
        yield n_, riga


def scarica(url):
    try:
        with urllib.request.urlopen(url, timeout=40) as f:
            return f.read().decode("utf-8", "replace")
    except Exception as e:
        sys.stderr.write("cannot read %s: %s\n" % (url, e))
        return None


def versioni_pubblicate():
    u"""What the archive serves now: {package: version}."""
    t = scarica(ARCHIVIO + "/dists/aetherium/main/binary-amd64/Packages")
    if t is None:
        return None
    fuori = {}
    for blocco in t.split("\n\n"):
        n = re.search(r"^Package: (.+)$", blocco, re.M)
        v = re.search(r"^Version: (.+)$", blocco, re.M)
        if n and v:
            fuori[n.group(1)] = v.group(1).strip()
    return fuori


def immagine_pubblicata():
    u"""The last release that really has a BC-250 image on SourceForge.

    ⚠️ Looking at the last folder is not enough: 26.06.1, .2 and .3 still exist
    with only the release notes inside. A folder is not a downloadable release,
    and the comparison must be with what one can download.
    """
    t = scarica(SORGENTE_IMMAGINI)
    if t is None:
        return None
    viste = re.findall(
        r"/files/(\d+\.\d+\.\d+)-Aetherium/"
        r"SkillFishOS-\1-Aetherium-BC250-amd64\.iso", t)
    if not viste:
        return None
    return max(viste, key=lambda v: [int(x) for x in v.split(".")])


def dove_porta(percorso):
    u"""Where the site sends you, without following the redirect.

    The Location is the answer: following it would mean downloading three
    gigabytes to learn something that is in a header.
    """
    class NonSeguire(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None

    try:
        r = urllib.request.build_opener(NonSeguire).open(SITO + percorso, timeout=40)
        return r.status, r.headers.get("Location", "")
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Location", "")
    except Exception as e:
        sys.stderr.write("cannot ask %s%s: %s\n" % (SITO, percorso, e))
        return None, None


def testi_locali():
    for rel in TESTI:
        p = os.path.join(RADICE, rel)
        if os.path.isfile(p):
            yield rel, io.open(p, encoding="utf-8").read()


def testi_wiki():
    for nome in PAGINE_WIKI:
        t = scarica("%s/%s.md" % (WIKI, nome))
        if t is not None:
            yield "wiki/%s" % nome, t


def controlla():
    guai = []
    pub = versioni_pubblicate()
    if pub is None:
        # An archive that does not answer is the business of mirror-check.yml: the
        # texts are not stale because of it.
        return None

    kern = pub.get("skillfishos-kernel", "")
    kern_corto = kern.split("-")[0]                       # 7.2.0-2 -> 7.2.0
    # Only versions in our own YY.MM.N scheme count. Packages that carry an
    # upstream version (skillfish-vkpeak 20260816-1, skillfish-mesa-gfx1013)
    # would otherwise "win" the comparison and make SECURITY.md look stale.
    app = sorted((v for k, v in pub.items()
                  if k.startswith("skillfish-") and re.fullmatch(r"\d{2}\.\d{2}\.\d+", v)),
                 key=lambda s: [int(x) for x in re.findall(r"\d+", s)] or [0])
    app_ultima = app[-1] if app else ""

    tutti = list(testi_locali()) + list(testi_wiki())

    # 1 and 2: kernel versions and links to the releases
    for nome, t in tutti:
        for n_, riga in righe_da_guardare(t):
            for m in re.finditer(r"\b(\d+\.\d+\.\d+)-skillfishos", riga):
                if m.group(1) != kern_corto:
                    guai.append("**%s:%d** says the kernel is `%s-skillfishos`, "
                                "but the archive serves `%s`."
                                % (nome, n_, m.group(1), kern_corto))
            for m in re.finditer(r"releases/tag/kernel-(\d+\.\d+\.\d+)-skillfishos", riga):
                if m.group(1) != kern_corto:
                    guai.append("**%s:%d** links to release `kernel-%s-skillfishos`, "
                                "which is not the current one (`%s`)."
                                % (nome, n_, m.group(1), kern_corto))

    # 3: the supported versions table
    p = os.path.join(RADICE, "SECURITY.md")
    if os.path.isfile(p) and app_ultima:
        t = io.open(p, encoding="utf-8").read()
        m = re.search(r"\| Apps \| `skillfish-\*` `([0-9.]+)`", t)
        # Only OLDER is stale. The release commit moves SECURITY.md forward
        # before the packages reach the mirrors, and the push runs this check
        # in that gap: a newer version there is a release in progress, and
        # flagging it opened a false issue on three releases (#90, #92, #94).
        def _v(x):
            return [int(n) for n in re.findall(r"\d+", x)]
        if m and _v(m.group(1)) < _v(app_ultima):
            guai.append("**SECURITY.md** claims apps `%s` are supported, "
                        "but the latest published is `%s`." % (m.group(1), app_ultima))

    # 4: pieces we no longer ship
    morti = ["Ollama", "OpenWebUI", "open-webui", "Dockge"]
    for nome, t in tutti:
        for n_, riga in righe_da_guardare(t):
            for d in morti:
                if re.search(r"\b%s\b" % re.escape(d), riga, re.I):
                    guai.append("**%s:%d** mentions **%s**, which we no longer ship, "
                                "and the line does not present it as history."
                                % (nome, n_, d))

    # 5: applications published but not named in the wiki
    apps_wiki = scarica(WIKI + "/Apps.md")
    if apps_wiki:
        for pacchetto in sorted(k for k in pub if k.startswith("skillfish-")):
            if pacchetto in ("skillfish-menu", "skillfish-theme"):
                continue          # infrastructure, no entry of their own
            if pacchetto not in apps_wiki:
                guai.append("**wiki/Apps** does not mention `%s`, which we publish." % pacchetto)

    # 6: do the buttons really deliver the latest image?
    # ⚠️ If the site or SourceForge do not answer, SKIP. A check that shouts
    # because of a network problem gets switched off, and then it protects
    # nothing: the same reason the rules above have their exceptions.
    iso = immagine_pubblicata()
    if iso:
        sbagliati, muti = [], False
        for chiave in PULSANTI:
            codice, dove = dove_porta("/go.php?f=" + chiave)
            if codice is None:
                muti = True
                break
            if codice not in (301, 302) or not dove:
                sbagliati.append("`%s` answers %s instead of a redirect" % (chiave, codice))
            elif iso not in dove:
                sbagliati.append("`%s` -> %s" % (chiave, dove))
        # A single report, not eight: it is one fault, and eight identical lines
        # in an issue read as noise.
        if not muti and sbagliati:
            guai.append("**The download buttons do not hand over `%s`**, which is "
                        "the newest image on SourceForge. The page can say the new "
                        "number and still serve the old file: every button goes "
                        "through `go.php`. %s"
                        % (iso, "; ".join(sbagliati[:4])))

    return guai


def main():
    guai = controlla()
    if guai is None:
        print("::warning::could not read the apt archive: check skipped")
        return 3
    if not guai:
        print("All aligned: the texts say what the archive serves.")
        return 0

    print("Found %d stale things:\n" % len(guai))
    for g in guai:
        print(" - " + g.replace("**", ""))

    if "--rapporto" in sys.argv:
        with io.open(os.path.join(RADICE, "rapporto-invecchiamento.md"),
                     "w", encoding="utf-8", newline="\n") as f:
            f.write("Some of what we publish no longer matches what we say.\n\n")
            for g in guai:
                f.write("- %s\n" % g)
            f.write("\n---\n_Opened automatically by "
                    "`scripts/check-staleness.py`. "
                    "Close it once the texts match again._\n")
    return 1


if __name__ == "__main__":
    sys.exit(main())

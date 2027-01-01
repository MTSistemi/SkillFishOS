# -*- coding: utf-8 -*-
"""Brings the container's apt archive to the GitHub gh-pages branch.

WHY IT IS NEEDED
skillfish-rilascio fills the archive on the container and the home mirror, but
NOT GitHub Pages, and
the apt source inside the ISOs points precisely to mtsistemi.github.io. Without
this step we would build images that still download the old packages: verified
today, skillfishos.com was at 26.08.24 and Pages stuck at 26.08.23.

⚠️ NO TAR. The note in memory says that publishing the .deb files through Git
Bash's tar breaks the paths and has already emptied gh-pages once. Here the
files are copied one by one over SFTP and committed with git: the archive is 36
files for 25 MB, not worth the risk to save a few seconds.
"""
import hashlib
import io
import re
import os
import shutil
import stat
import tempfile
import subprocess
import sys

import paramiko


# --- the container credentials, from OUTSIDE the repository -------------------
# ⚠️ The password used to be written here in clear text, and it ended up in a
# PUBLIC repository (16/08/2026, commit 1655aa3). Now it is read from
# ~/.skillfishos/deploy.env, which is the same place as the OVH credentials and
# has never been inside the repository.
#
# No default value: a silent fallback here would mean putting a password back in
# the code in six months, when someone finds it convenient.
def _credenziali():
    percorso = os.path.join(os.path.expanduser("~"), ".skillfishos", "deploy.env")
    valori = {}
    try:
        with io.open(percorso, encoding="utf-8") as f:
            for riga in f:
                riga = riga.strip()
                if not riga or riga.startswith("#") or "=" not in riga:
                    continue
                k, _, v = riga.partition("=")
                valori[k.strip()] = v.strip().strip('"').strip("'")
    except IOError:
        pass          # no file: the three names are asked for just below
    manca = [k for k in ("APT_HOST", "APT_USER", "APT_PASS") if not valori.get(k)]
    if manca:
        sys.exit(
            "manca %s in %s\n"
            "   Aggiungi queste righe (il file NON sta nel repository):\n"
            "      APT_HOST=192.168.5.103\n"
            "      APT_USER=root\n"
            "      APT_PASS=<la password del container>"
            % (", ".join(manca), percorso))
    return valori["APT_HOST"], valori["APT_USER"], valori["APT_PASS"]


APT_HOST, APT_USER, APT_PASS = _credenziali()

QUI = os.path.dirname(os.path.abspath(__file__))

# ⚠️ WORK OUTSIDE DROPBOX. This script sits in a synced folder, and Dropbox
# keeps files open while indexing them: deleting the tree fails,
# `ignore_errors=True` makes it fail SILENTLY, and the following copy dies with
# "il file esiste gia'". It is the same reason the site is built in C:\sfweb and
# not in the repository.
LAVORO = os.path.join(tempfile.gettempdir(), "skillfishos-ghpages")
SCARICO = os.path.join(LAVORO, "apt-nuovo")
CLONE = os.path.join(LAVORO, "gh-pages")
REPO = "https://github.com/MTSistemi/SkillFishOS.git"


def butta(percorso):
    """Deletes a tree even when Windows acts up.

    git leaves objects read-only and Windows refuses to delete them;
    `shutil.rmtree(ignore_errors=True)` does not complain and leaves half a tree
    in place. Here the read-only flag is removed and we retry, and if it really
    cannot be done we say so instead of carrying on over a dirty folder.
    """
    def riprova(funzione, p, _):
        os.chmod(p, stat.S_IWRITE)
        funzione(p)
    if not os.path.exists(percorso):
        return
    shutil.rmtree(percorso, onerror=riprova)
    if os.path.exists(percorso):
        sys.exit("   non riesco a cancellare %s: chiudi i programmi che lo tengono aperto" % percorso)

# ⚠️ The version is passed in from outside. It used to be written inside, in two
# places: the safety check and the commit message. At the next release the check
# stopped everything over the wrong version, and the message would have told the
# story of the previous release.
#     python sync-ghpages.py 26.08.26
if len(sys.argv) < 2:
    sys.exit("uso: sync-ghpages.py <versione>   (esempio: 26.08.26)")
VERSIONE = sys.argv[1]
# ⚠️ Two forms, and rightly so: our applications are numbered 26.08.51, the
# kernel meta-package uses the Debian form 7.2.0-1. Only the first used to pass,
# and to publish the kernel one had to bypass this check - that is, remove the
# safety net on the most delicate release.
if not re.match(r"^\d+\.\d+\.\d+(-\d+)?$", VERSIONE):
    sys.exit("versione non riconosciuta: %r (attesa tipo 26.08.26 oppure 7.2.0-1)" % VERSIONE)
print("   allineo GitHub Pages alla %s" % VERSIONE)


def scarica_ricorsivo(sftp, remoto, locale):
    """Copy a whole remote folder, counting the files."""
    n = 0
    os.makedirs(locale, exist_ok=True)
    for voce in sftp.listdir_attr(remoto):
        r = remoto + "/" + voce.filename
        l = os.path.join(locale, voce.filename)
        if voce.st_mode is not None and (voce.st_mode & 0o40000):
            n += scarica_ricorsivo(sftp, r, l)
        else:
            sftp.get(r, l)
            n += 1
    return n


def git(*args, cwd=CLONE):
    r = subprocess.run(["git"] + list(args), cwd=cwd,
                       capture_output=True, text=True)
    if r.returncode != 0 and "nothing to commit" not in (r.stdout + r.stderr):
        print("   git %s -> %s" % (" ".join(args[:2]), (r.stderr or r.stdout).strip()[:200]))
    return r


# --- 1. the archive from the container --------------------------------------
def not_matching(root):
    """The files whose checksum is not the one in the index that lists them.

    The archive is copied file by file while somebody may be adding to it, and a
    copy can stop half way: signed and wrong, apt refuses it on every machine."""
    def wrong(path, digest):
        try:
            with open(path, "rb") as f:
                return hashlib.file_digest(f, "sha256").hexdigest() != digest
        except OSError:
            return True

    bad = []
    for folder, _, files in os.walk(os.path.join(root, "dists")):
        if "Release" in files and "InRelease" in files:
            inside = False
            with io.open(os.path.join(folder, "Release"), encoding="utf-8") as f:
                for line in f:
                    if not line.startswith(" "):
                        inside = line.startswith("SHA256:")
                    elif inside:
                        digest, _, name = line.split()
                        path = os.path.join(folder, *name.split("/"))
                        # an archive lists the plain index and keeps only the packed one
                        if os.path.exists(path) and wrong(path, digest):
                            bad.append(name)
        if "Packages" in files:
            name = ""
            with io.open(os.path.join(folder, "Packages"), encoding="utf-8") as f:
                for line in f:
                    if line.startswith("Filename:"):
                        name = line.split(None, 1)[1].strip()
                    elif line.startswith("SHA256:"):
                        digest = line.split()[1]
                    elif not line.strip() and name:
                        if wrong(os.path.join(root, *name.split("/")), digest):
                            bad.append(name)
                        name = ""
    return bad


butta(SCARICO)
c = paramiko.SSHClient()
# The container password travels in here. Accepting any host key means handing
# it to the first one who gets in the middle on the network: we check it is the
# known one, and if not we stop.
c.load_system_host_keys()
c.set_missing_host_key_policy(paramiko.RejectPolicy())
try:
    c.connect(APT_HOST, username=APT_USER, password=APT_PASS, timeout=40)
except paramiko.SSHException as e:
    sys.exit("   FERMO: la chiave host di %s non e' fra quelle conosciute (%s).\n"
             "   Collegati una volta a mano con «ssh %s@%s» per registrarla."
             % (APT_HOST, e, APT_USER, APT_HOST))
sf = c.open_sftp()
tot = 0
for cartella in ("dists", "pool"):
    tot += scarica_ricorsivo(sf, "/srv/apt/" + cartella,
                             os.path.join(SCARICO, cartella))
# ⚠️ mirrors.list.gpg included: it is the signed list of mirrors, and a client
# falling back to this mirror must find it HERE, otherwise it never discovers
# the new mirrors just when it would need them.
for chiave in ("skillfishos-archive-keyring.asc", "skillfishos-archive-keyring.gpg",
               "mirrors.list.gpg"):
    try:
        sf.get("/srv/apt/" + chiave, os.path.join(SCARICO, chiave))
        tot += 1
    except IOError:
        # not every archive has all three
        pass
sf.close()
c.close()
print("   scaricati dal container: %d file" % tot)
bad = not_matching(SCARICO)
if bad:
    sys.exit("   FERMO: %d file non combaciano con gli indici: %s" % (len(bad), ", ".join(bad[:5])))

# --- 2. the gh-pages branch -------------------------------------------------
butta(CLONE)
def _token():
    """The token, from wherever it is.

    ⚠️ It used to ask only `gh`, which is on the laptop: on a machine that
    publishes by itself the script died with "niente token". The order is that
    of trust: the environment for a single run, the 600 file next to the other
    credentials, and gh last.
    """
    t = os.environ.get("GITHUB_TOKEN", "").strip()
    if t:
        return t
    f = os.path.join(os.path.expanduser("~"), ".skillfishos", "github.env")
    try:
        with open(f, encoding="utf-8") as fh:
            for riga in fh:
                if riga.startswith("GITHUB_TOKEN="):
                    return riga.split("=", 1)[1].strip()
    except OSError:
        # the token file is not on every machine: try the next way, and if there
        # is none the caller says so.
        pass
    try:
        return subprocess.run(["gh", "auth", "token"], capture_output=True, text=True).stdout.strip()
    except OSError:
        return ""


def _url_ssh():
    """The ssh URL, but only when THIS machine's key is authorised.

    Until now the token was the only way in, which meant a token carrying
    admin:org and delete_repo had to travel to whatever machine was doing the
    release, written to a file, every time. With the machine's own key on the
    account there is nothing to carry: the private half never moves and GitHub
    recognises who is knocking.

    GitHub is asked rather than guessed at: a machine whose key is not
    registered gets an empty answer and the caller falls back to the token,
    because not every machine that publishes has a key.
    """
    try:
        r = subprocess.run(["ssh", "-o", "BatchMode=yes",
                            "-o", "StrictHostKeyChecking=accept-new",
                            "-T", "git@github.com"],
                           capture_output=True, text=True, timeout=25)
    except (OSError, subprocess.SubprocessError):
        return ""
    # GitHub greets by name and exits 1: there is no shell, and that is fine
    if "successfully authenticated" in (r.stdout or "") + (r.stderr or ""):
        return re.sub(r"^https://github\.com/", "git@github.com:", REPO)
    return ""


url = _url_ssh()
if url:
    print("   la chiave ssh di questa macchina e' autorizzata: niente token")
else:
    tok = _token()
    if not tok:
        sys.exit("   ne' chiave ssh ne' token: non posso pubblicare")
    url = REPO.replace("https://", "https://MTSistemi:%s@" % tok)
r = subprocess.run(["git", "clone", "--depth", "1", "--branch", "gh-pages", url, CLONE],
                   capture_output=True, text=True)
if r.returncode != 0:
    # git repeats the address in its errors, and the address can hold the token
    sys.exit("   clone fallito: " + re.sub(r"//[^/@\s]+@", "//***@", r.stderr or "")[:300])
print("   ramo gh-pages clonato")

# --- 3. replacement -----------------------------------------------------------
# ONLY dists and pool are replaced: index.html, .nojekyll and .gitattributes
# belong to the site, not the archive, and must be left alone. (.nojekyll in
# particular: without it GitHub Pages ignores folders starting with an
# underscore and the archive would stop working.)
for cartella in ("dists", "pool"):
    butta(os.path.join(CLONE, cartella))
    shutil.copytree(os.path.join(SCARICO, cartella), os.path.join(CLONE, cartella))
# ⚠️ mirrors.list.gpg included: it is the signed list of mirrors, and a client
# falling back to this mirror must find it HERE, otherwise it never discovers
# the new mirrors just when it would need them.
for chiave in ("skillfishos-archive-keyring.asc", "skillfishos-archive-keyring.gpg",
               "mirrors.list.gpg"):
    s = os.path.join(SCARICO, chiave)
    if os.path.exists(s):
        shutil.copy2(s, os.path.join(CLONE, chiave))

rimasti = [n for n in (".nojekyll", "index.html", ".gitattributes")
           if os.path.exists(os.path.join(CLONE, n))]
print("   file del sito lasciati intatti: %s" % ", ".join(rimasti))

# --- 4. check BEFORE publishing ---------------------------------------------
pacchetti = []
for radice, _, files in os.walk(os.path.join(CLONE, "pool")):
    pacchetti += [f for f in files if f.endswith(".deb")]
# ⚠️ We do NOT look for the version in skillfish-base: since only what really
# changes is published, a release may not touch it at all (26.08.45 changed only
# skillfish-hub). Instead we check that the version is in SOME of our packages
# and that the tree is not truncated.
base = [p for p in pacchetti if p.startswith("skillfish-base_")]
con_versione = [p for p in pacchetti if ("_%s_" % VERSIONE) in p]
print("   pacchetti nell'albero: %d, alla %s: %s"
      % (len(pacchetti), VERSIONE, ", ".join(sorted(con_versione)) or "NESSUNO"))
if not base:
    sys.exit("   FERMO: nell'albero non c'e' skillfish-base, e' monco: non pubblico")
if len(pacchetti) < 10:
    sys.exit("   FERMO: solo %d pacchetti nell'albero, sembra monco: non pubblico"
             % len(pacchetti))
if not con_versione:
    sys.exit("   FERMO: nell'albero non c'e' nessun pacchetto alla %s.\n"
             "   Hai gia' fatto «skillfish-rilascio --pubblica» sul container?"
             % VERSIONE)

git("add", "-A")
git("-c", "user.name=SkillFishOS", "-c", "user.email=info@mtsistemi.it",
    "commit", "-m",
    "apt archive %s\n\n"
        "Brings GitHub Pages level with skillfishos.com/apt. Installed images\n"
        "point their apt source at this branch, so while it lags behind, users\n"
        "silently stop receiving fixes and new images are built with stale\n"
        "packages." % VERSIONE)
r = git("push", "origin", "gh-pages")
print("   " + (re.sub(r"//[^/@\s]+@", "//***@", r.stderr or r.stdout).strip().splitlines() or ["push eseguito"])[-1])
if r.returncode != 0:
    sys.exit("   FERMO: GitHub Pages NON e' stato aggiornato")

butta(SCARICO)
butta(CLONE)
print("   copie locali rimosse")

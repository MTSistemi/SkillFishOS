#!/bin/bash
set -e
cd "$(dirname "$0")"

# ⚠️ WHICH EDITION. We publish two and so far this file built only one, with
# the packages of the other inside too. The edition decides three things
# TOGETHER, and getting just one wrong gives an image that looks right and does
# not boot:
#
#   EDIZIONE=generic  kernel X.Y.Z-skillfishos-x64  list 31, not list 30
#   EDIZIONE=bc250    kernel X.Y.Z-skillfishos      list 30, not list 31
#
# X.Y.Z is the one skillfishos-kernel brings (#103), read from our archive further
# down. It was written here by hand, and every new kernel left it behind.
#
# ⚠️ live-build lives in /usr/sbin (debootstrap, mksquashfs, xorriso). A non
# interactive shell, for example that of an ssh connection with a single
# command, does not have that path: the build stopped saying debootstrap is
# missing, although it has always been installed.
case ":$PATH:" in *:/usr/sbin:*) ;; *) PATH="$PATH:/usr/sbin:/sbin" ;; esac
export PATH

EDIZIONE="${EDIZIONE:-generic}"
case "$EDIZIONE" in
    bc250)   CODA="-skillfishos";     VARIANTE="bc250"; DESCR="BC-250 (znver2)" ;;
    generic) CODA="-skillfishos-x64"; VARIANTE="x64";   DESCR="generic x86-64" ;;
    *) echo "EDIZIONE sconosciuta: $EDIZIONE (bc250 o generic)" >&2; exit 2 ;;
esac
# ⚠️ The environment does NOT cross the chroot: live-build runs the hooks
# inside it, and SKILLFISH_KERNEL_VARIANT does not get there. The first "BC-250"
# image came out with the x64 kernel exactly like that. The edition is written
# to a file that goes into the image, and hook 0005 reads it.
install -d config/includes.chroot/etc
# ⚠️ live-build runs as root and leaves its files in includes.chroot with that
# owner: at the second build this file is no longer ours and `>` stops with
# "Permesso negato". Remove it before rewriting it.
VAR_FILE=config/includes.chroot/etc/skillfish-kernel-variant
[ -e "$VAR_FILE" ] && [ ! -w "$VAR_FILE" ] && sudo rm -f "$VAR_FILE"
printf '%s\n' "$VARIANTE" > "$VAR_FILE"
echo "    variante del kernel per gli hook: $VARIANTE"

# ⚠️ THE VERSION NUMBER IS IN iso/VERSIONE, AND THE RULE IS +1 OVER THE LAST
# ONE PUBLISHED ON SOURCEFORGE. Not over the last one built: two different
# images with the same number are the quickest way to lose track of which one
# is running on a machine.
VERSIONE=$(tr -d ' \n' < VERSIONE 2>/dev/null)
[ -n "$VERSIONE" ] || { echo "manca iso/VERSIONE" >&2; exit 2; }

# ⚠️ AND HERE IT IS ACTUALLY CHECKED. The comment above has been there since
# day one and did not prevent two 26.06.6 images while SourceForge had 26.06.4.
ATTESA=$(bash "$(dirname "$0")/../scripts/versione-iso-attesa.sh" 2>/dev/null)
if [ -z "$ATTESA" ]; then
    echo "FERMO: non riesco a chiedere a SourceForge qual e' l'ultima" >&2
    echo "       immagine pubblicata, quindi non so se $VERSIONE e' giusta." >&2
    echo "       Guarda https://sourceforge.net/projects/skillfishos/files/ e," >&2
    echo "       se il numero e' quello, rilancia con SALTA_CONTROLLO_VERSIONE=1" >&2
    [ "${SALTA_CONTROLLO_VERSIONE:-0}" = 1 ] || exit 2
elif [ "$VERSIONE" != "$ATTESA" ]; then
    echo "FERMO: iso/VERSIONE dice $VERSIONE, ma l'ultima pubblicata su" >&2
    echo "       SourceForge chiede la $ATTESA." >&2
    echo "       Il numero e' +1 sull'ULTIMA PUBBLICATA, non sull'ultima" >&2
    echo "       costruita: i file di prova sul disco non contano. Se il nome" >&2
    echo "       e' gia' occupato si sposta il vecchio." >&2
    exit 2
fi
echo "    versione: $VERSIONE (ultima pubblicata + 1)"
NOME_EDIZIONE=$([ "${EDIZIONE:-generic}" = bc250 ] && echo BC250 || echo Generic)
ISO_FINALE="SkillFishOS-${VERSIONE}-Aetherium-${NOME_EDIZIONE}-amd64.iso"

echo "=== SkillFish OS Build ==="
echo "Edizione: $EDIZIONE | Kernel: linux-tkg $DESCR"
echo "Distribution: Debian sid | Desktop: KDE Plasma 6"
echo ""

# The BC-250 hardware list goes only into the board's edition: our Mesa is the
# gfx1013 driver, on an ordinary PC it makes no sense.
LISTA_BC=config/package-lists/30-hardware-bc250.list.chroot
LISTA_PC=config/package-lists/31-hardware-pc.list.chroot
if [ "$EDIZIONE" = "bc250" ]; then DENTRO=$LISTA_BC FUORI=$LISTA_PC; else DENTRO=$LISTA_PC FUORI=$LISTA_BC; fi
if [ -f "$DENTRO.esclusa" ]; then mv "$DENTRO.esclusa" "$DENTRO"; fi
if [ -f "$FUORI" ]; then mv "$FUORI" "$FUORI.esclusa"; fi
[ -f "$DENTRO" ] || { echo "missing: $DENTRO" >&2; exit 2; }


# The version inside the image: the window of Calamares. os-release and the others are
# written by skillfish-base, checked further down against the same number. They used to
# be written here too, and the two could disagree.
BRAND=config/includes.chroot/etc/calamares/branding/skillfish/branding.desc
if [ -f "$BRAND" ]; then
    # ⚠️ shortVersion is there because it was missing: it had stayed at 26.06.3
    # inside a 26.06.5 image, and it shows in the window title.
    sed -i -E "s/^( *shortVersion:).*/\\1 '${VERSIONE}'/;
               s/^( *shortVersionedName:).*/\\1 SkillFishOS ${VERSIONE} Aetherium/;
               s/^( *versionedName:).*/\\1 SkillFishOS ${VERSIONE} Aetherium/;
               s/^( *version:).*/\\1 '${VERSIONE}'/" "$BRAND"
fi

# Prerequisites check
for cmd in lb debootstrap git curl gpg dpkg-deb; do
    if ! command -v "$cmd" &>/dev/null; then
        echo "ERROR: '$cmd' is required. Run: apt-get install live-build debootstrap git curl gnupg"
        exit 1
    fi
done

# Run lb config (fetches keys, configures live-build)
# ⚠️ THE FIVE FILES THAT lb config REGENERATES STAY OWNED BY ROOT.
# live-build runs its steps as root and these five (bootstrap, binary, chroot,
# common, source) keep that owner: at the next build `lb config` can no longer
# rewrite them and stops with "Permission denied". lb config generates them at
# every run and they are in .gitignore: removing them loses nothing.
# ⚠️ Only these five names, never the whole config/: our lists, the hooks and
# includes.chroot are in there.
for f in bootstrap binary chroot common source; do
    if [ -e "config/$f" ] && [ ! -w "config/$f" ]; then sudo rm -f "config/$f"; fi
done
# Same story for .build, the notebook where live-build marks the steps already
# done: it writes it as root and `lb clean` does not touch it.
if [ -d .build ] && [ ! -w .build ]; then sudo rm -rf .build; fi

# ⚠️ THE ARCHIVE CHECK HAS TO BE DONE NOW, NOT LATER.
# Our packages are downloaded from GitHub Pages, which takes a few minutes after
# a push to show the new files. If they are not there, live-build notices AFTER
# the bootstrap, with "Unable to locate package", and by then the chroot has to
# be redone from scratch. A HEAD now costs one second.
ARCHIVIO=https://mtsistemi.github.io/SkillFishOS
INDICE="$ARCHIVIO/dists/aetherium/main/binary-amd64/Packages"
echo ">>> controllo dell'archivio ..."
PKGS=$(curl -fsS --max-time 30 "$INDICE" 2>/dev/null) || {
    echo "L'archivio non risponde: $INDICE" >&2
    echo "Senza quello esce un Debian sid con KDE, non SkillFishOS." >&2
    exit 3
}
field() {   # field <package> <field>: what the index of our archive says
    printf '%s\n' "$PKGS" | awk -v p="Package: $1" -v c="$2:" \
        '$0 == p { f = 1 } f && $1 == c { print $2; exit }'
}
# Every package of ours the lists ask for, not only the last published.
for ATTESO in $(cat config/package-lists/*.list.chroot | grep '^skillfish'); do
    FILE=$(field "$ATTESO" Filename)
    if [ -z "$FILE" ]; then
        echo "L'indice dell'archivio non elenca $ATTESO." >&2
        echo "Hai pubblicato? scripts/pubblica-apt.sh e poi sincronizza-ghpages.py" >&2
        exit 3
    fi
    if ! curl -fsI --max-time 30 "$ARCHIVIO/$FILE" >/dev/null 2>&1; then
        echo "$ATTESO e' nell'indice ma il file non si scarica ancora:" >&2
        echo "   $ARCHIVIO/$FILE" >&2
        echo "GitHub Pages sta ancora pubblicando: aspetta un paio di minuti." >&2
        exit 3
    fi
done
echo "    archivio a posto"

# Issue #103: hook 0005 installs the kernel skillfishos-kernel names, and live-build
# must boot that one: the name comes from the same package.
KPKG=$(field skillfishos-kernel Version)
SAPORE="${KPKG%%-*}$CODA"
export SKILLFISH_LINUX_FLAVOUR="$SAPORE"
echo "    kernel: $SAPORE, the one skillfishos-kernel $KPKG brings"

# The number the installed system will show is in skillfish-base: iso/VERSIONE when the
# package was built. A different one here means that the package was not published again.
BASE_DEB=$(mktemp)
curl -fsS --max-time 120 -o "$BASE_DEB" "$ARCHIVIO/$(field skillfish-base Filename)"
DENTRO_BASE=$(dpkg-deb --fsys-tarfile "$BASE_DEB" | tar xO ./usr/lib/os-release | sed -n 's/^VERSION_ID="\(.*\)"/\1/p')
rm -f "$BASE_DEB"
if [ "$DENTRO_BASE" != "$VERSIONE" ]; then
    echo "STOP: iso/VERSIONE says $VERSIONE, the published skillfish-base says $DENTRO_BASE." >&2
    echo "      The installed system would show the second. Publish skillfish-base again." >&2
    exit 3
fi
echo "    versione dentro l'immagine: $VERSIONE"

echo ">>> Running auto/config ..."
bash auto/config

# Build
# --- WORKAROUND (custom kernel) -------------------------------------------
# With --linux-packages none (kernel installed via hook 0005, not apt),
# live-build's binary_linux-image early-exits and never copies the kernel
# into binary/live, breaking syslinux/grub. Neutralize that gate so it still
# globs chroot/boot/vmlinuz-* into the image.
BLI=/usr/lib/live/build/binary_linux-image
if [ -f "$BLI" ] && ! grep -q 'SKF-patched' "$BLI"; then
    sed -i 's|if \[ "${LB_LINUX_PACKAGES}" = "none" \]|if false  # SKF-patched: kernel from hook 0005|' "$BLI"
    echo "Patched $BLI for custom-kernel binary copy."
fi
# --------------------------------------------------------------------------

echo ">>> Running lb build ..."
lb build noauto 2>&1 | tee build.log
echo ""
echo "=== Build complete ==="
USCITA=$(ls -1 *.hybrid.iso SkillFishOS*.iso 2>/dev/null | head -1)
if [ -n "$USCITA" ] && [ "$USCITA" != "$ISO_FINALE" ]; then
    mv "$USCITA" "$ISO_FINALE"
fi
if [ -f "$ISO_FINALE" ]; then
    sha256sum "$ISO_FINALE" | tee "$ISO_FINALE.sha256"
    ls -lh "$ISO_FINALE"
else
    echo "Nessuna ISO: guarda build.log"
fi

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
    *) echo "unknown EDIZIONE: $EDIZIONE (bc250 or generic)" >&2; exit 2 ;;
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
echo "    kernel variant for the hooks: $VARIANTE"

# ⚠️ THE VERSION NUMBER IS IN iso/VERSION, AND THE RULE IS +1 OVER THE LAST
# ONE PUBLISHED ON SOURCEFORGE. Not over the last one built: two different
# images with the same number are the quickest way to lose track of which one
# is running on a machine.
VERSIONE=$(tr -d ' \n' < VERSION 2>/dev/null)
[ -n "$VERSIONE" ] || { echo "iso/VERSION is missing" >&2; exit 2; }

# ⚠️ AND HERE IT IS ACTUALLY CHECKED. The comment above has been there since
# day one and did not prevent two 26.06.6 images while SourceForge had 26.06.4.
ATTESA=$(bash "$(dirname "$0")/../scripts/expected-iso-version.sh" 2>/dev/null)
if [ -z "$ATTESA" ]; then
    echo "STOP: cannot ask SourceForge which image was published last," >&2
    echo "       so I do not know whether $VERSIONE is right." >&2
    echo "       Look at https://sourceforge.net/projects/skillfishos/files/ and," >&2
    echo "       if the number is right, run again with SALTA_CONTROLLO_VERSIONE=1" >&2
    [ "${SALTA_CONTROLLO_VERSIONE:-0}" = 1 ] || exit 2
elif [ "$VERSIONE" != "$ATTESA" ]; then
    echo "STOP: iso/VERSION says $VERSIONE, but after the last image published" >&2
    echo "       on SourceForge the next one is $ATTESA." >&2
    echo "       The number is +1 over the LAST PUBLISHED, not over the last" >&2
    echo "       built: test files on disk do not count. If the name is" >&2
    echo "       already taken, move the old file aside." >&2
    exit 2
fi
echo "    version: $VERSIONE (last published + 1)"
NOME_EDIZIONE=$([ "${EDIZIONE:-generic}" = bc250 ] && echo BC250 || echo Generic)
ISO_FINALE="SkillFishOS-${VERSIONE}-Aetherium-${NOME_EDIZIONE}-amd64.iso"

echo "=== SkillFish OS Build ==="
echo "Edition: $EDIZIONE | Kernel: linux-tkg $DESCR"
echo "Distribution: Debian 13 | Desktop: KDE Plasma 6"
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
echo ">>> checking the archive ..."
PKGS=$(curl -fsS --max-time 30 "$INDICE" 2>/dev/null) || {
    echo "The archive does not answer: $INDICE" >&2
    echo "Without it you get a Debian with KDE, not SkillFishOS." >&2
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
        echo "The archive index does not list $ATTESO." >&2
        echo "Did you publish? scripts/publish-apt.sh and then sync-ghpages.py" >&2
        exit 3
    fi
    if ! curl -fsI --max-time 30 "$ARCHIVIO/$FILE" >/dev/null 2>&1; then
        echo "$ATTESO is in the index but the file does not download yet:" >&2
        echo "   $ARCHIVIO/$FILE" >&2
        echo "GitHub Pages is still publishing: wait a couple of minutes." >&2
        exit 3
    fi
done
# Debian 13 lacks these, or has them too old: packages/debian-13/extra.sh makes them for
# our archive. Without libdrm our Mesa finds no graphics card, and our settings of the
# installer are for the Calamares of that build.
for ATTESO in ttyd libdrm2 calamares; do
    [ -n "$(field "$ATTESO" Version)" ] || {
        echo "$ATTESO is not in our archive: see packages/debian-13/extra.sh" >&2; exit 3; }
done
echo "    archive is fine"

# Issue #103: hook 0005 installs the kernel skillfishos-kernel names, and live-build
# must boot that one: the name comes from the same package.
KPKG=$(field skillfishos-kernel Version)
SAPORE="${KPKG%%-*}$CODA"
export SKILLFISH_LINUX_FLAVOUR="$SAPORE"
echo "    kernel: $SAPORE, the one skillfishos-kernel $KPKG brings"

# The number the installed system will show is in skillfish-base: iso/VERSION when the
# package was built. A different one here means that the package was not published again.
BASE_DEB=$(mktemp)
curl -fsS --max-time 120 -o "$BASE_DEB" "$ARCHIVIO/$(field skillfish-base Filename)"
DENTRO_BASE=$(dpkg-deb --fsys-tarfile "$BASE_DEB" | tar xO ./usr/lib/os-release | sed -n 's/^VERSION_ID="\(.*\)"/\1/p')
rm -f "$BASE_DEB"
if [ "$DENTRO_BASE" != "$VERSIONE" ]; then
    echo "STOP: iso/VERSION says $VERSIONE, the published skillfish-base says $DENTRO_BASE." >&2
    echo "      The installed system would show the second. Publish skillfish-base again." >&2
    exit 3
fi
echo "    version inside the image: $VERSIONE"

# The priorities of the backports must be there while the packages are installed, and
# skillfish-base brings them only at the end: live-build reads the same file.
cp ../system/etc/apt/preferences.d/skillfishos-backports.pref config/archives/skillfishos-backports.pref.chroot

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

# ⚠️ What an earlier build left is set aside first, and only the name live-build gives
# is taken afterwards. Any *.iso in the folder used to do: after a build that failed, or
# the other edition, an old image got the name and the checksum of the new one.
LB_ISO="SkillFishOS-amd64.hybrid.iso"
for VECCHIA in "$LB_ISO" "$ISO_FINALE"; do
    [ ! -e "$VECCHIA" ] || mv -f "$VECCHIA" "$VECCHIA.precedente"
done
echo ">>> Running lb build ..."
set -o pipefail
if ! lb build noauto 2>&1 | tee build.log || [ ! -f "$LB_ISO" ]; then
    echo "No ISO: look at build.log" >&2
    exit 1
fi
echo ""
echo "=== Build complete ==="
mv "$LB_ISO" "$ISO_FINALE"
sha256sum "$ISO_FINALE" | tee "$ISO_FINALE.sha256"
ls -lh "$ISO_FINALE"

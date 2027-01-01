#!/bin/bash
# Build the skillfishos-kernel wrapper for a given kernel version.
# Usage: build_wrapper.sh <kver> <debver> <reltag> [wrapver] [kver_x64]
#   e.g. build_wrapper.sh 7.2.0-skillfishos 7.2.0-1 kernel-7.2.0-skillfishos
#        build_wrapper.sh 7.2.0-skillfishos 7.2.0-1 kernel-7.2.0-skillfishos 7.2.0-3 7.2.0-skillfishos-x64
#
# ⚠️ DEBVER e WRAPVER sono due cose diverse, e prima erano la stessa.
# DEBVER e' la versione dei .deb del KERNEL, e finisce dentro i nomi dei file
# del rilascio GitHub. WRAPVER e' la versione di QUESTO pacchetto. Tenendole
# unite, per pubblicare un wrapper corretto bisognava ricostruire e
# ripubblicare anche 155 MB di kernel, o il download sarebbe andato a cercare
# un file che non esiste. Senza il quarto argomento, WRAPVER vale DEBVER e
# tutto si comporta come prima.
#
# ⚠️ IL QUINTO ARGOMENTO, e perche' esiste (23/08/2026).
# Questo pacchetto si chiama skillfishos-kernel su OGNI macchina, ma fino a oggi
# scaricava sempre e solo il kernel della BC-250. Su un PC normale quel kernel
# e' tarato znver2 e non parte: l'utente vede GRUB caricare e poi niente. E'
# successo davvero, ed e' la issue #53. Adesso il postinst guarda l'hardware con
# /usr/local/bin/skillfish-is-bc250 — lo stesso controllo che gia' fa da guardia
# ai servizi della scheda — e scarica il flavour giusto. Senza quinto argomento
# non c'e' nessuna alternativa x64 e si comporta come prima.
#
# ⚠️ IL POSTINST SI SCRIVE CON I SEGNAPOSTO, non con un heredoc che espande.
# Prima era un <<EOF non quotato, quindi ogni variabile di ESECUZIONE andava
# scritta \$COSI. Con due flavour e una scelta a tempo di installazione le
# variabili di esecuzione diventano tante, e una barra dimenticata non da'
# errore: da' un postinst che fa la cosa sbagliata in silenzio. Qui l'heredoc e'
# quotato — dentro non si espande NIENTE — e i tre valori noti a tempo di
# costruzione entrano dopo, con una sed su segnaposto @COSI@.
#
# ⚠️ DEB_DIR IS NEEDED: the folder with the .deb files of this kernel, the very ones
# published in the release (searched below it too). Their SHA256 goes into this package,
# which our signed archive vouches for. Until 7.4.0 nothing tied the 150 MB taken from
# GitHub, and installed as root, to anything we had signed.
#   DEB_DIR=~/DEBS-7.4.1 build_wrapper.sh ...
set -euo pipefail
KVER="$1"; DEBVER="$2"; RELTAG="$3"; WRAPVER="${4:-$2}"; KVER_X64="${5:-}"
DEB_DIR="${DEB_DIR:?the folder with the .deb files of this kernel, see the top of this script}"
sha_of() { # sha_of <image|headers> <kernel version>
  local f
  f=$(find "$DEB_DIR" -name "linux-$1-$2_${DEBVER}_amd64.deb" -print -quit)
  [ -n "$f" ] || { echo "ERROR: linux-$1-$2_${DEBVER}_amd64.deb is not in $DEB_DIR" >&2; return 1; }
  sha256sum "$f" | cut -d" " -f1
}
SHA_IMG=$(sha_of image "$KVER"); SHA_HDR=$(sha_of headers "$KVER"); SHA_IMG_X64=""; SHA_HDR_X64=""
if [ -n "$KVER_X64" ]; then SHA_IMG_X64=$(sha_of image "$KVER_X64"); SHA_HDR_X64=$(sha_of headers "$KVER_X64"); fi
OUT=/root/wrap; rm -rf "$OUT"; mkdir -p "$OUT/DEBIAN"

if [ -n "$KVER_X64" ]; then
  DESCR="SkillFishOS kernel (linux-tkg ${KVER} / ${KVER_X64})"
  DESCR2=" Meta-package that downloads and installs the prebuilt linux-tkg kernel (image
 + headers) from the SkillFishOS GitHub release. It picks the right build for the
 machine it is installed on: ${KVER} on an AMD BC-250, ${KVER_X64} on
 any other x86-64 PC. The ~150 MB kernel image is hosted as a release asset
 because GitHub's 100 MB/file limit prevents shipping it in the APT pool."
else
  DESCR="SkillFishOS BC-250 kernel (linux-tkg ${KVER})"
  DESCR2=" Meta-package that downloads and installs the prebuilt linux-tkg ${KVER} kernel
 (image + headers) for the AMD BC-250 from the SkillFishOS GitHub release. The
 ~150 MB kernel image is hosted as a release asset because GitHub's 100 MB/file
 limit prevents shipping it in the APT pool."
fi

cat > "$OUT/DEBIAN/control" <<EOF
Package: skillfishos-kernel
Version: ${WRAPVER}
Architecture: amd64
Maintainer: SkillFishOS <apt@skillfishos.com>
Depends: curl | wget, initramfs-tools, skillfish-base (>= 26.08.27)
Section: kernel
Priority: optional
Description: ${DESCR}
${DESCR2}
EOF

# Heredoc QUOTATO: qui dentro non si espande niente, ne' a tempo di costruzione
# ne' per sbaglio. I valori entrano subito sotto con una sed sui segnaposto.
cat > "$OUT/DEBIAN/postinst" <<'POSTINST'
#!/bin/sh
set -e
BASE="https://github.com/MTSistemi/SkillFishOS/releases/download/@RELTAG@"
DEBVER="@DEBVER@"

# ⚠️ QUALE KERNEL. Il pacchetto e' uno solo ma i kernel sono due, e prendere
# quello sbagliato vuol dire una macchina che non riparte (issue #53). Il
# controllo e' lo stesso che fa da ExecCondition ai servizi della scheda:
# /usr/local/bin/skillfish-is-bc250, spedito da skillfish-base, esce 0 solo su
# una BC-250 vera (CPU e device PCI 0x13fe).
# Se il controllo non c'e' — installazione vecchia, o skillfish-base non ancora
# aggiornato — si ricade sul kernel della BC-250, che e' il comportamento di
# prima: non peggioriamo la situazione di nessuno.
KVER="@KVER@"; SHA_IMG="@SHA_IMG@"; SHA_HDR="@SHA_HDR@"
INSTALL_JOB=""
if [ -n "@KVER_X64@" ]; then
  if [ -x /usr/local/bin/skillfish-is-bc250 ]; then
    if /usr/local/bin/skillfish-is-bc250 >/dev/null 2>&1; then
      KVER="@KVER@"
      echo "skillfishos-kernel: this is a BC-250, using $KVER"
    else
      KVER="@KVER_X64@"; SHA_IMG="@SHA_IMG_X64@"; SHA_HDR="@SHA_HDR_X64@"
      echo "skillfishos-kernel: not a BC-250, using $KVER"
    fi
  else
    echo "skillfishos-kernel: no hardware check available, falling back to $KVER"
  fi
fi

IMG="linux-image-${KVER}_${DEBVER}_amd64.deb"
HDR="linux-headers-${KVER}_${DEBVER}_amd64.deb"
# La cache non e' temporanea apposta: i due .deb devono sopravvivere alla fine
# del postinst, perche' a installarli sara' un lavoro che parte dopo.
CACHE=/var/cache/skillfishos-kernel
dl(){ if command -v curl >/dev/null 2>&1; then curl -fSL "$1" -o "$2"; else wget -O "$2" "$1"; fi && echo "$3  $2" | sha256sum -c --status; }
# " ok installed", not "install ok installed": this package holds the kernel,
# and a held one reads "hold ok installed". Until 7.2.6-2 that made every
# update of this package that kept the same kernel download it again and
# reinstall it over itself (seen on the dev board, 150 MB for nothing).
if dpkg-query -W -f='${Status}' "linux-image-${KVER}" 2>/dev/null | grep -q " ok installed$"; then
  echo "skillfishos-kernel: ${KVER} already installed, skipping download."
elif [ ! -d /run/systemd/system ]; then
  # WITHOUT A RUNNING SYSTEMD NOTHING IS DOWNLOADED (issue #103).
  # The kernel is installed by a job that systemd starts once dpkg lets go of
  # its lock, so without systemd the download only left 150 MB in /var/cache.
  # That is the chroot where live-build makes an image, and there it was worse:
  # skillfish-is-bc250 looks at the build machine, not at the one the image is
  # for. The image build installs the kernel itself (hook 0005), reading which
  # one from /usr/share/skillfishos-kernel/kernel.conf, so the kernel inside an
  # ISO is always the one this package knows about.
  echo "skillfishos-kernel: no running systemd (image build or container), nothing downloaded."
  echo "  on a running system finish with:  sudo dpkg-reconfigure skillfishos-kernel"
else
  echo "skillfishos-kernel: fetching ${KVER} image + headers from GitHub release..."
  mkdir -p "$CACHE"
  if ! dl "$BASE/$IMG" "$CACHE/$IMG" "$SHA_IMG" || ! dl "$BASE/$HDR" "$CACHE/$HDR" "$SHA_HDR"; then
    # No network, or the release out of reach: no reason to break apt. The job below
    # downloads what is missing, now and at every start until it is there.
    echo "skillfishos-kernel: the download did not get through, it is tried again in the background."
    rm -f "$CACHE/$IMG" "$CACHE/$HDR"
  fi
  # ⚠️ QUI NON SI INSTALLA. Un dpkg -i dentro un postinst non puo' prendere il
  # lock del database, perche' ce l'ha dpkg che sta eseguendo questo script.
  # Prima ci provava lo stesso: usciva 100, il pacchetto restava in iF e da quel
  # momento ogni comando apt della macchina falliva, «apt -f install» compreso.
  # Riprodotto in un container pulito il 23/08/2026.
  #
  # ⚠️ WAIT FOR APT, NOT FOR A CLOCK. Until 7.2.9-1 the job ran `dpkg -i` 20 s
  # later. In a long upgrade (742 packages on the home board, 07/10/2026) apt
  # was still running and holding the dpkg lock, so dpkg -i failed, the rm at
  # the end deleted the two .deb anyway, and the machine stayed on its old
  # kernel with this package saying 7.2.9. Nobody was told.
  # apt-get with DPkg::Lock::Timeout waits for the lock instead, and the files
  # are removed only once the kernel is in.
  #
  # ⚠️ AND NOT LOST AT A REBOOT. The job was a transient unit, gone with the
  # machine: it is now skillfishos-kernel-install.service, which starts again at
  # every boot while the file `pending` is there. See kernel-build/pending.
  printf 'KVER=%s\nDEBVER=%s\nBASE=%s\nSHA_IMG=%s\nSHA_HDR=%s\n' "$KVER" "$DEBVER" "$BASE" "$SHA_IMG" "$SHA_HDR" > "$CACHE/pending.new"
  for F in "$CACHE/$IMG" "$CACHE/$HDR" "$CACHE/pending.new"; do [ ! -e "$F" ] || sync "$F" 2>/dev/null || true; done
  rm -f "$CACHE/attempts"
  mv "$CACHE/pending.new" "$CACHE/pending"
  systemctl daemon-reload >/dev/null 2>&1 || true
  INSTALL_JOB=1
  if systemd-run --quiet --on-active=20 --unit=skillfishos-kernel-start \
       systemctl start --no-block skillfishos-kernel-install.service >/dev/null 2>&1; then
    echo "skillfishos-kernel: ${KVER} will be installed in the background once apt has finished."
    echo "  follow it with:  systemctl status skillfishos-kernel-install"
  else
    echo "skillfishos-kernel: ${KVER} will be installed at the next boot."
  fi
fi
deb-systemd-helper enable skillfishos-kernel-install.service >/dev/null 2>&1 || true
# ⚠️ IL BLOCCO, e perche' prima non c'era mai.
# Sta fuori dal ramo perche' non dipende dall'aver scaricato: se il kernel era
# gia' li' — messo a mano dal rilascio GitHub, o perche' e' la macchina su cui
# l'abbiamo costruito — restava senza.
# E soprattutto: `apt-mark hold` scrive le selezioni di dpkg e vuole il lock del
# frontend, che dentro un postinst ce l'ha dpkg stesso. Esce 100 e non fa
# niente. Con `2>/dev/null || true` davanti non se ne accorgeva nessuno, e la
# riga «il kernel e' trattenuto» nella documentazione era falsa da mesi.
# It is tried at once (outside a transaction it works); if that fails, a job
# retries every 10 s for up to an hour, until apt lets go of the lock. A single
# retry after 15 s, as until 7.2.9-1, lost the race to any long upgrade.
# When the install job above was scheduled it holds the kernel itself.
if [ -z "$INSTALL_JOB" ] && ! apt-mark hold "linux-image-${KVER}" "linux-headers-${KVER}" >/dev/null 2>&1; then
  if command -v systemd-run >/dev/null 2>&1; then
    systemd-run --quiet --on-active=15 --unit=skillfishos-kernel-hold \
      /bin/sh -c "for i in \$(seq 1 360); do apt-mark hold linux-image-${KVER} linux-headers-${KVER} >/dev/null 2>&1 && exit 0; sleep 10; done; exit 1" >/dev/null 2>&1 || true
  fi
fi
# update-grub lo fa il lavoro programmato, dopo aver messo il kernel: farlo qui
# rigenererebbe il menu prima che il kernel esista.
exit 0
POSTINST

# I valori noti a tempo di costruzione entrano adesso. Il separatore e' | perche'
# tag e versioni contengono trattini e punti, mai una barra verticale.
sed -i \
  -e "s|@RELTAG@|${RELTAG}|g" \
  -e "s|@DEBVER@|${DEBVER}|g" \
  -e "s|@KVER_X64@|${KVER_X64}|g" \
  -e "s|@KVER@|${KVER}|g" \
  -e "s|@SHA_IMG@|${SHA_IMG}|g" -e "s|@SHA_HDR@|${SHA_HDR}|g" \
  -e "s|@SHA_IMG_X64@|${SHA_IMG_X64}|g" -e "s|@SHA_HDR_X64@|${SHA_HDR_X64}|g" \
  "$OUT/DEBIAN/postinst"
# I due segnaposto non si pestano i piedi: la chiusura e' una @ su entrambi, e
# «@KVER_X64@» non contiene «@KVER@». Il controllo qui sotto e' la rete: se un
# giorno se ne aggiunge uno che collide, il pacchetto non si costruisce invece
# di uscire con una riga sbagliata dentro.
if grep -q '@[A-Z0-9_]*@' "$OUT/DEBIAN/postinst"; then
  echo "ERRORE: segnaposto non sostituiti nel postinst:" >&2
  grep -o '@[A-Z0-9_]*@' "$OUT/DEBIAN/postinst" | sort -u >&2
  exit 1
fi
chmod 0755 "$OUT/DEBIAN/postinst"

# Which kernel this package brings, for the image builds: hook 0005 of the
# live-build tree installs exactly this one, and scripts/build-iso.sh refuses
# to clone a board whose kernel is a different one. Without it the two drifted:
# the live-build hook still fetched 7.2.5 while everything else said 7.2.6, and
# an image that carries an older kernel than the package waits for the next
# kernel release to catch up.
install -d "$OUT/usr/share/skillfishos-kernel"
cat > "$OUT/usr/share/skillfishos-kernel/kernel.conf" <<CONF
# Written by kernel-build/scripts/build-kernel-wrapper.sh: the kernel that
# skillfishos-kernel ${WRAPVER} installs. Shell syntax, read with ".".
RELTAG=${RELTAG}
DEBVER=${DEBVER}
KVER=${KVER}
KVER_X64=${KVER_X64}
SHA_IMG=${SHA_IMG}
SHA_HDR=${SHA_HDR}
SHA_IMG_X64=${SHA_IMG_X64}
SHA_HDR_X64=${SHA_HDR_X64}
CONF
# What installs the downloaded kernel, and what starts it again after a reboot.
PEND="$(cd "$(dirname "${BASH_SOURCE[0]}")/../pending" && pwd)"
install -Dm755 "$PEND/install-pending" "$OUT/usr/lib/skillfishos-kernel/install-pending"
install -Dm644 "$PEND/skillfishos-kernel-install.service" "$OUT/usr/lib/systemd/system/skillfishos-kernel-install.service"
sh -n "$PEND/install-pending" || { echo "ERROR: install-pending is not valid sh" >&2; exit 1; }
cat > "$OUT/DEBIAN/postrm" <<'POSTRM'
#!/bin/sh
set -e
if [ "$1" = remove ] || [ "$1" = purge ]; then
  # a download nobody will install any more
  rm -rf /var/cache/skillfishos-kernel
  deb-systemd-helper purge skillfishos-kernel-install.service >/dev/null 2>&1 || true
fi
exit 0
POSTRM
chmod 0755 "$OUT/DEBIAN/postrm"
sh -n "$OUT/DEBIAN/postrm" || { echo "ERROR: the postrm is not valid sh" >&2; exit 1; }
# ⚠️ NVIDIA ON 7.4. Debian's 550.163.01 does not build there: DKMS fails, and
# with it the kernel's postinst, so linux-image stays half configured and every
# apt command stops (seen on the x64 test machine, 22/12/2026). The fix rides
# in THIS package because it is unpacked well before the kernel, which a job
# installs later. The config files name module and version, so another driver
# version is left alone. See kernel-build/nvidia-dkms.
NV="$(cd "$(dirname "${BASH_SOURCE[0]}")/../nvidia-dkms" && pwd)"
install -Dm755 "$NV/nvidia-dkms-fix" "$OUT/usr/lib/skillfishos-kernel/nvidia-dkms-fix"
install -Dm644 "$NV/nvidia-550-linux-7.4.patch" "$OUT/usr/lib/skillfishos-kernel/nvidia-550-linux-7.4.patch"
: > "$OUT/DEBIAN/conffiles"
for M in nvidia-current nvidia-current-open; do
  install -Dm644 "$NV/dkms-nvidia-current.conf" "$OUT/etc/dkms/$M-550.163.01.conf"
  echo "/etc/dkms/$M-550.163.01.conf" >> "$OUT/DEBIAN/conffiles"
done
sh -n "$OUT/usr/lib/skillfishos-kernel/nvidia-dkms-fix" || { echo "ERROR: nvidia-dkms-fix is not valid sh" >&2; exit 1; }
# Un postinst che non e' sh valido rompe l'installazione a casa dell'utente, non
# qui: si controlla adesso.
sh -n "$OUT/DEBIAN/postinst" || { echo "ERRORE: il postinst non e' sh valido" >&2; exit 1; }

# ⚠️ LA SCHEDA E L'ICONA VANNO QUI, non in scripts/build-debs-ci.sh.
# Questo .deb lo scrive questo file, e per questo era l'unico nostro pacchetto
# che nell'Hub restava senza descrizione tradotta, senza icona e senza note.
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"   # la radice del repo, presa da dove sta questo script
install -Dm644 "$SRC/kernel-build/os.skillfish.kernel-image.metainfo.xml" "$OUT/usr/share/metainfo/os.skillfish.kernel-image.metainfo.xml"
install -Dm644 "$SRC/system/usr/share/icons/hicolor/scalable/apps/skillfishos-kernel.svg" "$OUT/usr/share/icons/hicolor/scalable/apps/skillfishos-kernel.svg"
for M in 48 128 256; do
  install -Dm644 "$SRC/system/usr/share/icons/hicolor/${M}x${M}/apps/skillfishos-kernel.png" "$OUT/usr/share/icons/hicolor/${M}x${M}/apps/skillfishos-kernel.png"
done
dpkg-deb --root-owner-group --build "$OUT" "/root/skillfishos-kernel_${WRAPVER}_amd64.deb"
echo "=== built ==="; dpkg-deb -I "/root/skillfishos-kernel_${WRAPVER}_amd64.deb" | grep -E 'Package|Version|Description' | head -3
echo "--- quale kernel sceglie il postinst ---"; grep -nE 'KVER="|skillfish-is-bc250' "$OUT/DEBIAN/postinst" | head -8

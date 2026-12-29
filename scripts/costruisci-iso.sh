#!/bin/bash
# Builds the live-build image with KDE. To be run on the BC-250.
#
#   scripts/costruisci-iso.sh              build from scratch
#   scripts/costruisci-iso.sh riprendi     resume after an interruption
#
# The board is also the home console: build at low CPU and disk priority, so
# anyone who starts playing does not notice. It takes longer, but nobody is in a
# hurry.
#
# Do not call "lb build" directly: build.sh first patches live-build (which with
# --linux-packages none would never copy the kernel into the image) and then
# calls lb. Skipping it would produce an ISO without a kernel.
#
# ⚠️ WHAT HAPPENED ON 15/08/2026, THE REASON FOR THE "riprendi" MODE
# The build died at the end of the chroot stage with
#     umount: .../chroot/proc: target is busy
# with not a single process using that mount point (checked with fuser and by
# reading /proc/*/root): it is a mount propagated to another namespace, and only
# `umount -l` detaches it. Starting over would have meant redoing hours of chroot
# for a ten-second defect.
#
# And there was a second blow behind it: the tail of `lb chroot` writes
# `chroot.files` (chroot:64, `Chroot chroot "ls -lR" > chroot.files`). Dying
# before that, it had not written it, and the final stage stopped right away with
#     cp: cannot stat 'chroot.files': No such file or directory
# An error that does not name the real cause and is easily taken for something else.
set -u
export LC_ALL=C

MODO="${1:-daccapo}"
QUI="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ALBERO="$QUI/iso"
LOG=/root/build-live-kde.log

cd "$ALBERO" || { echo "ALBERO ASSENTE: $ALBERO"; exit 1; }

# --- leftovers of an interrupted build --------------------------------------
# They must always be removed, even before a build from scratch: `rm -rf chroot`
# on a folder with a mount inside fails halfway and leaves a maimed tree, which
# then gives incomprehensible errors three stages later.
pulisci_montaggi() {
    local trovati=0
    while read -r M; do
        [ -n "$M" ] || continue
        umount -l "$M" 2>/dev/null && echo "   staccato $M"
        trovati=$((trovati + 1))
    done < <(awk -v p="$ALBERO/chroot" '$5 ~ "^" p {print $5}' /proc/self/mountinfo | tac)
    [ "$trovati" -eq 0 ] && echo "   nessun montaggio residuo"
    return 0
}

echo "=== montaggi rimasti da prima ==="
pulisci_montaggi

if [ "$MODO" = "riprendi" ]; then
    echo
    echo "=== ripresa: si rifa' solo quello che manca ==="
    # chroot.files: if the chroot is complete but the file is missing, regenerate
    # it with the same live-build command instead of redoing everything.
    if [ -d chroot/usr ] && [ ! -f chroot.files ]; then
        echo "   chroot.files mancante, lo rigenero (come fa lb chroot)"
        chroot chroot ls -lR > chroot.files 2>/dev/null
        echo "   $(wc -l < chroot.files) righe"
    fi
    echo "   fasi gia' concluse: $(ls .build 2>/dev/null | wc -l)"
    date '+   inizio: %H:%M:%S'
    nice -n 19 ionice -c3 lb binary noauto > /root/build-binary.log 2>&1
    ESITO=$?
    date '+   fine:   %H:%M:%S'
    echo "   codice di uscita: $ESITO"
    ls -lh "$ALBERO"/*.iso 2>/dev/null | sed 's/^/   /' || echo "   nessuna ISO"
    exit $ESITO
fi

echo
echo "=== stato di partenza ==="
echo "   live-build: $(dpkg-query -W -f='${Version}' live-build 2>/dev/null)"
echo "   spazio: $(df -h --output=avail / | tail -1 | tr -d ' ')"
echo "   carico: $(uptime | sed 's/.*load average: //')"

echo
echo "=== l'albero e' quello giusto? ==="
if [ -f config/package-lists/10-desktop-kde.list.chroot ]; then
    echo "   lista KDE presente ($(grep -vc '^#\|^$' config/package-lists/10-desktop-kde.list.chroot) pacchetti)"
else
    echo "   ERRORE: manca la lista KDE, l'albero e' ancora quello vecchio"; exit 1
fi
[ -f config/package-lists/10-desktop-hyprland.list.chroot ] && { echo "   ERRORE: c'e' ancora la lista Hyprland"; exit 1; }
# The kernel is the one skillfishos-kernel names (#103): the hook must read it
# from the package, and the package must be in the list.
grep -q 'skillfishos-kernel/kernel.conf' config/hooks/normal/0005-install-tkg-kernel.hook.chroot \
    && grep -qx 'skillfishos-kernel' config/package-lists/70-skillfish.list.chroot \
    && echo "   kernel: the one skillfishos-kernel names" \
    || { echo "   ERROR: hook 0005 or the package list does not take the kernel from skillfishos-kernel"; exit 1; }
# skillfish-base brings the scripts of ours: a copy in includes.chroot is laid over the
# packaged one, and it had stayed behind.
if ls config/includes.chroot/usr/local/bin/skillfish-* >/dev/null 2>&1; then
    echo "   ERROR: config/includes.chroot/usr/local/bin holds copies of our scripts"; exit 1
fi

echo
echo "=== le correzioni ci sono tutte? ==="
# Each one cost an installation test to find. Building an image without it would
# mean redoing everything: better to stop now than find out in three hours.
controlla() {   # $1 = description, $2 = file, $3 = text that must be there
    if grep -q -- "$3" "$2" 2>/dev/null; then
        echo "   $1"
    else
        echo "   ERRORE: manca $1"
        echo "          atteso \"$3\" dentro $2"
        exit 1
    fi
}
controlla "Flatpak non si scarica dentro la RAM della live" \
    config/hooks/normal/0070-flatpak-setup.hook.chroot 'ConditionKernelCommandLine=!boot=live'
controlla "vmlinuz riscritto senza buchi (issue #12)" \
    'config/includes.chroot/etc/calamares/modules/shellprocess@boot_reconfigure.conf' 'skillfish-fix-boot-extents'
controlla "Kbuild per il modulo nct6687 (issue #30)" \
    config/hooks/normal/0050-nct6687.hook.chroot 'Kbuild'
controlla "un modulo rotto non ferma l'installazione" \
    'config/includes.chroot/etc/calamares/modules/shellprocess@boot_reconfigure.conf' 'update-initramfs'
controlla "sessione live: accesso, blocco schermo, icona" \
    config/hooks/normal/0112-live-session-setup.hook.chroot 'skillfish-prepara-live'
controlla "servizio snapshot abilitato" \
    config/hooks/normal/0090-snapper-grub-btrfs.hook.chroot 'systemctl enable skillfish-firstboot-snapshots'
controlla "zstd, o l'initrd esce compresso con gzip" \
    config/package-lists/00-base.list.chroot 'zstd'
controlla "i servizi vengono abilitati E verificati" \
    config/hooks/normal/0140-abilita-servizi.hook.chroot 'skillfish-core-unlock'
[ -f config/bootloaders/splash.svg ] \
    && echo "   menu di avvio col nostro marchio" \
    || { echo "   ERRORE: manca config/bootloaders/splash.svg"; exit 1; }
[ -f config/hooks/normal/0112-live-autologin-session.hook.chroot ] \
    && { echo "   ERRORE: c'e' ancora il vecchio hook 0112-live-autologin-session"; exit 1; }

echo
echo "=== la ISO precedente si mette da parte, non si butta ==="
# It is the only image we know installs and boots: until the new one is tested,
# the old one stays as the safety net.
for I in "$ALBERO"/*.iso; do
    [ -e "$I" ] || continue
    mv -f "$I" "$I.precedente"
    echo "   messa da parte: $(basename "$I").precedente"
done

echo
echo "=== pulizia ==="
lb clean --purge >/dev/null 2>&1 || true
pulisci_montaggi
rm -rf .build cache/stages chroot binary 2>/dev/null || true
echo "   fatto"

echo
echo "=== avvio (priorita' bassa, registro in $LOG) ==="
date '+   inizio: %H:%M:%S'
nice -n 19 ionice -c3 ./build.sh > "$LOG" 2>&1
ESITO=$?
date '+   fine:   %H:%M:%S'
echo "   codice di uscita: $ESITO"

if [ $ESITO -ne 0 ]; then
    echo
    echo "   La costruzione si e' interrotta. Se il chroot e' completo"
    echo "   (iso/chroot/usr esiste), quasi sempre basta:"
    echo "       scripts/costruisci-iso.sh riprendi"
    echo "   invece di rifare tutto da capo."
fi

echo
echo "=== cosa e' uscito ==="
ls -lh "$ALBERO"/*.iso 2>/dev/null | sed 's/^/   /' || echo "   nessuna ISO prodotta"
echo
echo "=== ultime righe del registro ==="
tail -25 "$LOG" | sed 's/^/   /'
exit $ESITO

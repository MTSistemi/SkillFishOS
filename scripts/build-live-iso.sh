#!/bin/bash
# Builds the live-build image with KDE. To be run on the BC-250.
#
#   scripts/build-live-iso.sh              build from scratch
#   scripts/build-live-iso.sh riprendi     resume after an interruption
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

cd "$ALBERO" || { echo "TREE MISSING: $ALBERO"; exit 1; }

# --- leftovers of an interrupted build --------------------------------------
# They must always be removed, even before a build from scratch: `rm -rf chroot`
# on a folder with a mount inside fails halfway and leaves a maimed tree, which
# then gives incomprehensible errors three stages later.
pulisci_montaggi() {
    local trovati=0
    while read -r M; do
        [ -n "$M" ] || continue
        umount -l "$M" 2>/dev/null && echo "   detached $M"
        trovati=$((trovati + 1))
    done < <(awk -v p="$ALBERO/chroot" '$5 ~ "^" p {print $5}' /proc/self/mountinfo | tac)
    [ "$trovati" -eq 0 ] && echo "   no leftover mounts"
    return 0
}

echo "=== mounts left over from before ==="
pulisci_montaggi

if [ "$MODO" = "riprendi" ]; then
    echo
    echo "=== resume: only what is missing is done again ==="
    # chroot.files: if the chroot is complete but the file is missing, regenerate
    # it with the same live-build command instead of redoing everything.
    if [ -d chroot/usr ] && [ ! -f chroot.files ]; then
        echo "   chroot.files missing, generating it again (as lb chroot does)"
        chroot chroot ls -lR > chroot.files 2>/dev/null
        echo "   $(wc -l < chroot.files) lines"
    fi
    echo "   stages already done: $(ls .build 2>/dev/null | wc -l)"
    date '+   start:  %H:%M:%S'
    nice -n 19 ionice -c3 lb binary noauto > /root/build-binary.log 2>&1
    ESITO=$?
    date '+   end:    %H:%M:%S'
    echo "   exit code: $ESITO"
    ls -lh "$ALBERO"/*.iso 2>/dev/null | sed 's/^/   /' || echo "   no ISO"
    exit $ESITO
fi

echo
echo "=== starting state ==="
echo "   live-build: $(dpkg-query -W -f='${Version}' live-build 2>/dev/null)"
echo "   free space: $(df -h --output=avail / | tail -1 | tr -d ' ')"
echo "   load: $(uptime | sed 's/.*load average: //')"

echo
echo "=== is this the right tree? ==="
if [ -f config/package-lists/10-desktop-kde.list.chroot ]; then
    echo "   KDE list present ($(grep -vc '^#\|^$' config/package-lists/10-desktop-kde.list.chroot) packages)"
else
    echo "   ERROR: the KDE list is missing, the tree is still the old one"; exit 1
fi
[ -f config/package-lists/10-desktop-hyprland.list.chroot ] && { echo "   ERROR: the Hyprland list is still there"; exit 1; }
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
echo "=== are all the fixes there? ==="
# Each one cost an installation test to find. Building an image without it would
# mean redoing everything: better to stop now than find out in three hours.
controlla() {   # $1 = description, $2 = file, $3 = text that must be there
    if grep -q -- "$3" "$2" 2>/dev/null; then
        echo "   $1"
    else
        echo "   ERROR: missing: $1"
        echo "          expected \"$3\" in $2"
        exit 1
    fi
}
controlla "Flatpak does not download into the RAM of the live system" \
    ../system/etc/systemd/system/skillfish-firstboot-flatpaks.service 'ConditionKernelCommandLine=!boot=live'
controlla "vmlinuz rewritten without holes (issue #12)" \
    'config/includes.chroot/etc/calamares/modules/shellprocess@boot_reconfigure.conf' 'skillfish-fix-boot-extents'
controlla "Kbuild for the nct6687 module (issue #30)" \
    config/hooks/normal/0050-nct6687.hook.chroot 'Kbuild'
controlla "a broken module does not stop the installation" \
    'config/includes.chroot/etc/calamares/modules/shellprocess@boot_reconfigure.conf' 'update-initramfs'
controlla "live session: login, screen lock, icon" \
    config/hooks/normal/0112-live-session-setup.hook.chroot 'skillfish-prepara-live'
controlla "snapshot service enabled" \
    config/hooks/normal/0090-snapper-grub-btrfs.hook.chroot 'systemctl enable skillfish-firstboot-snapshots'
controlla "zstd, or the initrd comes out compressed with gzip" \
    config/package-lists/00-base.list.chroot 'zstd'
controlla "the services are enabled AND checked" \
    config/hooks/normal/0140-enable-services.hook.chroot 'skillfish-core-unlock'
[ -f config/bootloaders/splash.svg ] \
    && echo "   boot menu with our brand" \
    || { echo "   ERROR: config/bootloaders/splash.svg is missing"; exit 1; }
[ -f config/hooks/normal/0112-live-autologin-session.hook.chroot ] \
    && { echo "   ERROR: the old hook 0112-live-autologin-session is still there"; exit 1; }

echo
echo "=== the previous ISO is set aside, not thrown away ==="
# It is the only image we know installs and boots: until the new one is tested,
# the old one stays as the safety net.
for I in "$ALBERO"/*.iso; do
    [ -e "$I" ] || continue
    mv -f "$I" "$I.precedente"
    echo "   set aside: $(basename "$I").precedente"
done

echo
echo "=== cleanup ==="
lb clean --purge >/dev/null 2>&1 || true
pulisci_montaggi
rm -rf .build cache/stages chroot binary 2>/dev/null || true
echo "   done"

echo
echo "=== start (low priority, log in $LOG) ==="
date '+   start:  %H:%M:%S'
nice -n 19 ionice -c3 ./build.sh > "$LOG" 2>&1
ESITO=$?
date '+   end:    %H:%M:%S'
echo "   exit code: $ESITO"

if [ $ESITO -ne 0 ]; then
    echo
    echo "   The build stopped. If the chroot is complete"
    echo "   (iso/chroot/usr exists), this is almost always enough:"
    echo "       scripts/build-live-iso.sh riprendi"
    echo "   instead of doing everything again."
fi

echo
echo "=== what came out ==="
ls -lh "$ALBERO"/*.iso 2>/dev/null | sed 's/^/   /' || echo "   no ISO produced"
echo
echo "=== last lines of the log ==="
tail -25 "$LOG" | sed 's/^/   /'
exit $ESITO

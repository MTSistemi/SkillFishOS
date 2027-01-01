#!/bin/bash
# SkillFishOS first-boot: set up snapper + grub-btrfs on the INSTALLED system.
#
# Calamares installs the root as the btrfs subvolume /@ (+ /@home /@cache /@log)
# but does NOT create a .snapshots subvolume, so snapper has nowhere to store
# snapshots and grub-btrfs lists nothing -> after `apt upgrade` there are no
# restore points in GRUB. This service fixes that once, on the first boot of a
# real install (it is a no-op on the live ISO, whose root is an overlay).
set -uo pipefail
MARK=/var/lib/skillfish/.snapshots-setup-done
mkdir -p /var/lib/skillfish

log(){ echo "[skillfish-firstboot-snapshots] $*"; }

ROOTFS=$(findmnt -no FSTYPE / 2>/dev/null || echo none)
if [ "$ROOTFS" != "btrfs" ]; then
  # live overlay or non-btrfs install: nothing to do
  touch "$MARK"; exit 0
fi

# The marker alone is NOT proof that the work was done.
# The ISO is a snapshot of the build machine, where snapshots were already
# configured: the marker ended up inside the squashfs (found dated 7 June on an
# installation of 11 August) and this service was skipped on EVERY installed
# machine. Result: /.snapshots stayed a normal folder, snapper-boot died with
# ".snapshots is not a btrfs subvolume" and there was not a single restore point -
# precisely the safety net we promise to those running sid.
# From here on the truth is the filesystem, not the marker.
# How many snapshots to keep. Five updates in all, and not out of meanness: on sid
# the updates are large and frequent, and every snapshot holds on to the old blocks.
# With the earlier values (10 numbered + 6 important + 5 hourly + 7 daily) the disk
# filled up quickly.
#   3 ordinary updates    a pre and a post each
#   2 important ones      kernel, systemd, GRUB: marked by skillfish-snapshot-important
#   + point zero          "SkillFishOS - clean install", which never expires
# ⚠️ snapper counts SNAPSHOTS, not pairs. With 3 and 2 there was room for an update
# and a half, and since snapper-boot added one more at every start (see below), three
# starts after an update the way back from it was gone.
# The timeline is off: on a home console an hourly snapshot only means using up
# disk without anyone ever looking at them.
LIMITI="TIMELINE_CREATE=no TIMELINE_CLEANUP=yes NUMBER_CLEANUP=yes
        NUMBER_LIMIT=6 NUMBER_LIMIT_IMPORTANT=4
        EMPTY_PRE_POST_CLEANUP=yes
        TIMELINE_LIMIT_HOURLY=0 TIMELINE_LIMIT_DAILY=0 TIMELINE_LIMIT_WEEKLY=0
        TIMELINE_LIMIT_MONTHLY=0 TIMELINE_LIMIT_YEARLY=0"

# The limits are ALWAYS reapplied, even when the rest is already in place: written
# only at first configuration, changing them in an update would have no effect on
# those who have already installed.
# We go through the daemon when it is there, and write the file by hand only if not.
# With --no-dbus the file is written correctly, but snapperd, if running, keeps
# using the values it has in memory: `get-config` reports the old limits and above
# all the automatic cleanup keeps working with those until the reboot. Measured:
# file NUMBER_LIMIT="3", daemon convinced it was 10.
applica_limiti() {
  # shellcheck disable=SC2086
  snapper -c root set-config $LIMITI >/dev/null 2>&1 && return 0
  # shellcheck disable=SC2086
  snapper --no-dbus -c root set-config $LIMITI >/dev/null 2>&1 || return 1
  # written without the daemon: if it is running, it must be brought in line
  systemctl try-restart snapperd.service >/dev/null 2>&1 || true
}

# The snapshot at every start took the place of the ones of the updates, and holds
# nothing they do not. Once: whoever turns it back on finds it on.
BOOT_OFF=/var/lib/skillfish/.snapper-boot-off
if [ ! -e "$BOOT_OFF" ] && systemctl disable --now snapper-boot.timer >/dev/null 2>&1; then
  : > "$BOOT_OFF"
fi

# "Start this kernel once" is a note that GRUB tears off as it reads it. On btrfs it
# can from 2.14 on, in a corner of the disk of its own (env_block); on an encrypted
# disk it still cannot, and "once" would mean every time. We got here, so the note has
# been read, unless it was written after this start (this service restarted by hand).
ENV=/boot/grub/grubenv
STARTED=$(awk '/^btime / {print $2}' /proc/stat)
if [ -f "$ENV" ] && [ "$(stat -c %Y "$ENV")" -lt "${STARTED:-0}" ] && command -v grub-editenv >/dev/null 2>&1; then
  NOTE=$(grub-editenv - list 2>/dev/null)
  case "$NOTE" in
    *env_block=*) ;;
    *next_entry=?*) grub-editenv - unset next_entry && log "the kernel to start once has been started" ;;
  esac
fi

if snapper --no-dbus -c root get-config >/dev/null 2>&1; then
  applica_limiti || true
  snapper -c root cleanup number   >/dev/null 2>&1 || true
  snapper -c root cleanup timeline >/dev/null 2>&1 || true
  # The menu of GRUB must not offer the ones just deleted. Later, with the desktop up:
  # it takes ten seconds, and only when something changed.
  systemctl start --no-block skillfish-snapshot-menu.service >/dev/null 2>&1 || true
fi

# grub-btrfsd stays OFF, on purpose (issue #29).
# It should update the restore entries in the boot menu by itself, and it does not:
# on a 26.06.3 installed in a virtual machine it wrote at every boot
#   grub-btrfsd: [!] Error during grub menu creation (grub/ grub-btrfs error)
# and the PRE-update snapshot did not show in the menu, that is, it was missing
# right when needed. We regenerate the menu ourselves with skillfish-snapshot-menu,
# called by the apt hook 99-skillfish-snapshots and below here at first boot: the
# generator works, the problem was only who called it.
# It is masked rather than just disabled because an update of the grub-btrfs
# package would re-enable it, and we would get the error at every boot again
# without knowing where it comes from.
systemctl disable --now grub-btrfsd.service >/dev/null 2>&1 || true
systemctl mask grub-btrfsd.service >/dev/null 2>&1 || true
# ⚠️ It goes BEFORE the early exit below, not after, because otherwise it never
#    reaches those who have already done the first boot - that is every installed
#    26.06.3, exactly the people who opened issue #29. These are idempotent
#    commands: running them again at every boot costs nothing.
# grub-btrfs.path must be turned off too: it wakes the daemon, and with the daemon
# masked the only effect would be to change the error, not to remove it.
systemctl disable --now grub-btrfs.path >/dev/null 2>&1 || true
systemctl mask grub-btrfs.path >/dev/null 2>&1 || true

if [ -e "$MARK" ] && btrfs subvolume show /.snapshots >/dev/null 2>&1; then
  exit 0
fi
rm -f "$MARK"

# 1. ensure /.snapshots is a real btrfs subvolume with a valid snapper config
if ! btrfs subvolume show /.snapshots >/dev/null 2>&1; then
  log "creating snapper 'root' config + .snapshots subvolume"
  [ -d /.snapshots ] && rmdir /.snapshots 2>/dev/null || true
  snapper --no-dbus -c root delete-config >/dev/null 2>&1 || true
  if ! snapper --no-dbus -c root create-config / >/dev/null 2>&1; then
    log "create-config failed, creating subvolume manually"
    btrfs subvolume create /.snapshots >/dev/null 2>&1 || true
    chmod 750 /.snapshots 2>/dev/null || true
  fi
fi

# 2. i limiti, sulla configurazione appena creata
# shellcheck disable=SC2086
snapper --no-dbus -c root set-config $LIMITI >/dev/null 2>&1 || true

# 3. enable the snapshot services on the installed system
# No snapper-timeline.timer: the timeline is off on purpose.
systemctl enable --now snapperd.service snapper-cleanup.timer >/dev/null 2>&1 || true
systemctl disable --now snapper-timeline.timer >/dev/null 2>&1 || true

# 4. first restore point + regenerate GRUB so grub-btrfs shows it
snapper --no-dbus -c root create -d "SkillFishOS - clean install" >/dev/null 2>&1 || true
if command -v update-grub >/dev/null 2>&1; then
  update-grub >/dev/null 2>&1 || true
else
  grub-mkconfig -o /boot/grub/grub.cfg >/dev/null 2>&1 || true
fi

# The marker is written only if the work really SUCCEEDED: if we wrote it anyway,
# an error here would turn into "already done" forever.
if btrfs subvolume show /.snapshots >/dev/null 2>&1; then
  log "done"
  touch "$MARK"
else
  log "WARNING: /.snapshots is not a btrfs subvolume, trying again at the next start"
fi

# No `systemctl disable`: the service used to disable itself after the first success,
# so it ended up already disabled in the image. Now it stays enabled and at startup
# costs a `findmnt` plus a `btrfs subvolume show`.
exit 0

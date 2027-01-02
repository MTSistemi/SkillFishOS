#!/bin/bash
# Build the SkillFishOS app .debs from the repo sources (CI / clean machine).
# Unlike the on-box builders, every input comes from git — this catches the
# "stale binary packaged into a new version" failure mode before publishing.
set -euo pipefail
cd "$(dirname "$0")/.."
VER="${1:-0.0~ci$(date +%Y%m%d)}"
OUT="${OUT:-/tmp/sfx-debs}"
rm -rf "$OUT"; mkdir -p "$OUT/out"

# Every put/opt/putdir records the SOURCE in .sources. It is used to generate the
# package changelog from the commits that really touch ITS files, instead of a
# generic text that is the same for all.

note_src() { mkdir -p "$OUT/$1"; echo "$2" >> "$OUT/$1/.sources"; }

put() { # put <pkg> <mode> <src> <dest-rel>
  [ -f "$3" ] || { echo "FATAL: missing source file $3" >&2; exit 1; }
  install -D -m "$2" "$3" "$OUT/$1/$4"
  note_src "$1" "$3"
}
opt() { # like put, but optional
  [ -f "$3" ] && { install -D -m "$2" "$3" "$OUT/$1/$4"; note_src "$1" "$3"; } \
               || echo "  (optional, skipped: $3)"
}
putdir() { # putdir <pkg> <src-dir> <dest-rel-dir>: install a whole tree (0644)
  [ -d "$2" ] || { echo "FATAL: missing source dir $2" >&2; exit 1; }
  local f
  while IFS= read -r f; do
    install -D -m 0644 "$2/$f" "$OUT/$1/$3/$f"
  done < <(cd "$2" && find . -type f ! -name 'icon-theme.cache' -printf '%P\n')
  note_src "$1" "$2"
}
# CHANGELOG AND COPYRIGHT, which were not there at all before.
#
# Our .debs did not even have the /usr/share/doc/<pkg>/ folder. For Debian
# Policy, changelog.Debian.gz and copyright are MANDATORY, not optional: without
# them whoever installs cannot know what changed or under which license they are
# using the software. On a system downloaded from all over the world it is a
# serious gap.
#
# The changelog is NOT filler text: it is generated from the git commits that
# touch the files of THAT package (the list was collected by note_src). If a
# package has not changed, its entry says so instead of making up a line.
docs() { # docs <pkg>
  local p="$1" d="$OUT/$1/usr/share/doc/$1"
  mkdir -p "$d"

  # --- changelog from the real commits ---
  local righe=""
  if [ -f "$OUT/$p/.sources" ] && git -C . rev-parse >/dev/null 2>&1; then
    # shellcheck disable=SC2046
    righe=$(git log -n 12 --no-merges --pretty=format:'%s' -- \
              $(sort -u "$OUT/$p/.sources" | tr '\n' ' ') 2>/dev/null \
            | sed 's/[[:space:]]*$//' | awk 'NF' | head -8)
  fi
  [ -n "$righe" ] || righe="No change to the files of this package in this version."

  {
    printf '%s (%s) unstable; urgency=medium\n\n' "$p" "$VER"
    printf '%s\n' "$righe" | sed 's/^/  * /'
    printf '\n -- SkillFishOS <info@skillfishos.com>  %s\n' "$(date -R)"
  } > "$d/changelog.Debian"
  gzip -9n -f "$d/changelog.Debian"

  # --- copyright ---
  cat > "$d/copyright" <<COPY
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: SkillFishOS
Source: https://github.com/skillfishos/SkillFishOS

Files: *
Copyright: 2026 Mattia Tadini and SkillFishOS contributors
License: GPL-3+
 This program is free software: you can redistribute it and/or modify it under
 the terms of the GNU General Public License as published by the Free Software
 Foundation, either version 3 of the License, or (at your option) any later one.
 .
 It is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY,
 without even the implied warranty of MERCHANTABILITY or FITNESS FOR A
 PARTICULAR PURPOSE. See the GNU General Public License for more details.
 .
 On a Debian system the full text of the GPL version 3 is in
 /usr/share/common-licenses/GPL-3.
COPY
}

ctrl() { # ctrl <pkg> <depends> <desc-first-line> [<corpo>]
  mkdir -p "$OUT/$1/DEBIAN"
  docs "$1"
  # ⚠️ THE BODY OF THE DESCRIPTION IS READ BY THE HUB AND BY `apt show`.
  # Until 22/08 there was a single line here, «built from git by CI»: whoever
  # opened the page of one of our packages only read that it had been compiled.
  # In control every body line must be indented by one space and empty lines
  # become a dot: sed does exactly that.
  { printf 'Package: %s\nVersion: %s\nArchitecture: all\nMaintainer: SkillFishOS <info@skillfishos.com>\nDepends: %s\nSection: utils\nPriority: optional\nHomepage: https://skillfishos.com\nDescription: %s\n' \
      "$1" "$VER" "$2" "$3"
    if [ -n "${4:-}" ]; then
      printf '%s\n' "$4" | sed 's/^[[:space:]]*$/./; s/^/ /'
      printf ' .\n Part of SkillFishOS.\n'
    else
      printf ' Part of SkillFishOS.\n'
    fi
  } > "$OUT/$1/DEBIAN/control"
  printf '#!/bin/sh\nset -e\nupdate-desktop-database -q 2>/dev/null || true\ngtk-update-icon-cache -q -f /usr/share/icons/hicolor 2>/dev/null || true\nappstreamcli refresh-cache --force >/dev/null 2>&1 || true\nexit 0\n' > "$OUT/$1/DEBIAN/postinst"
  chmod 0755 "$OUT/$1/DEBIAN/postinst"
}
shot() { # shot <pkg> <metainfo-path>: install metainfo + its referenced screenshots
  put "$1" 0644 "$2" "usr/share/metainfo/$(basename "$2")"
  for s in $(grep -oE 'screenshots/[A-Za-z0-9._-]+' "$2" | sed 's#screenshots/##' | sort -u); do
    opt "$1" 0644 "screenshots/$s" "usr/share/skillfish/screenshots/$s"
  done
}

# Commands a person types after sudo. Since 1.9.17p2-8 Debian's sudo no longer looks
# in /usr/local/bin, so `sudo skillfish-rollback` answered "command not found".
# A link in /usr/bin gives the name back without touching the policy of sudo.
typed() { # typed <pkg> <command>...
  local p="$1" c; shift
  mkdir -p "$OUT/$p/usr/bin"
  for c in "$@"; do
    [ -x "$OUT/$p/usr/local/bin/$c" ] || { echo "typed: $c is not in $p" >&2; exit 1; }
    ln -sf "../local/bin/$c" "$OUT/$p/usr/bin/$c"
  done
}

P=skillfish-tuner
# ⚠️ ISSUE #98: `systemctl enable` GOES OUTSIDE `if [ -d /run/systemd/system ]`.
# Inside the ISO chroot that directory does not exist, so every enable written
# inside the guard was skipped and the image shipped the unit off. Enabling only
# writes symlinks and works without a running systemd; starting does not, and
# that is the half that stays inside the guard. skillfish-cu.service was not
# enabled anywhere at all: on every machine installed from an ISO the 40 CU were
# never switched on at boot, and "keep at boot" in the Tuner saved a file that
# nothing read. tests/release checks every unit we ship with an [Install].
# The window is a section of the Control Center since 26.09: this is the launcher.
put $P 0755 apps/control-center/launchers/skillfish-tuner usr/local/bin/skillfish-tuner
put $P 0755 apps/tuner/skillfish-tuner-helper     usr/local/bin/skillfish-tuner-helper
put $P 0755 system/usr/local/bin/skillfish-cu     usr/local/bin/skillfish-cu
# Memory configuration: ours, GPL-3.0. The Tuner used to look for a third-party
# tool in /opt that is not redistributable and did not exist on a machine
# installed from apt: the VRAM entry was there and did not work.
put $P 0755 system/usr/local/bin/skillfish-memcfg usr/local/bin/skillfish-memcfg
typed $P skillfish-cu skillfish-memcfg
# The motherboard sensors. It is in the HUD package for the same reason as the
# helpers below: it is what makes fans visible on any PC, where the Super-I/O
# chips are on the ISA bus and no driver loads by itself. It used to be in NO
# package (only in git and on the board, copied by hand), so on an installed
# machine it did not exist, and with it went the tachometers, voltages and HUD
# fallbacks.
put $P 0755 system/usr/local/bin/skillfish-sensori usr/local/bin/skillfish-sensori
put $P 0644 system/etc/systemd/system/skillfish-sensori.service etc/systemd/system/skillfish-sensori.service
put $P 0755 system/usr/local/bin/skillfish-hud-val usr/local/bin/skillfish-hud-val
put $P 0755 system/usr/local/bin/skillfish-hud-config usr/local/bin/skillfish-hud-config
put $P 0755 system/usr/local/bin/skillfish-hud-bt usr/local/bin/skillfish-hud-bt
# ⚠️ The thread bars are NO LONGER in the conky configuration: this prints them,
# at every round, so they follow the cores that turn on and off. If it is missing
# from the package, the configuration calls a command that does not exist and an
# empty line is left in place of the bars.
put $P 0755 system/usr/local/bin/skillfish-hud-cpubars usr/local/bin/skillfish-hud-cpubars
# The HUD launcher is here and not in its own package because it reads the two
# helpers above: separating them would allow installing it without the sensors it
# needs. It must be an executable file and not a command inside the .desktop:
# KDE turns autostart entries into a systemd service and in that step $HOME stays
# literal, so conky did not find the configuration.
put $P 0755 system/usr/local/bin/skillfish-hud     usr/local/bin/skillfish-hud
# The HUD configurator. It is here and not in its own package because without
# skillfish-hud-config and skillfish-hud-val it would have nothing to configure
# or to show in the preview.
put $P 0755 apps/hud/skillfish-hud-editor usr/local/bin/skillfish-hud-editor
put $P 0644 system/usr/share/applications/os.skillfish.hud.desktop usr/share/applications/os.skillfish.hud.desktop
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-hud.png usr/share/icons/hicolor/48x48/apps/skillfish-hud.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-hud.png usr/share/icons/hicolor/128x128/apps/skillfish-hud.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-hud.png usr/share/icons/hicolor/256x256/apps/skillfish-hud.png
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-hud.svg usr/share/icons/hicolor/scalable/apps/skillfish-hud.svg
put $P 0644 system/usr/share/skillfish/tuner-presets.json usr/share/skillfish/tuner-presets.json
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-tuner.svg usr/share/icons/hicolor/scalable/apps/skillfish-tuner.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-tuner.png usr/share/icons/hicolor/48x48/apps/skillfish-tuner.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-tuner.png usr/share/icons/hicolor/128x128/apps/skillfish-tuner.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-tuner.png usr/share/icons/hicolor/256x256/apps/skillfish-tuner.png
put $P 0644 system/etc/systemd/system/skillfish-cu.service etc/systemd/system/skillfish-cu.service
# umr is NOT ours: it is AMD's, MIT license, and without it skillfish-cu routes
# nothing. No package used to ship it and it was in the images only because the
# ISO clones the development board: whoever installed the .debs elsewhere, or
# built the ISO with live-build, got a CU panel that failed with no explanation.
# Rebuilt without LLVM and without GUI so as not to depend on a soname that
# changes every few months in sid.
put $P 0755 vendor/umr/umr     usr/local/bin/umr
put $P 0644 vendor/umr/LICENSE usr/share/doc/skillfish-tuner/umr-LICENSE
# The program alone reads nothing: it needs the register database.
# ⚠️ We put umr in the package and stopped there. On the second BC-250, installed
# from the ISO made with live-build, the CU service failed and «Stato sistema»
# said 0/40: «Cannot open pci.did». The eggs ISOs did not show it because they
# clone /opt from the development board.
# The path is not our choice: it is the one baked into the binary by umr's CMake
# (UMR_DB_DIR, prefix /usr/local). If umr is rebuilt with a different prefix,
# this must be changed accordingly.
# Only the part this GPU needs: the whole database weighs 94 MB.
putdir $P vendor/umr/database usr/local/share/umr/database
# Calibration of the GPU voltage/frequency curve.
# The checker is compiled, like umr: it wants the OpenCL headers, which may not
# be there where the packages are built. The source is next to it.
put $P 0755 system/usr/local/bin/skillfish-gpu-calibrate usr/local/bin/skillfish-gpu-calibrate
put $P 0755 vendor/gpu-verify/skillfish-gpu-verify       usr/local/bin/skillfish-gpu-verify
put $P 0644 vendor/gpu-verify/skillfish-gpu-verify.c     usr/share/doc/skillfish-tuner/skillfish-gpu-verify.c
put $P 0644 system/etc/systemd/system/skillfish-gpu-calibrate-recovery.service etc/systemd/system/skillfish-gpu-calibrate-recovery.service
opt $P 0644 system/usr/share/polkit-1/actions/os.skillfish.tuner.policy usr/share/polkit-1/actions/os.skillfish.tuner.policy
# The HUD travels inside skillfish-tuner, and so does its store page.
shot $P apps/hud/os.skillfish.hud.metainfo.xml
ctrl $P "python3, python3-pyqt6, polkitd | policykit-1, skillfish-base, libncurses6, libtinfo6, libpciaccess0, zlib1g, skillfish-control-center" "SkillFishOS Tuner - BC-250 hardware control GUI" \
  "Sets the CPU and GPU clocks, the voltage offset, how many compute units are
in use and how much memory the graphics take. Presets from quiet to full, and
a wizard that finds what this chip holds. Also brings the HUD configurator."
# ⚠️ After ctrl, not before: ctrl() writes a default postinst and would overwrite
# it. Here we add enabling the sensor service, as is already done for
# skillfish-unsloth.
printf '#!/bin/sh\nset -e\nupdate-desktop-database -q 2>/dev/null || true\ngtk-update-icon-cache -q -f /usr/share/icons/hicolor 2>/dev/null || true\nappstreamcli refresh-cache --force >/dev/null 2>&1 || true\nsf_enable skillfish-cu.service skillfish-sensori.service skillfish-gpu-calibrate-recovery.service\nif [ -d /run/systemd/system ]; then\n  systemctl daemon-reload || true\n  sf_start skillfish-sensori.service\nfi\nexit 0\n' > "$OUT/$P/DEBIAN/postinst"
chmod 0755 "$OUT/$P/DEBIAN/postinst"

P=skillfish-control-center
# One window for every tool. The old ones (tuner, fan, monitor, kernel-manager,
# ai-panel, snapshots) keep their daemons and helpers and depend on this.
put $P 0755 apps/control-center/skillfish-control-center usr/local/bin/skillfish-control-center
# ⚠️ ONE privileged helper for the whole window, superset of the old tuner
# helper (same JSON-per-line protocol, so the Remote Manager keeps working).
put $P 0755 apps/control-center/skillfish-cc-helper usr/local/bin/skillfish-cc-helper
put $P 0755 apps/control-center/skillfish-freefg usr/local/bin/skillfish-freefg
put $P 0644 apps/control-center/os.skillfish.control-center.policy usr/share/polkit-1/actions/os.skillfish.control-center.policy
# the program itself: a Python package under /usr/share/skillfish/control-center
while IFS= read -r f; do
  put $P 0644 "apps/control-center/sfcc/$f" "usr/share/skillfish/control-center/sfcc/$f"
done < <(cd apps/control-center/sfcc && find . -name '*.py' -printf '%P\n')
# Our d3d12core.dll for the GE-Proton releases with the missing barrier. Built by
# proton/build-d3d12core.sh, which also names the exact sources (LGPL 2.1).
put $P 0644 apps/control-center/proton-fix/GE-Proton11-19.tar.xz usr/share/skillfish/control-center/proton-fix/GE-Proton11-19.tar.xz
put $P 0644 apps/control-center/proton-fix/GE-Proton11-20.tar.xz usr/share/skillfish/control-center/proton-fix/GE-Proton11-20.tar.xz
put $P 0644 apps/control-center/os.skillfish.control-center.desktop usr/share/applications/os.skillfish.control-center.desktop
# the .sfmon recordings of the Monitor open here now
put $P 0644 system/usr/share/mime/packages/os.skillfish.monitor.xml usr/share/mime/packages/os.skillfish.monitor.xml
put $P 0644 apps/control-center/profili.json usr/share/skillfish/profili.json
# the shipped governor curve, for the «Measured» preset: a copy of the
# governor's conffile as it is packaged
put $P 0644 packages/skillfish-vf-governor/etc/skillfish-vf-governor.json usr/share/skillfish/vf-curva-predefinita.json
for n in skillfish-control-center skillfish-giochi skillfish-profili; do
  put $P 0644 system/usr/share/icons/hicolor/scalable/apps/$n.svg usr/share/icons/hicolor/scalable/apps/$n.svg
  for s in 48 128 256; do
    put $P 0644 system/usr/share/icons/hicolor/${s}x${s}/apps/$n.png usr/share/icons/hicolor/${s}x${s}/apps/$n.png
  done
done
shot $P apps/control-center/os.skillfish.control-center.metainfo.xml
ctrl $P "python3, python3-pyqt6, qt6-image-formats-plugins, polkitd | policykit-1, skillfish-base (>= $VER), skillfish-vf-governor, skillfish-smu-oc, sysbench" "SkillFishOS Control Center - every tool in one window" \
  "Status, Tuner, Fan, Monitor, Games, Profiles, Kernel, Snapshots, AI, Emulators,
Console and ISO in one window. The Tuner is built around the V/F governor
curve, with a trial countdown; Games switches our Mesa and installs GE-Proton."
# the daemons and helpers the sections talk to: recommended, not required, so
# a machine that is not a BC-250 can leave the hardware ones out
#
# skillfish-vaapi-encoder is here for the same reason: it only does anything on
# a BC-250, and on anything else it stays installed and switched off (see its
# systemd environment generator), so recommending it costs a non-BC-250 nothing.
#
# skillfish-gddr6 is in here for that reason and one of its own: it writes a
# payload into the SMU's SRAM, and somebody who would rather not have firmware
# modified on their board should be able to take it off without losing the
# window. ONE Recommends field only - a second one is not a longer list, it is
# an invalid control file, and the evdev sed below only ever touches the first.
sed -i 's/^Depends: .*/&\nRecommends: skillfish-tuner, skillfish-fan, skillfish-monitor, skillfish-kernel-manager, skillfish-snapshots, skillfish-ai-panel, skillfish-emulators, skillfish-console, skillfish-iso-mount, skillfish-scx, skillfish-mesa-gfx1013, skillfish-gddr6, skillfish-vaapi-encoder, skillfish-vkpeak, libarchive-tools/' "$OUT/$P/DEBIAN/control"
# the .sfmon mime type moved here from skillfish-monitor: without this dpkg
# refuses to unpack over the old monitor package ("trying to overwrite")
sed -i 's/^Depends: .*/&\nReplaces: skillfish-monitor (<< 26.09)\nBreaks: skillfish-monitor (<< 26.09)/' "$OUT/$P/DEBIAN/control"
# gamepad navigation: optional, the window works without the module
sed -i 's/^Recommends: .*/&, python3-evdev/' "$OUT/$P/DEBIAN/control"
printf '#!/bin/sh\nset -e\nupdate-desktop-database -q 2>/dev/null || true\ngtk-update-icon-cache -q -f /usr/share/icons/hicolor 2>/dev/null || true\nupdate-mime-database /usr/share/mime >/dev/null 2>&1 || true\nappstreamcli refresh-cache --force >/dev/null 2>&1 || true\n# the pages moved to sfcc/pages: Python left its own files in the old folder\nd=/usr/share/skillfish/control-center/sfcc/pagine\nif [ -d "$d" ] && [ -z "$(find "$d" -type f ! -name "*.pyc")" ]; then rm -rf "$d"; fi\nexit 0\n' > "$OUT/$P/DEBIAN/postinst"
chmod 0755 "$OUT/$P/DEBIAN/postinst"

P=skillfish-hub
put $P 0755 apps/hub/skillfish-hub        usr/local/bin/skillfish-hub
put $P 0755 apps/hub/skillfish-hub-helper usr/local/bin/skillfish-hub-helper
# The second door and the engine they share. ⚠️ They are separate programs
# because polkit binds authorization to the path: one rule for what comes from
# our repositories, a stricter one for files taken from outside.
put $P 0755 apps/hub/skillfish-hub-local usr/local/bin/skillfish-hub-local
put $P 0644 system/usr/local/lib/skillfish/hub-comune.sh usr/local/lib/skillfish/hub-comune.sh
put $P 0755 system/usr/local/lib/skillfish/hub-run usr/local/lib/skillfish/hub-run
put $P 0644 system/usr/share/polkit-1/actions/os.skillfish.hub.policy usr/share/polkit-1/actions/os.skillfish.hub.policy
put $P 0644 system/usr/share/applications/os.skillfish.hub.desktop usr/share/applications/os.skillfish.hub.desktop
# The icon is the steampunk bag of OUR theme (the one SkillFishSteampunk uses for
# Discover, whose place the Hub takes in the panel), copied as skillfish-hub
# instead of pointing to the name "plasmadiscover", which belongs to
# plasma-discover-common: if we removed Discover from the ISO the Hub would be
# left with an empty square.
# Only the HICOLOR copies go here, which are the Hub's own icon and work with any
# theme. The steampunk variant is shipped by skillfish-theme with the rest of the
# theme: two packages writing into the same theme folder would be needless
# trouble.
# The PNGs are needed because in the code the window icon is a PATH passed to
# QPixmap, not a theme name.
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-hub.svg usr/share/icons/hicolor/scalable/apps/skillfish-hub.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-hub.png   usr/share/icons/hicolor/48x48/apps/skillfish-hub.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-hub.png usr/share/icons/hicolor/128x128/apps/skillfish-hub.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-hub.png usr/share/icons/hicolor/256x256/apps/skillfish-hub.png
# THE NOTIFIER AND THE TWO TIMERS.
# ⚠️ They are the half that was missing to do without Discover. The Hub sees
# updates fine, but only when you open it, and nobody opens a software center to
# find out whether it has something to do. Without the notice, removing Discover
# would mean removing the only thing that warns the user.
# They are two separate timers because they do two different jobs: counting means
# taking the apt lock (done as root, once a day), notifying means talking to the
# session bus (done as the user, or the notification gets nowhere).
# The pin that keeps Discover out: it is here because the Hub takes its place,
# and it has to go with the Hub if one day we turn back.
put $P 0644 system/etc/apt/preferences.d/skillfish-no-discover.pref etc/apt/preferences.d/skillfish-no-discover.pref
put $P 0755 apps/hub/skillfish-hub-notify usr/local/bin/skillfish-hub-notify
put $P 0644 system/etc/systemd/system/skillfish-hub-refresh.service etc/systemd/system/skillfish-hub-refresh.service
put $P 0644 system/etc/systemd/system/skillfish-hub-refresh.timer   etc/systemd/system/skillfish-hub-refresh.timer
put $P 0644 system/usr/lib/systemd/user/skillfish-hub-notify.service usr/lib/systemd/user/skillfish-hub-notify.service
put $P 0644 system/usr/lib/systemd/user/skillfish-hub-notify.timer   usr/lib/systemd/user/skillfish-hub-notify.timer
shot $P apps/hub/os.skillfish.hub.metainfo.xml
ctrl $P "python3, python3-pyqt6, python3-apt, skillfish-base (>= $VER), gir1.2-appstream-1.0, appstream, curl, polkitd | policykit-1, fwupd, libnotify-bin, systemd" "SkillFishOS Hub - software centre for APT, Flatpak, Snap and firmware" \
  "One place for apt, Flatpak, Snap and device firmware: search, categories, app
pages, sources. Updates keep running if the window closes, because the work is
handed to systemd. Opens .deb and .flatpakref files, and tells you when
updates are waiting. It takes the place of Discover, which it removes."
# ⚠️ After ctrl, which writes its own postinst and would overwrite it.
cat > "$OUT/$P/DEBIAN/postinst" <<'POSTINST'
#!/bin/sh
set -e
update-desktop-database -q 2>/dev/null || true
gtk-update-icon-cache -q -f /usr/share/icons/hicolor 2>/dev/null || true
# Enabling only writes symlinks, so it works in the ISO chroot as well: outside
# the guard, or an image ships these off (see the note on skillfish-cu, #98).
# --global: the notice is for EVERY user, including the ones created later.
sf_enable skillfish-hub-refresh.timer
sf_enable --user skillfish-hub-notify.timer
if [ -d /run/systemd/system ]; then
  systemctl daemon-reload || true
  sf_start skillfish-hub-refresh.timer
  # The first count right away and in the background, so that whoever has just
  # installed does not wait until tomorrow.
  systemctl start --no-block skillfish-hub-refresh.service 2>/dev/null || true
fi
exit 0
POSTINST
chmod 0755 "$OUT/$P/DEBIAN/postinst"
# Conflicts, not only the pin above. The pin keeps Discover from being
# installed, but it does nothing to a machine that already has it, and every
# system installed from a 26.06.x ISO does: those images were cloned from a
# board that had it. That is how issue #87 happened: Discover offered to remove
# the whole desktop during a Qt6/KF6 transition and the user pressed Proceed.
# With the conflict, the Hub's full-upgrade removes plasma-discover and its
# backends (nothing else depends on it) when this package is upgraded.
sed -i 's/^Depends: .*/&\nConflicts: plasma-discover/' "$OUT/$P/DEBIAN/control"

P=skillfish-fan
# SkillFishOS Fan Control. Three programs, and it is not gratuitous complexity:
#   skillfish-fand        always runs as root and drives the fan. Cooling cannot
#                         depend on an open window, and it is also the thermal
#                         emergency.
#   skillfish-fan         the window, which runs as the user and drives nothing.
#   skillfish-fan-helper  the only one that writes, and that does not trust what
#                         it receives: it rebuilds the configuration field by field.
put $P 0755 apps/control-center/launchers/skillfish-fan usr/local/bin/skillfish-fan
put $P 0755 apps/fan/skillfish-fand              usr/local/bin/skillfish-fand
put $P 0755 apps/fan/skillfish-fand-restore      usr/local/bin/skillfish-fand-restore
put $P 0755 apps/fan/skillfish-fan-helper        usr/local/bin/skillfish-fan-helper
put $P 0644 system/etc/systemd/system/skillfish-fand.service etc/systemd/system/skillfish-fand.service
put $P 0644 system/usr/share/polkit-1/actions/os.skillfish.fan.policy usr/share/polkit-1/actions/os.skillfish.fan.policy
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-fan.png usr/share/icons/hicolor/48x48/apps/skillfish-fan.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-fan.png usr/share/icons/hicolor/128x128/apps/skillfish-fan.png
put $P 0644 system/usr/share/skillfish/ventola-giochi.json usr/share/skillfish/ventola-giochi.json
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-fan.png usr/share/icons/hicolor/256x256/apps/skillfish-fan.png
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-fan.svg usr/share/icons/hicolor/scalable/apps/skillfish-fan.svg
# ⚠️ The dependency on skillfish-base is not decorative: it contains hwmon.py,
# without which the daemon exits on the first round. Better that apt knows.
# ⚠️ The AppStream page: without it, the Hub shows for this application only the
# control line, no screenshot and no news.
ctrl $P "python3, python3-pyqt6, skillfish-base (>= $VER), polkitd | policykit-1, skillfish-control-center" "SkillFishOS Fan Control - fan curve with anticipation" \
  "The fan curve, applied every second by a controller that runs with or without
the window. It watches how fast the temperature climbs, and the watts on the
BC-250, to start early. The emergency threshold cannot be switched off."
# ⚠️ After ctrl, which writes its own postinst and would overwrite it.
# The service is enabled at install even if not configured yet: with `attivo`
# false it does not touch the fan, but publishes the readings, and without it the
# window would open empty saying that nothing is running.
cat > "$OUT/$P/DEBIAN/postinst" <<'POSTFAN'
#!/bin/sh
set -e
update-desktop-database -q 2>/dev/null || true
gtk-update-icon-cache -q -f /usr/share/icons/hicolor 2>/dev/null || true
appstreamcli refresh-cache --force >/dev/null 2>&1 || true
if [ -n "${2:-}" ] && dpkg --compare-versions "$2" lt 26.12.8~; then
  # The prerm of those versions disabled the service at every update too, so
  # finding it disabled says nothing about what the person wants.
  systemctl enable skillfish-fand.service 2>/dev/null || true
fi
sf_enable skillfish-fand.service
if [ -d /run/systemd/system ]; then
  systemctl daemon-reload || true
  # try-restart: the old program kept the fan while the new one was unpacked
  systemctl try-restart skillfish-fand.service 2>/dev/null || true
  sf_start skillfish-fand.service
fi
exit 0
POSTFAN
chmod 0755 "$OUT/$P/DEBIAN/postinst"
# ⚠️ prerm: on uninstall, the fan must go back to the firmware. Without this it
# would stay nailed at the last value we wrote, on a machine from which the
# program has just been removed, that is with nobody watching it any more. It is
# the worst case there is.
# Only when it goes away: an update used to disable it too, and to leave the fan to
# the firmware until the new package was configured. Stopped, not disabled: the
# record of what the person chose must survive a removal, as for any package.
printf '#!/bin/sh\nset -e\nif [ "$1" = remove ] && [ -d /run/systemd/system ]; then\n  systemctl stop skillfish-fand.service 2>/dev/null || true\nfi\nexit 0\n' > "$OUT/$P/DEBIAN/prerm"
printf '#!/bin/sh\nset -e\nif [ "$1" = purge ]; then deb-systemd-helper purge skillfish-fand.service >/dev/null 2>&1 || true; fi\nexit 0\n' > "$OUT/$P/DEBIAN/postrm"
chmod 0755 "$OUT/$P/DEBIAN/postrm"
chmod 0755 "$OUT/$P/DEBIAN/prerm"

P=skillfish-monitor
put $P 0755 apps/control-center/launchers/skillfish-monitor usr/local/bin/skillfish-monitor
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-monitor.svg usr/share/icons/hicolor/scalable/apps/skillfish-monitor.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-monitor.png usr/share/icons/hicolor/48x48/apps/skillfish-monitor.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-monitor.png usr/share/icons/hicolor/128x128/apps/skillfish-monitor.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-monitor.png usr/share/icons/hicolor/256x256/apps/skillfish-monitor.png
ctrl $P "python3, python3-pyqt6, skillfish-control-center" "SkillFishOS Monitor - live sensor charts + .sfmon benchmark analyzer" \
  "Live charts of temperatures, clocks, voltage, load and fan speed, and three
separate wattages: the whole board, the CPU and the GPU. Every chart keeps an
honest scale, so a fan that is steady looks steady instead of filling its box
with a thirty-RPM wobble. Press record and the session goes to a .sfmon file you
can reopen and walk through second by second."
# monitor ships a MIME type (.sfmon recordings) → also refresh the shared-mime db
printf '#!/bin/sh\nset -e\nupdate-mime-database /usr/share/mime >/dev/null 2>&1 || true\nupdate-desktop-database -q 2>/dev/null || true\nappstreamcli refresh-cache --force >/dev/null 2>&1 || true\nexit 0\n' > "$OUT/$P/DEBIAN/postinst"
chmod 0755 "$OUT/$P/DEBIAN/postinst"

# --------------------------------------------------------------- gddr6 ---
# Temperatures of the memory chips. A separate package because it writes a
# payload into the SMU SRAM: whoever does not want it can remove it without
# losing anything else, and the Control Center recommends it instead of depending
# on it.
#
# ⚠️ Upstream's always-on unit, bc250-memory.service, is NOT installed: with us
# the reading is turned on on demand, and a unit file in a folder systemd does
# not look at only serves to get someone to enable it one day.
P=skillfish-gddr6
put $P 0755 system/usr/local/bin/skillfish-gddr6-helper usr/local/bin/skillfish-gddr6-helper
put $P 0644 system/usr/share/polkit-1/actions/os.skillfish.gddr6.policy usr/share/polkit-1/actions/os.skillfish.gddr6.policy
for f in collector.py patcher.py unlock.py README.md UPSTREAM.md LICENSE LICENSE.upstream; do
  put $P 0644 system/usr/lib/skillfish/gddr6/$f usr/lib/skillfish/gddr6/$f
done
for f in __init__.py api.py errors.py mailbox.py primitives.py transport.py; do
  put $P 0644 system/usr/lib/skillfish/gddr6/bc250_smu/$f usr/lib/skillfish/gddr6/bc250_smu/$f
done
# The binary that ends up in the SMU, and the source it comes from: whoever
# receives it must be able to rebuild what runs in their firmware.
for f in SMUPayload.bin SMUPayload.elf main.c Makefile smu3.ld; do
  put $P 0644 system/usr/lib/skillfish/gddr6/payload/$f usr/lib/skillfish/gddr6/payload/$f
done
ctrl $P "python3, polkitd | policykit-1" "SkillFishOS GDDR6 memory temperature - the eight chips, on demand" \
  "Eight sensors inside the memory chips, one per chip, read through the SMU
after a payload is written into its SRAM. Reading starts when you ask for it,
from the Monitor, the Control Center or a browser, and stops when you say so.

Only on a BC-250 with the stock P3.0 BIOS: the payload is pinned to that
firmware and refuses anything else before touching the hardware.

The collector and the payload are BC250-Telemetry by onlinermm and fansteori,
MIT, adapted from pan-Rijovich/bc250-memory-temperature. Our payload counts the
waits the original left unbounded, which is what kept the SMU alive."

P=skillfish-kernel-manager
put $P 0755 apps/control-center/launchers/skillfish-kernel-manager usr/local/bin/skillfish-kernel-manager
put $P 0755 apps/kernel-manager/skillfish-kernel-helper  usr/local/bin/skillfish-kernel-helper
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-kernel.svg usr/share/icons/hicolor/scalable/apps/skillfish-kernel.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-kernel.png usr/share/icons/hicolor/48x48/apps/skillfish-kernel.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-kernel.png usr/share/icons/hicolor/128x128/apps/skillfish-kernel.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-kernel.png usr/share/icons/hicolor/256x256/apps/skillfish-kernel.png
ctrl $P "python3, python3-pyqt6, polkitd | policykit-1, skillfish-control-center" "SkillFishOS Kernel Manager" \
  "Shows the kernels installed, which one is running and which one GRUB will pick
next. Choose the next boot, remove the ones you no longer want."

P=skillfish-ai-panel
put $P 0755 apps/control-center/launchers/skillfish-ai-panel usr/local/bin/skillfish-ai-panel
put $P 0755 apps/ai-panel/skillfish-gtt      usr/local/bin/skillfish-gtt
typed $P skillfish-gtt
# the setup wizard shells out to this to install the Unsloth engine
put $P 0755 scripts/install-unsloth.sh       usr/local/share/skillfish/install-unsloth.sh
# ⚠️ The AI engine launcher and its unit were NOT in any package:
#    they only lived on the board's disk. As with the wallpaper, a fix could not
#    reach those who had already installed. And the launcher had /root inside,
#    which is not in the image: the engine started for nobody.
put $P 0755 system/usr/local/bin/skillfish-unsloth        usr/local/bin/skillfish-unsloth
put $P 0755 system/usr/local/bin/skillfish-unsloth-update usr/local/bin/skillfish-unsloth-update
put $P 0644 system/etc/systemd/system/skillfish-unsloth.service etc/systemd/system/skillfish-unsloth.service
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-ai.svg usr/share/icons/hicolor/scalable/apps/skillfish-ai.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-ai.png usr/share/icons/hicolor/48x48/apps/skillfish-ai.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-ai.png usr/share/icons/hicolor/128x128/apps/skillfish-ai.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-ai.png usr/share/icons/hicolor/256x256/apps/skillfish-ai.png
ctrl $P "python3, python3-pyqt6, polkitd | policykit-1, skillfish-base (>= $VER), skillfish-control-center" "SkillFish AI - on-device LLM control panel" \
  "Downloads a language model and runs it on the integrated GPU, about five times
faster than on the processor. Questions and answers stay on this machine."
# The engine's unit is switched on at the FIRST install only. $2 is the version
# configured before: empty on a first install, set on an upgrade. Up to 26.12.7
# this ran on every upgrade, so whoever had switched Unsloth off in the Control
# Center found it running again after an update.
# Starting it is safe without Unsloth: skillfish-unsloth then exits with 0.
# The enable stays outside the /run/systemd/system test, see #98.
cat > "$OUT/$P/DEBIAN/postinst" <<'POSTINST_AI'
#!/bin/sh
set -e
update-desktop-database -q 2>/dev/null || true
gtk-update-icon-cache -q -f /usr/share/icons/hicolor 2>/dev/null || true
appstreamcli refresh-cache --force >/dev/null 2>&1 || true
if [ "$1" = configure ] && [ -z "$2" ]; then
  systemctl enable skillfish-unsloth.service 2>/dev/null || true
fi
if [ -d /run/systemd/system ]; then
  systemctl daemon-reload || true
  if [ "$1" = configure ] && [ -z "$2" ]; then
    systemctl start skillfish-unsloth.service 2>/dev/null || true
  fi
fi
exit 0
POSTINST_AI
chmod 0755 "$OUT/$P/DEBIAN/postinst"

P=skillfishos-archive-keyring
# The AppStream page: without it the description exists only in English,
# because apt keeps it in control and there is only one language there.
shot $P apps/keyring/os.skillfish.archive-keyring.metainfo.xml
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfishos-archive-keyring.svg usr/share/icons/hicolor/scalable/apps/skillfishos-archive-keyring.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfishos-archive-keyring.png usr/share/icons/hicolor/48x48/apps/skillfishos-archive-keyring.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfishos-archive-keyring.png usr/share/icons/hicolor/128x128/apps/skillfishos-archive-keyring.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfishos-archive-keyring.png usr/share/icons/hicolor/256x256/apps/skillfishos-archive-keyring.png
# The apt source and the signing key were the last two system files that belonged
# to no package: written by hand on the board, copied into the ISO, and from then
# on immutable. If one day the key expires or the repository changes address,
# today we would have no way to update them on machines already installed: the
# very tool needed to remedy it would come from a repository that can no longer
# be verified.
#
# As with debian-archive-keyring: the package carries key and source, and from
# then on they update themselves with an apt upgrade.
put $P 0644 system/usr/share/keyrings/skillfishos-archive-keyring.gpg usr/share/keyrings/skillfishos-archive-keyring.gpg
put $P 0644 system/etc/apt/sources.list.d/skillfishos.sources          etc/apt/sources.list.d/skillfishos.sources
# The mirror list, the script that updates it and the timer that runs it.
# ⚠️ Without the list the source above points to NOTHING: mirror+file reads that
# file, and if it is missing the machine is left without an archive.
put $P 0644 system/etc/apt/mirrors/skillfishos.list                    etc/apt/mirrors/skillfishos.list
put $P 0755 system/usr/local/bin/skillfish-aggiorna-mirror             usr/local/bin/skillfish-aggiorna-mirror
put $P 0644 system/usr/lib/systemd/system/skillfish-aggiorna-mirror.service usr/lib/systemd/system/skillfish-aggiorna-mirror.service
put $P 0644 system/usr/lib/systemd/system/skillfish-aggiorna-mirror.timer   usr/lib/systemd/system/skillfish-aggiorna-mirror.timer
ctrl $P "gnupg | gpgv" "SkillFishOS archive keyring and APT source" \
  "The signing key of our archive and the apt source that uses it. Without it apt
cannot check where a SkillFishOS package came from."
# ⚠️ AFTER ctrl, not before: ctrl creates the DEBIAN/ folder, and writing into it
# one line earlier the build died with «No such file or directory».
# With a heredoc rather than printf, so there are no percent signs to count or
# backslashes to protect.
cat > "$OUT/$P/DEBIAN/postinst" <<'POSTINST_KEYRING'
#!/bin/sh
set -e
# Switches on the timer that keeps the mirror list current, the way debhelper
# does it: enabled on the first install, and after that only if it was enabled,
# so a package never switches back on what an administrator turned off.
# ⚠️ Issue #98: this used `deb-systemd-invoke enable`, and deb-systemd-invoke
# only starts and stops: the timer was never enabled on an installed ISO.
# deb-systemd-helper writes the symlinks without a running systemd, chroot too.
if [ "$1" = configure ]; then
  if deb-systemd-helper --quiet was-enabled skillfish-aggiorna-mirror.timer; then
    deb-systemd-helper enable skillfish-aggiorna-mirror.timer >/dev/null 2>&1 || true
  else
    deb-systemd-helper update-state skillfish-aggiorna-mirror.timer >/dev/null 2>&1 || true
  fi
  if [ -d /run/systemd/system ]; then
    systemctl daemon-reload >/dev/null 2>&1 || true
    deb-systemd-invoke start skillfish-aggiorna-mirror.timer >/dev/null 2>&1 || true
  fi
  # The 26.06 ISOs also carried our archive the live-build way:
  # sources.list.d/aetherium.list, a one-line copy of skillfishos.sources with no
  # Signed-By, and trusted.gpg.d/aetherium.key.binary.asc, which makes apt trust
  # our key for EVERY source. Both are moved away, together, only when the list
  # holds nothing but our own line and skillfishos.sources is there to replace it.
  L=/etc/apt/sources.list.d/aetherium.list
  if [ -f "$L" ] && [ -f /etc/apt/sources.list.d/skillfishos.sources ] \
     && [ "$(grep -vE '^[[:space:]]*(#|$)' "$L")" = "deb https://mtsistemi.github.io/SkillFishOS/ aetherium main" ]; then
    mkdir -p /var/backups/skillfish
    mv "$L" /var/backups/skillfish/aetherium.list
    K=/etc/apt/trusted.gpg.d/aetherium.key.binary.asc
    [ -f "$K" ] && mv "$K" /var/backups/skillfish/aetherium.key.binary.asc
  fi
fi
exit 0
POSTINST_KEYRING
chmod 0755 "$OUT/$P/DEBIAN/postinst"


# ============================================================ skillfish-scx
# CachyOS's scheduler, built by us because Debian does not have it.
# Measured on the board: the average does not change, the 1% lows rise by 20%
# and the 0.1% lows by 49%. That is, it removes stutters. See vendor/scx/README.md.
P=skillfish-audio-dolby
# Real-time Dolby Digital 5.1 over HDMI/DisplayPort (MastaG/bc250-dual-audio):
# a second sink that encodes AC-3 live for receivers that only take Dolby.
# The ALSA monitor script replaces the one of WirePlumber, so there is one for each
# version we know, each made from that very file, and skillfish-dolby-select picks:
# at the installation, and again when dpkg unpacks a different original (the
# trigger). A WirePlumber we do not know switches the Dolby output off instead of
# being held back. Up to 26.12.7 the package asked for one exact version: it could
# not be installed on Debian 13, and had to be rebuilt at every WirePlumber of sid.
# License asked to the author (issue #1, 2026-09-11).
put $P 0644 system/etc/alsa/conf.d/61-bc250-a52.conf                          etc/alsa/conf.d/61-bc250-a52.conf
put $P 0644 system/usr/local/share/wireplumber/scripts/90-bc250-audio-mode.lua usr/local/share/wireplumber/scripts/90-bc250-audio-mode.lua
putdir $P   system/usr/share/skillfish-audio-dolby                            usr/share/skillfish-audio-dolby
put $P 0755 system/usr/lib/skillfish/skillfish-dolby-select                   usr/lib/skillfish/skillfish-dolby-select
put $P 0644 system/usr/share/doc/skillfish-audio-dolby/README.upstream.md     usr/share/doc/skillfish-audio-dolby/README.upstream.md
put $P 0644 system/usr/share/doc/skillfish-audio-dolby/UPSTREAM-COMMIT        usr/share/doc/skillfish-audio-dolby/UPSTREAM-COMMIT
put $P 0644 system/usr/share/doc/skillfish-audio-dolby/CHANGES.SkillFishOS   usr/share/doc/skillfish-audio-dolby/CHANGES.SkillFishOS
ctrl $P "wireplumber (>= 0.5.12), pipewire-audio, libasound2-plugins" "SkillFishOS Dolby Digital 5.1 - live AC-3 encoding over HDMI/DisplayPort" \
  "Adds a second audio output, Dolby Digital 5.1 (AC3), that encodes the six
channels live at 640 kbps for AV receivers, soundbars and TVs that do not take
multichannel PCM. The normal HDMI/DisplayPort output stays as it is. Pick the
output in the system settings, it applies to every program. Work of MastaG
(bc250-dual-audio), packaged by SkillFishOS. Log out and in once after
installing."
echo "interest-noawait /usr/share/wireplumber/scripts/monitors/alsa.lua" > "$OUT/$P/DEBIAN/triggers"
# Up to 26.12.7 the WirePlumber file was in /etc, and the update takes it away: one
# changed by hand is put aside, next to where it was.
cat > "$OUT/$P/DEBIAN/preinst" <<'DOLBY'
#!/bin/sh
set -e
f=etc/wireplumber/wireplumber.conf.d/50-bc250-audio.conf
if [ "$1" = upgrade ] && [ -f "/$f" ]; then
    old=$(sed -n "s|^\([0-9a-f]\{32\}\)  $f\$|\1|p" /var/lib/dpkg/info/skillfish-audio-dolby.md5sums 2>/dev/null || true)
    if [ -n "$old" ] && [ "$(md5sum < "/$f" | cut -c1-32)" != "$old" ]; then
        cp -a "/$f" "/$f.dpkg-old"
        echo "skillfish-audio-dolby: /$f was changed here: your copy is in /$f.dpkg-old"
    fi
fi
exit 0
DOLBY
cat > "$OUT/$P/DEBIAN/postinst" <<'DOLBY'
#!/bin/sh
set -e
case "$1" in configure|triggered) /usr/lib/skillfish/skillfish-dolby-select ;; esac
exit 0
DOLBY
cat > "$OUT/$P/DEBIAN/prerm" <<'DOLBY'
#!/bin/sh
set -e
[ "$1" != remove ] || /usr/lib/skillfish/skillfish-dolby-select --remove
exit 0
DOLBY
chmod 0755 "$OUT/$P/DEBIAN/preinst" "$OUT/$P/DEBIAN/postinst" "$OUT/$P/DEBIAN/prerm"

P=skillfish-scx
put $P 0755 vendor/scx/scx_bpfland                        usr/lib/skillfish-scx/scx_bpfland
put $P 0755 system/usr/bin/skillfish-scx                  usr/bin/skillfish-scx
put $P 0755 system/usr/bin/skillfish-gamemode-inizio      usr/bin/skillfish-gamemode-inizio
put $P 0755 system/usr/bin/skillfish-gamemode-fine        usr/bin/skillfish-gamemode-fine
put $P 0644 system/lib/systemd/system/skillfish-scx.path    lib/systemd/system/skillfish-scx.path
put $P 0644 system/lib/systemd/system/skillfish-scx.service lib/systemd/system/skillfish-scx.service
put $P 0644 system/usr/lib/tmpfiles.d/skillfish-scx.conf    usr/lib/tmpfiles.d/skillfish-scx.conf
ctrl $P "systemd, gamemode" "SkillFishOS scheduler - scx_bpfland while a game runs" \
  "A CPU scheduler loaded into the kernel through sched_ext, the one CachyOS
uses. It runs ONLY while a game runs: GameMode raises a flag when the game
starts, a .path unit starts the scheduler, and the flag going away stops it.
If the kernel ejects it twice the service refuses to start again until the
counter is reset, because a scheduler that keeps being ejected wedges the
desktop every forty seconds. Turn it on from the Control Center or from the
Remote Manager."
# ⚠️ GAMEMODE HOOKS ARE IN /etc/gamemode.ini, which belongs to no package:
# Debian only ships the example. So we touch the file ourselves, adding the two
# lines if missing, and remove them when the package goes away. Without those two
# lines the package is installed and never turns on: no error, no symptom, just
# nothing.
cat > "$OUT/$P/DEBIAN/postinst" <<'POSTSCX'
#!/bin/sh
set -e
if [ "$1" = configure ]; then
    INI=/etc/gamemode.ini
    [ -f "$INI" ] || { [ -f /usr/share/gamemode/gamemode.ini ] && cp /usr/share/gamemode/gamemode.ini "$INI"; }
    [ -f "$INI" ] || printf '[custom]\n' > "$INI"
    if ! grep -q 'skillfish-gamemode-inizio' "$INI"; then
        if grep -q '^\[custom\]' "$INI"; then
            sed -i 's|^\[custom\]|[custom]\nstart=/usr/bin/skillfish-gamemode-inizio\nend=/usr/bin/skillfish-gamemode-fine|' "$INI"
        else
            printf '\n[custom]\nstart=/usr/bin/skillfish-gamemode-inizio\nend=/usr/bin/skillfish-gamemode-fine\n' >> "$INI"
        fi
    fi
    mkdir -p /var/lib/skillfish
    [ -f /var/lib/skillfish/scx-espulsioni ] || echo 0 > /var/lib/skillfish/scx-espulsioni
    # the folder of the flag, now and not at the next boot
    if [ -d /run/systemd/system ]; then
        systemd-tmpfiles --create /usr/lib/tmpfiles.d/skillfish-scx.conf 2>/dev/null || true
    fi
    # ⚠️ It does not turn on by itself: the .path is enabled from the Control
    # Center. The service does not start anyway if the kernel lacks sched_ext.
    systemctl daemon-reload 2>/dev/null || true
fi
exit 0
POSTSCX
chmod 0755 "$OUT/$P/DEBIAN/postinst"
cat > "$OUT/$P/DEBIAN/prerm" <<'PRESCX'
#!/bin/sh
set -e
if [ "$1" = remove ]; then
    systemctl disable --now skillfish-scx.path 2>/dev/null || true
    systemctl stop skillfish-scx.service 2>/dev/null || true
    sed -i '\|^start=/usr/bin/skillfish-gamemode-inizio$|d; \|^end=/usr/bin/skillfish-gamemode-fine$|d' /etc/gamemode.ini 2>/dev/null || true
fi
exit 0
PRESCX
chmod 0755 "$OUT/$P/DEBIAN/prerm"

P=skillfish-base
# The AppStream page: without it the description exists only in English,
# because apt keeps it in control and there is only one language there.
shot $P apps/base/os.skillfish.base.metainfo.xml
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-base.svg usr/share/icons/hicolor/scalable/apps/skillfish-base.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-base.png usr/share/icons/hicolor/48x48/apps/skillfish-base.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-base.png usr/share/icons/hicolor/128x128/apps/skillfish-base.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-base.png usr/share/icons/hicolor/256x256/apps/skillfish-base.png
# Debian 13: what comes from the backports
put $P 0644 system/etc/apt/preferences.d/skillfishos-backports.pref etc/apt/preferences.d/skillfishos-backports.pref
# Our scripts that were only inside the image and not in a package: a fix to one
# of these could not reach those who had already installed.
put $P 0755 system/usr/local/bin/skillfish-dp-hotswap.sh    usr/local/bin/skillfish-dp-hotswap.sh
# ⚠️ The script shipped without its unit, so no installed system ever ran it:
# with the TV off at boot the screen was never detected and stayed without
# signal.
put $P 0644 system/etc/systemd/system/skillfish-dp-hotswap.service etc/systemd/system/skillfish-dp-hotswap.service
put $P 0755 system/usr/local/bin/skillfish-thermal-guard.sh usr/local/bin/skillfish-thermal-guard.sh
# Steam as a flatpak leaves its overlay's Vulkan manifests on the old client's
# folder, and every game dies at its first frame. In skillfish-base and not in
# the Console because it hits desktop Steam just the same.
put $P 0755 system/usr/local/bin/skillfish-steam-overlay-fix usr/local/bin/skillfish-steam-overlay-fix
put $P 0644 system/usr/lib/systemd/user/skillfish-steam-overlay-fix.service usr/lib/systemd/user/skillfish-steam-overlay-fix.service
put $P 0644 system/usr/lib/systemd/user/skillfish-steam-overlay-fix.path usr/lib/systemd/user/skillfish-steam-overlay-fix.path
# ⚠️ NO file of the repository mentioned it: it lived only on the board, called
# by the MangoHud configuration. It is needed because on gfx1013 MangoHud's GPU
# load is 655%: the SMU does not expose that metric and reports 0xFFFF.
put $P 0755 system/usr/local/bin/skillfish-hud-gpu usr/local/bin/skillfish-hud-gpu
# AI mode: turns off the desktop to leave the memory to the model.
# ⚠️ It is in skillfish-base and not in the Control Center because two things call
# it: the window to turn it on and the Remote Manager to turn it OFF. The second
# is the one that matters: with the desktop stopped the Control Center no longer
# exists.
put $P 0755 system/usr/local/bin/skillfish-ai-mode usr/local/bin/skillfish-ai-mode
# The AI mode marker is removed at boot: after a reboot it is always stale.
put $P 0644 system/usr/lib/tmpfiles.d/skillfish-ai-mode.conf usr/lib/tmpfiles.d/skillfish-ai-mode.conf
# The AI mode screen: the drawing, the script and the unit that keeps it on
# tty1. ⚠️ The unit is NOT enabled: it starts only when skillfish-ai-mode calls
# it, and has a ConditionPathExists that stops it if the mode marker is not
# there.
put $P 0755 system/usr/local/bin/skillfish-ai-console usr/local/bin/skillfish-ai-console
# The bare engine: llama-server without Unsloth Studio, for the levels where
# memory matters more than what Studio can do on top.
put $P 0755 system/usr/local/bin/skillfish-llama usr/local/bin/skillfish-llama
put $P 0644 system/etc/systemd/system/skillfish-llama.service etc/systemd/system/skillfish-llama.service
put $P 0644 system/usr/share/skillfish/ai-mode-art.txt usr/share/skillfish/ai-mode-art.txt
put $P 0644 system/etc/systemd/system/skillfish-ai-console.service etc/systemd/system/skillfish-ai-console.service
# The AI cluster: list of boards, telemetry over ssh, adding a new board.
# ⚠️ It wants sshpass, and ONLY for the first connection: it is used to drop the
# key, after which the password is neither used nor saved.
put $P 0755 system/usr/local/bin/skillfish-cluster usr/local/bin/skillfish-cluster
put $P 0644 system/etc/systemd/system/skillfish-cluster.service etc/systemd/system/skillfish-cluster.service
put $P 0755 system/usr/local/bin/skillfish-gpu-util.sh      usr/local/bin/skillfish-gpu-util.sh
put $P 0755 system/usr/local/bin/skillfish-kde-firstrun.sh  usr/local/bin/skillfish-kde-firstrun.sh
put $P 0755 system/usr/local/bin/skillfish-freeze-check.sh  usr/local/bin/skillfish-freeze-check.sh
put $P 0755 system/usr/local/bin/skillfish-freeze-notify.sh usr/local/bin/skillfish-freeze-notify.sh
put $P 0644 system/etc/systemd/system/skillfish-freeze-check.service etc/systemd/system/skillfish-freeze-check.service
put $P 0644 system/etc/xdg/autostart/skillfish-freeze-notify.desktop  etc/xdg/autostart/skillfish-freeze-notify.desktop

# zram: compressed swap in RAM. The kernel already has it (CONFIG_ZRAM=m, zstd),
# here comes the piece that actually creates the device at boot.
# ⚠️ The two sysctls are not decorative: without page-cluster=0 every page read
# drags in seven more to decompress and throw away.
put $P 0644 system/etc/systemd/zram-generator.conf    etc/systemd/zram-generator.conf
put $P 0644 system/etc/sysctl.d/99-skillfish-zram.conf etc/sysctl.d/99-skillfish-zram.conf
put $P 0644 system/etc/modules-load.d/skillfish-watchdog.conf         etc/modules-load.d/skillfish-watchdog.conf
put $P 0644 system/etc/systemd/system.conf.d/10-skillfish-watchdog.conf etc/systemd/system.conf.d/10-skillfish-watchdog.conf
# The hardware watchdog above only sees PID 1. In a BC-250 GPU/PCIe hang PID 1
# stays alive and keeps petting it while the disk and the network are gone, so
# the board never reset (08/12/2026). The heartbeat writes to the disk and
# reboots when that write hangs; the panic values make a dead kernel reboot.
# Both are BC-250 only (ConditionFirmware in the units).
put $P 0755 system/usr/local/bin/skillfish-heartbeat                  usr/local/bin/skillfish-heartbeat
put $P 0644 system/etc/systemd/system/skillfish-heartbeat.service    etc/systemd/system/skillfish-heartbeat.service
put $P 0644 system/etc/systemd/system/skillfish-panic.service        etc/systemd/system/skillfish-panic.service
put $P 0644 system/usr/local/lib/skillfish/panic.sysctl               usr/local/lib/skillfish/panic.sysctl
# gpu_recovery=0 turns a GPU hang the driver would clear into a power cycle; a
# third-party compute recipe brought it back on the dev board (08/12/2026).
put $P 0644 system/etc/modprobe.d/zz-skillfish-gpu-recovery.conf     etc/modprobe.d/zz-skillfish-gpu-recovery.conf
put $P 0644 system/etc/modules-load.d/skillfish-nct6686.conf          etc/modules-load.d/skillfish-nct6686.conf
put $P 0644 system/etc/systemd/system/skillfish-wol.service          etc/systemd/system/skillfish-wol.service
put $P 0755 system/usr/local/bin/skillfish-wol-arm                    usr/local/bin/skillfish-wol-arm
# The BC-250 never wakes up from sleep: turn sleep off there (discussion #100).
put $P 0644 system/etc/systemd/system/skillfish-no-sleep.service     etc/systemd/system/skillfish-no-sleep.service
put $P 0755 system/usr/local/bin/skillfish-no-sleep                  usr/local/bin/skillfish-no-sleep
# First-boot Btrfs snapshot. These two files belonged to NO package: they only
# came inside the ISO, so we could not fix them with an update. And there was
# something to fix: the marker /var/lib/skillfish/.snapshots-setup-done ended up
# in the squashfs taken from the build machine, the unit condition found it and
# the service was skipped on EVERY install. No /.snapshots subvolume, no restore
# point, snapper-boot failed.
put $P 0755 system/usr/local/bin/skillfish-firstboot-snapshots.sh     usr/local/bin/skillfish-firstboot-snapshots.sh
put $P 0644 system/etc/systemd/system/skillfish-firstboot-snapshots.service etc/systemd/system/skillfish-firstboot-snapshots.service
# The service above restarts snapperd at boot; snapper-boot must wait for it
# or it loses the daemon mid-request (see the comment in the drop-in).
put $P 0644 system/usr/lib/systemd/system/snapper-boot.service.d/10-skillfish-after-snapshots.conf usr/lib/systemd/system/snapper-boot.service.d/10-skillfish-after-snapshots.conf
# The recovery menu: grub-btrfsd does not update it (during apt it fails, when
# idle it does not react), so we regenerate it at the end of the apt transaction.
put $P 0755 system/usr/local/bin/skillfish-snapshot-menu               usr/local/bin/skillfish-snapshot-menu
put $P 0755 system/usr/local/bin/skillfish-snapshot-important          usr/local/bin/skillfish-snapshot-important
put $P 0644 system/etc/systemd/system/skillfish-snapshot-menu.service etc/systemd/system/skillfish-snapshot-menu.service
put $P 0644 system/usr/lib/systemd/system/snapper-cleanup.service.d/10-skillfish-menu.conf usr/lib/systemd/system/snapper-cleanup.service.d/10-skillfish-menu.conf
put $P 0644 system/etc/apt/apt.conf.d/99-skillfish-snapshots           etc/apt/apt.conf.d/99-skillfish-snapshots
# Really going back to a snapshot: from the boot menu you get in read-only, and
# `snapper rollback` does not work because grub.cfg pins subvol=@.
put $P 0755 system/usr/local/bin/skillfish-rollback                    usr/local/bin/skillfish-rollback
# The manuals, for the Guide of the Control Center and of the Remote Manager.
put $P 0644 docs/manual/guide.json usr/share/skillfish/guide/guide.json
for l in it en; do
  for f in docs/manual/pictures/$l/*; do
    put $P 0644 "$f" "usr/share/skillfish/guide/pictures/$l/$(basename "$f")"
  done
done
# Puts back a KDE desktop that an updater removed (issue #87). It lives in
# base because base is what survives that removal, and on the website as
# /repair.sh for the machines that were broken before it shipped.
put $P 0755 system/usr/local/bin/skillfish-repair-desktop            usr/local/bin/skillfish-repair-desktop
# The text to attach to a bug report, with the personal data taken out. The Control
# Center and the web panel show what it prints.
put $P 0755 system/usr/local/bin/skillfish-report                    usr/local/bin/skillfish-report
# Two leftovers of the 26.06 ISOs, found through a review (SYSFORM, 27/10/2026).
# The image carries no apt indices, so `apt install` failed until apt-daily ran
# at some random hour: skillfish-apt-lists fetches them on the first boot with a
# network. And Debian's conky.desktop stayed in the menu, where it starts a
# second conky on top of the HUD: an override in /usr/local/share hides it.
put $P 0644 system/etc/systemd/system/skillfish-apt-lists.service     etc/systemd/system/skillfish-apt-lists.service
put $P 0644 system/usr/local/share/applications/conky.desktop        usr/local/share/applications/conky.desktop
put $P 0644 system/etc/modprobe.d/skillfish-nct6686.conf              etc/modprobe.d/skillfish-nct6686.conf
put $P 0644 system/etc/modules-load.d/skillfish-ntsync.conf           etc/modules-load.d/skillfish-ntsync.conf
put $P 0755 system/usr/local/bin/skillfish-core-unlock                usr/local/bin/skillfish-core-unlock
put $P 0755 system/usr/local/bin/skillfish-fix-boot-extents         usr/local/bin/skillfish-fix-boot-extents
put $P 0755 system/usr/local/bin/skillfish-clean-live-autologin   usr/local/bin/skillfish-clean-live-autologin
put $P 0755 system/usr/local/bin/skillfish-fix-nct6687              usr/local/bin/skillfish-fix-nct6687
put $P 0755 system/usr/local/bin/skillfish-grub-btrfs               usr/local/bin/skillfish-grub-btrfs
put $P 0755 system/usr/local/bin/skillfish-flatpak-rimedi           usr/local/bin/skillfish-flatpak-rimedi
put $P 0755 system/usr/local/bin/skillfish-games-subvolume         usr/local/bin/skillfish-games-subvolume
put $P 0755 system/usr/local/bin/skillfish-live-no-lock             usr/local/bin/skillfish-live-no-lock
put $P 0755 system/usr/local/bin/skillfish-live-polkit              usr/local/bin/skillfish-live-polkit
put $P 0644 system/etc/initramfs-tools/conf.d/skillfish-keymap.conf etc/initramfs-tools/conf.d/skillfish-keymap.conf
# The fix for encrypted installs. Calamares runs it at the end of the install
# (shellprocess@cryptofix), but it must also be on the installed system: whoever
# already has a machine broken by issue #61 needs it and repairs it from a live
# session.
put $P 0755 system/usr/local/bin/skillfish-crypto-fix usr/local/bin/skillfish-crypto-fix
# GRUB reads every keyboard as an American one: a second key for the encrypted disk.
put $P 0755 system/usr/local/bin/skillfish-grub-passphrase usr/local/bin/skillfish-grub-passphrase
typed $P skillfish-grub-passphrase
# a new system under the same users, files, games and programs
put $P 0755 system/usr/local/bin/skillfish-move usr/local/bin/skillfish-move
typed $P skillfish-move
# The CPU governor chosen in the Tuner (issue #95): the tool, the boot service
# that puts it back, and the udev rule that puts it back on a CPU that comes
# online again (cores and SMT switched from the Tuner start on the default).
put $P 0755 system/usr/local/bin/skillfish-cpu-governor usr/local/bin/skillfish-cpu-governor
put $P 0644 system/etc/systemd/system/skillfish-cpu-governor.service etc/systemd/system/skillfish-cpu-governor.service
put $P 0644 system/usr/lib/udev/rules.d/60-skillfish-cpu-governor.rules usr/lib/udev/rules.d/60-skillfish-cpu-governor.rules
# Run by the installer after mount: erases a stale LUKS signature next to a
# fresh filesystem, which made the first boot stop in the initramfs (#72).
put $P 0755 system/usr/local/bin/skillfish-wipe-stale-luks usr/local/bin/skillfish-wipe-stale-luks
# Shared translation dictionary: one file per language, common to all apps. It
# serves the NEW languages (ru, es, pt...); Italian, Polish and Ukrainian stay
# inside the apps, where they have per-context nuances.
put $P 0644 system/usr/share/skillfish/i18n.py                       usr/share/skillfish/i18n.py
# the same dictionary for the shell scripts: every one of them works without it, in English
put $P 0644 system/usr/local/lib/skillfish/lang.sh                   usr/local/lib/skillfish/lang.sh
# The HUD data, shared between the window and the Remote Manager: it is here for
# the same reason as i18n.py, and that is why the two packages that use it depend
# on skillfish-base.
put $P 0644 system/usr/share/skillfish/hud_dati.py                   usr/share/skillfish/hud_dati.py
# The shared «?» bubble: explanations sit behind it, not on the page. It is next
# to i18n.py because it is the same thing: a module that all applications import
# from /usr/share/skillfish.
put $P 0644 system/usr/share/skillfish/aiuto.py                      usr/share/skillfish/aiuto.py
# The colours of every window, read from the desktop theme in use, and the
# small pictures (tick, arrows) the style sheets draw with.
put $P 0644 system/usr/share/skillfish/palette.py                    usr/share/skillfish/palette.py
# What every window does with an error nobody caught: it says so and stays open.
put $P 0644 system/usr/share/skillfish/last_resort.py                usr/share/skillfish/last_resort.py
# Whose Unsloth Studio is it: asked by the service, the engine and both panels.
put $P 0644 system/usr/share/skillfish/studio_user.py                usr/share/skillfish/studio_user.py
for _u in system/usr/share/skillfish/ui/*.svg; do
  put $P 0644 "$_u" "usr/share/skillfish/ui/$(basename "$_u")"
done
# Recognition of real sensors, shared like the two above: fan control uses it and
# they are the same channels that HUD and Monitor read.
put $P 0644 system/usr/share/skillfish/hwmon.py                      usr/share/skillfish/hwmon.py
# What is out of place on the machine: one list for the Status page, the web panel
# and skillfish-report.
put $P 0644 system/usr/share/skillfish/health.py                     usr/share/skillfish/health.py
# the release to move to, when it stands on another Debian
put $P 0644 system/usr/share/skillfish/next_release.py               usr/share/skillfish/next_release.py
put $P 0644 system/usr/share/skillfish/next-release.json             usr/share/skillfish/next-release.json
# Which Proton the launchers use: the Control Center and the Remote Manager.
put $P 0644 system/usr/share/skillfish/steamconf.py                  usr/share/skillfish/steamconf.py
# The answer of the AI engine while it is being written: the same two.
put $P 0644 system/usr/share/skillfish/chat_stream.py                usr/share/skillfish/chat_stream.py
put $P 0644 system/usr/share/skillfish/ai_fit.py                     usr/share/skillfish/ai_fit.py
# What comes first in a search of the Hub: its window and its web page.
put $P 0644 system/usr/share/skillfish/apt_updates.py                usr/share/skillfish/apt_updates.py
put $P 0644 system/usr/share/skillfish/hub_search.py                 usr/share/skillfish/hub_search.py
for _l in system/usr/share/skillfish/i18n/*.json; do
  put $P 0644 "$_l" "usr/share/skillfish/i18n/$(basename "$_l")"
done
put $P 0644 system/etc/systemd/system/skillfish-live-no-lock.service etc/systemd/system/skillfish-live-no-lock.service
put $P 0644 system/etc/systemd/system/skillfish-live-polkit.service etc/systemd/system/skillfish-live-polkit.service
# Kernel hook: runs BEFORE dkms (run-parts goes in alphabetical order and the
# DKMS hook is called "dkms"), so the source is already in place when DKMS tries
# to build it. With a name like zz- we would have fixed the source right after
# the failure, that is never in time.
put $P 0755 system/etc/kernel/postinst.d/00-skillfish-nct6687       etc/kernel/postinst.d/00-skillfish-nct6687
put $P 0755 system/usr/local/bin/skillfish-is-bc250                usr/local/bin/skillfish-is-bc250
# Secure Boot: the tool that gets our key enrolled in the firmware, and the
# PUBLIC certificate it needs. The certificate is public on purpose: it is what
# the user enrolls, and lets anyone verify that a SkillFishOS kernel is really
# ours.
put $P 0755 system/usr/local/bin/skillfish-secureboot            usr/local/bin/skillfish-secureboot
put $P 0644 secureboot/SkillFishOS-SB.cer                        usr/share/skillfishos/SkillFishOS-SB.cer
put $P 0644 system/etc/systemd/system/skillfish-sshd-keygen.service etc/systemd/system/skillfish-sshd-keygen.service
put $P 0644 system/etc/ssh/sshd_config.d/10-skillfish.conf        etc/ssh/sshd_config.d/10-skillfish.conf
put $P 0644 system/etc/systemd/coredump.conf.d/10-skillfish.conf  etc/systemd/coredump.conf.d/10-skillfish.conf
# A crash with no desktop to show it must not mark the system as degraded.
put $P 0644 system/usr/lib/systemd/system/drkonqi-coredump-processor@.service.d/10-skillfish-no-desktop.conf usr/lib/systemd/system/drkonqi-coredump-processor@.service.d/10-skillfish-no-desktop.conf
# and its socket, which systemd tried to start without end for root and the login screen
put $P 0755 system/usr/lib/systemd/user-generators/skillfish-drkonqi-quiet usr/lib/systemd/user-generators/skillfish-drkonqi-quiet
put $P 0644 system/etc/systemd/system/skillfish-core-unlock.service   etc/systemd/system/skillfish-core-unlock.service
put $P 0755 system/usr/local/bin/skillfish-gpu-freq-sampler           usr/local/bin/skillfish-gpu-freq-sampler
put $P 0644 system/etc/systemd/system/skillfish-gpu-freq.service      etc/systemd/system/skillfish-gpu-freq.service
put $P 0644 system/etc/skel/.config/conky/skillfish.conf              etc/skel/.config/conky/skillfish.conf
# The HUD autostart travels together with the conky configuration above: shipping
# one without the other leaves the HUD not starting, or an autostart pointing to
# a file that is not there. It used to belong to NO package, so it only reached
# those who installed from the ISO.
put $P 0644 system/etc/skel/.config/autostart/skillfish-conky.desktop etc/skel/.config/autostart/skillfish-conky.desktop
# Turns off Blueman's autostart: it is the GTK Bluetooth applet and Plasma
# already has its own, themed and in the tray. With both on, TWO appear, and
# Blueman's goes through xembedsniproxy: square dark background, its own icon.
# ⚠️ Nothing is uninstalled: Hidden=true is written in a user file, which takes
# precedence over /etc/xdg/autostart. Whoever wants Blueman removes that file.
put $P 0644 system/etc/skel/.config/autostart/blueman.desktop etc/skel/.config/autostart/blueman.desktop
# skillfish-info: fastfetch in a terminal that stays open. These two did not
# belong to any package either. The command is in a script because in the Exec
# field of a .desktop "%s" is a reserved substitution code and "$" must be
# doubled: desktop-file-validate rejected the old line.
put $P 0755 system/usr/local/bin/skillfish-info                       usr/local/bin/skillfish-info
put $P 0644 system/usr/share/applications/skillfish-info.desktop      usr/share/applications/skillfish-info.desktop
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-info.svg usr/share/icons/hicolor/scalable/apps/skillfish-info.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-info.png usr/share/icons/hicolor/48x48/apps/skillfish-info.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-info.png usr/share/icons/hicolor/128x128/apps/skillfish-info.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-info.png usr/share/icons/hicolor/256x256/apps/skillfish-info.png
put $P 0755 system/usr/local/bin/skillfish-acpi-pstates               usr/local/bin/skillfish-acpi-pstates
put $P 0644 system/usr/share/skillfish/acpi/SSDT-PST.aml              usr/share/skillfish/acpi/SSDT-PST.aml
put $P 0644 system/usr/share/skillfish/acpi/SSDT-PST.dsl              usr/share/skillfish/acpi/SSDT-PST.dsl
put $P 0644 system/usr/share/skillfish/acpi/SSDT-CST.aml              usr/share/skillfish/acpi/SSDT-CST.aml
put $P 0644 system/usr/share/skillfish/acpi/SSDT-CST.dsl              usr/share/skillfish/acpi/SSDT-CST.dsl
put $P 0644 system/usr/share/skillfish/acpi/SSDT-STUBS.aml            usr/share/skillfish/acpi/SSDT-STUBS.aml
put $P 0644 system/usr/share/skillfish/acpi/SSDT-STUBS.dsl            usr/share/skillfish/acpi/SSDT-STUBS.dsl
put $P 0644 system/usr/share/skillfish/acpi/LICENSE.SSDT-STUBS        usr/share/skillfish/acpi/LICENSE.SSDT-STUBS
# The shader cache cap and the PipeWire quantum for games: two small files the
# community converged on (2026-09). There was a third one, the unified heap of
# RADV: with it the driver has no cached memory type left, see COMMUNITY.md.
put $P 0644 system/etc/environment.d/50-skillfish-mesa.conf           etc/environment.d/50-skillfish-mesa.conf
put $P 0644 system/etc/pipewire/pipewire.conf.d/50-skillfish-latency.conf etc/pipewire/pipewire.conf.d/50-skillfish-latency.conf
# The 8-core unlock done before GRUB: an EFI program (Hexxeh, MIT) plus the
# script that puts it first in the boot order. Nothing runs at boot unless
# `skillfish-coreunlock-efi installa` was called.
put $P 0644 system/usr/share/skillfish/coreunlock/bc250-unlock.efi    usr/share/skillfish/coreunlock/bc250-unlock.efi
put $P 0644 system/usr/share/skillfish/coreunlock/LICENSE             usr/share/skillfish/coreunlock/LICENSE
put $P 0644 system/usr/share/skillfish/coreunlock/main.c              usr/share/skillfish/coreunlock/main.c
put $P 0644 system/usr/share/skillfish/coreunlock/Makefile            usr/share/skillfish/coreunlock/Makefile
put $P 0755 system/usr/local/bin/skillfish-coreunlock-efi             usr/local/bin/skillfish-coreunlock-efi
typed $P skillfish-coreunlock-efi skillfish-secureboot skillfish-rollback skillfish-repair-desktop skillfish-report skillfish-ai-mode skillfish-llama
# The SYSTEM version (26.06.x), which is not that of the packages (26.09.x).
# It is in iso/VERSION, the same place the ISO takes it from: a single number,
# a single place. So whoever updates the packages also sees the system version go
# up, instead of staying forever at that of the image they installed from.
MEDIA=$(tr -d ' \n' < iso/VERSION 2>/dev/null)
[ -n "$MEDIA" ] || { echo "iso/VERSION is missing: I do not know which version to stamp" >&2; exit 2; }
# ⚠️ PUT THE REPOSITORY FILE, THEN STAMP THE COPY. Every `put` records the
# source, and `ctrl` further on builds the changelog by running `git log` on each:
# given a file from /tmp, git exited 128 and the build died silently.
put $P 0644 system/usr/lib/os-release usr/lib/os-release

# ⚠️ THE «ABOUT THIS SYSTEM» WINDOW DOES NOT READ os-release. It reads
# /etc/xdg/kcm-about-distrorc, which said «26.06» on all three machines while
# os-release already said 26.06.5. The file belongs to desktop-base, so it
# travels with a divert like the others.
install -d "$OUT/$P/etc/xdg"
cat > "$OUT/$P/etc/xdg/kcm-about-distrorc" <<KCM
[General]
LogoPath=skillfishos
Version=${MEDIA} "Aetherium"
KCM
note_src $P system/usr/lib/os-release

# /etc/lsb-release belongs to no package: we write it.
cat > "$OUT/$P/etc/lsb-release" <<LSB
DISTRIB_ID=SkillFishOS
DISTRIB_RELEASE=${MEDIA}
DISTRIB_CODENAME=aetherium
DISTRIB_DESCRIPTION="SkillFishOS ${MEDIA} (Aetherium)"
LSB

# /etc/issue and issue.net belong to base-files: divert them too.
printf 'SkillFishOS %s "Aetherium" \\n \\l\n\n' "$MEDIA" > "$OUT/$P/etc/issue"
printf 'SkillFishOS %s "Aetherium"\n' "$MEDIA" > "$OUT/$P/etc/issue.net"
echo "    version also in kcm-about-distrorc, lsb-release, issue: $MEDIA"
sed -i -e "s|^PRETTY_NAME=.*|PRETTY_NAME=\"SkillFishOS ${MEDIA} (Aetherium)\"|" \
       -e "s|^VERSION=.*|VERSION=\"${MEDIA} (Aetherium)\"|" \
       -e "s|^VERSION_ID=.*|VERSION_ID=\"${MEDIA}\"|" \
       "$OUT/$P/usr/lib/os-release"
echo "    os-release stamped: $MEDIA"

# ⚠️ skillfish-boot IS A DEPENDENCY, and the direction is intended.
# That package brings the /etc/default/grub.d fragment that sets the board
# parameters only on a BC-250, and skillfish-clean-cmdline, which takes them away
# from machines that are not one. Until 17/09/2026 NOTHING depended on it
# (`apt-cache rdepends skillfish-boot` was empty): it only arrived by installing
# from an ISO built after 12/09, that is from none of the published ones. The other
# way round would be useless: nobody installs skillfish-boot by name, while
# everybody has skillfish-base.
# skillfish-desktop-guard for the same reason as skillfish-boot: base is the
# one package every installation already has, so this is how the guard reaches
# machines installed before it existed (issue #87).
# Sound, scanning and printing, from the same review of 26.06.5: the ISO is
# built without Recommends, so alsa-ucm-conf (a Recommends of libasound2) never
# arrived, and without its UCM profiles the SOF audio of modern mini PCs stays
# on "Dummy output". sane-airscan and skanlite give the scanner drivers that
# were there something to scan with; print-manager is the Printers page of the
# KDE settings. Depends, not Recommends: installs from 26.06.5 have Recommends
# switched off until this very version moves 00recommends away.
# usb-modeswitch: common USB Wi-Fi/Bluetooth combo adapters (Realtek RTL8851BU
# and the like) start in CD-ROM installer mode, and only usb-modeswitch with its
# data package flips them to the real device. docs/OPTIMIZATIONS.md promised it,
# but nothing installed it (issue #136).
ctrl $P "systemd, libnotify-bin, python3, btrfs-progs, cpio, locales, mokutil, systemd-zram-generator, systemd-timesyncd | time-daemon, sshpass, openssh-client, skillfish-boot, skillfish-desktop-guard, fastfetch, alsa-ucm-conf, alsa-topology-conf, sane-airscan, skanlite, print-manager, usb-modeswitch, usb-modeswitch-data" "SkillFishOS base - hardware watchdog + freeze detector + 8-core unlock" \
  "The watchdog that reboots the board if it stops answering, the freeze detector,
the 8-core unlock, the shared translation dictionary and the sensor tables the
applications read. It is also the one place that asks the SMU how much power the
board, the CPU and the GPU are drawing, and publishes the three numbers for
everything else to read. It pulls in skillfish-boot, which keeps the kernel
command line honest: the board's parameters on a board, and off everything else."
# The thermal guard of the CPU works from the mark bc250_apply.py leaves since
# 26.12.8: next to an older one it would run without ever lowering the clock.
sed -i 's/^Depends: .*/&\nBreaks: skillfish-smu-oc (<< 26.12.8~)/' "$OUT/$P/DEBIAN/control"
# Issue #103: the images carry a kernel but not skillfishos-kernel, the package
# that apt upgrades and that fetches every newer kernel. Without it the Hub never
# offers one: installs from 26.06.5 sat on 7.2.5 while 7.2.6 was out.
# Recommends, not Depends: skillfishos-kernel depends on skillfish-base, and a
# cycle would let dpkg configure the kernel before the base it needs. apt
# installs a Recommends that is new in the upgraded version, so the next update
# brings it in, and it does not put it back on a machine where it was removed.
# nvtop is the lower half of the AI mode screen; without it there is a login prompt.
# figlet writes there the name and the speed of the model; without it, plain letters.
# curl asks llama-server for that speed.
sed -i 's/^Depends: .*/&\nRecommends: skillfishos-kernel, nvtop, figlet, curl/' "$OUT/$P/DEBIAN/control"
# base needs its own postinst: enable the watchdog and the freeze check.
# NOTE: core-unlock is only *enabled* (never --now): it warm-reboots the machine when
# it flips the mask, which must not happen during apt. It fires on the next boot.
cat > "$OUT/$P/DEBIAN/postinst" <<'POSTINST'
#!/bin/sh
set -e
# The sudo rule of the live session makes no sense on an installed system: the
# live user no longer exists there. If it stays, it is a line just waiting for
# someone to create a user with that name.
if [ -f /etc/sudoers.d/99-skillfish-live ] && ! id live >/dev/null 2>&1; then
    rm -f /etc/sudoers.d/99-skillfish-live
fi
# ⚠️ Issue #98: enabling only writes symlinks, so it happens here, outside the
# /run/systemd/system test below, which is false in the ISO chroot. Written
# inside it, none of these reached an image: the live session had its lock
# screen and no snapshot permissions, and only hook 0140 saved the rest.
# sf_enable comes from scripts/deb-snippets: what a person disabled stays so.
sf_enable skillfish-sshd-keygen.service skillfish-live-no-lock.service \
         skillfish-live-polkit.service skillfish-freeze-check.service \
         skillfish-core-unlock.service skillfish-gpu-freq.service \
         skillfish-wol.service skillfish-cpu-governor.service \
         skillfish-firstboot-snapshots.service skillfish-no-sleep.service \
         skillfish-apt-lists.service skillfish-heartbeat.service \
         skillfish-panic.service skillfish-dp-hotswap.service
# amdgpu reads its options from the initramfs too, so the gpu_recovery=-1 of
# zz-skillfish-gpu-recovery.conf only counts at boot once the initramfs has it.
# Rebuilt only where another file asks for gpu_recovery=0, so that an ordinary
# upgrade does not pay for it; inside dpkg, update-initramfs just activates the
# initramfs-tools trigger and the rebuild happens once, at the end.
if grep -lsE '^[[:space:]]*options[[:space:]]+amdgpu[[:space:]].*gpu_recovery=0([[:space:]]|$)' \
     /etc/modprobe.d/*.conf /usr/lib/modprobe.d/*.conf 2>/dev/null \
     | grep -qv '/zz-skillfish-gpu-recovery.conf$' \
   && command -v update-initramfs >/dev/null 2>&1; then
  update-initramfs -u || true
fi
# The 26.06 ISOs left live-build's "no Recommends" in the installed system
# (/etc/apt/apt.conf.d/00recommends): every apt install made there skipped the
# Recommends, which is how alsa-ucm-conf went missing. Moved away only when it is
# exactly live-build's two lines, and never inside a chroot, where it is the ISO
# build that needs it.
F=/etc/apt/apt.conf.d/00recommends
if [ -f "$F" ] && ! systemd-detect-virt --chroot --quiet 2>/dev/null \
   && [ "$(grep -v '^[[:space:]]*$' "$F" | tr -s ' \t' ' ')" = 'APT::Install-Recommends "false";
Aptitude::Recommends-Important "false";' ]; then
  mkdir -p /var/backups/skillfish
  mv "$F" /var/backups/skillfish/00recommends.live-build
fi
# Issue #137: the Recommends on skillfishos-kernel (#103) never reached the
# installs it was written for. It arrived while 00recommends was still switched
# on, so apt skipped it, and apt only installs a Recommends that is new in the
# upgraded version: once skipped, never again. Changing the version constraint
# does not make it new (tried with apt 3.3.7), and an image installed today
# jumps to this version in one upgrade, with 00recommends still read by the apt
# that runs it. So the wrapper is installed here, after that apt lets go of the
# lock, the same way skillfishos-kernel installs its kernel. Only where the
# backup above proves the system came from an image without Recommends, only if
# dpkg has never had the wrapper selected and apt never removed it, and only
# until it worked once: someone who removed it keeps it removed.
KC_DONE=/var/lib/skillfish/kernel-catchup.done
if [ -d /run/systemd/system ] && [ -f /var/backups/skillfish/00recommends.live-build ] \
   && [ ! -e "$KC_DONE" ] && command -v systemd-run >/dev/null 2>&1 \
   && ! systemd-detect-virt --chroot --quiet 2>/dev/null; then
  KC_WANT=$(dpkg-query -W -f='${db:Status-Abbrev}' skillfishos-kernel 2>/dev/null | cut -c1)
  if [ "$KC_WANT" != i ] && [ "$KC_WANT" != h ] \
     && ! zgrep -qE '^(Remove|Purge): .*skillfishos-kernel:' /var/log/apt/history.log* 2>/dev/null; then
    mkdir -p /var/lib/skillfish
    systemd-run --quiet --on-active=30 --unit=skillfish-kernel-catchup \
      --setenv=DEBIAN_FRONTEND=noninteractive \
      /bin/sh -c "apt-get -y -q -o DPkg::Lock::Timeout=3600 install skillfishos-kernel && touch $KC_DONE" \
      >/dev/null 2>&1 || true
  fi
fi
if [ -d /run/systemd/system ]; then
  systemctl daemon-reload || true
  # The managers of root and of the login screen that are running read our generator
  # skillfish-drkonqi-quiet only now: without this the journal goes on filling until the
  # next restart.
  for M in $(systemctl list-units --plain --no-legend 'user@*.service' 2>/dev/null | cut -d' ' -f1); do
    U=${M#user@}; U=${U%.service}
    [ "$U" -lt 1000 ] 2>/dev/null && systemctl reload "$M" >/dev/null 2>&1 || true
  done
  # Up to 26.12.7 that unit also started ssh.service at every boot, enabled or
  # not, and some older images had it disabled: without this line, whoever reaches
  # such a machine only over the network would be locked out by the next reboot.
  # Once, and only where SSH is answering now. From here on "disable" holds.
  if [ -n "${2:-}" ] && dpkg --compare-versions "$2" lt 26.12.8 \
     && systemctl is-active --quiet ssh.service \
     && [ "$(systemctl is-enabled ssh.service 2>/dev/null)" = disabled ]; then
    systemctl enable ssh.service >/dev/null 2>&1 || true
  fi
  [ -f /etc/ssh/ssh_host_ed25519_key ] || ssh-keygen -A || true
  sf_start skillfish-freeze-check.service
  # Now, not at the next reboot: the hang they catch does not wait. Both units
  # carry the BC-250 condition, so elsewhere starting them does nothing.
  sf_start skillfish-panic.service skillfish-heartbeat.service
  # Now, not at the next boot: the board that is updating may be the one that
  # goes to sleep in fifteen minutes and never comes back.
  /usr/local/bin/skillfish-no-sleep || true
  # enable --now starts it only if stopped: if it was already active with the old
  # definition, the new one (RemainAfterExit + ExecStop) would not take effect
  # until reboot. The try-restart is harmless: it writes the marker and consumes
  # it again right away.
  systemctl try-restart skillfish-freeze-check.service || true
  # Withdraws the lines written by the detector from before 18/08/2026, the one
  # that called every clean reboot a freeze. They stay in a file alongside, they
  # are not deleted: they were wrong data, not data to throw away.
  # ⚠️ Told apart by FORMAT: the old one wrote «unclean-shutdown cpu=», the new
  # one writes «unclean-shutdown profile=». So whoever also has real hangs,
  # recorded by the new one, keeps them.
  # ⚠️ Only once: without the marker every update would redo the work, and on a
  # machine where someone had put the file back by hand it would take it away
  # again.
  FRZLOG=/var/log/skillfish-freeze.log
  FRZOLD=/var/log/skillfish-freeze.log.vecchio-rilevatore
  FRZMARK=/var/lib/skillfish/freeze-log-ritirato
  if [ ! -e "$FRZMARK" ]; then
    if [ -f "$FRZLOG" ] && grep -q "unclean-shutdown cpu=" "$FRZLOG" 2>/dev/null; then
      grep "unclean-shutdown cpu=" "$FRZLOG" >> "$FRZOLD" 2>/dev/null || true
      grep -v "unclean-shutdown cpu=" "$FRZLOG" > "$FRZLOG.nuovo" 2>/dev/null || true
      mv "$FRZLOG.nuovo" "$FRZLOG" 2>/dev/null || true
      chmod 0644 "$FRZLOG" "$FRZOLD" 2>/dev/null || true
    fi
    mkdir -p /var/lib/skillfish && : > "$FRZMARK"
  fi
  # Cleans up what the live session leaves behind on an installed system: the
  # autologin of the 'live' user and the orphan getty generator.
  # It does nothing if there is nothing to do, and it is the only way to reach
  # those who installed before the fix existed.
  /usr/local/bin/skillfish-clean-live-autologin >/dev/null 2>&1 || true
  # The kernel hook is for FUTURE kernels; whoever already installed 7.2 by hand,
  # or will install it in the same transaction as this package, needs the source
  # fixed now.
  /usr/local/bin/skillfish-fix-nct6687 >/dev/null 2>&1 || true
  # Remedies for flatpaks that do not start on this hardware (for now ProtonUp-Qt,
  # which aborts at startup because GLX has no single-buffer configurations).
  /usr/local/bin/skillfish-flatpak-rimedi >/dev/null 2>&1 || true
  # Since 16/08/2026 the 8-core unlock is ON DEMAND: the service stays enabled
  # but does not start without the flag file. Whoever already had 8 cores has
  # them because the old service unlocked them on its own: if at update time the
  # mask is already 0xFF it means they were using them, and we do not turn them
  # off under their nose. Whoever did not have them stays as before.
  # ⚠️ Only coming from those versions. Without the check, whoever turned the
  # switch off and updated before the next power off (the 8 cores stay on until
  # then) got it back on.
  if [ -n "${2:-}" ] && dpkg --compare-versions "$2" lt 26.08.27 \
     && [ ! -e /etc/skillfish/core-unlock.abilitato ] \
     && [ "$(/usr/local/bin/skillfish-core-unlock --maschera 2>/dev/null)" = "0xff" ]; then
    mkdir -p /etc/skillfish
    printf '%s\n' \
      "# Created when updating from a version where the unlock was automatic:" \
      "# this machine already had the 8 cores on, so it keeps them." \
      "# Turn it off with the 8 cores switch in SkillFishOS Tuner." \
      > /etc/skillfish/core-unlock.abilitato
  fi
  # ntsync is needed by Proton: load it now, not at the next reboot
  modprobe ntsync 2>/dev/null || true
  # hardware guard on the BC-250-specific services: without it, on a normal PC
  # they restart every 5 seconds forever
  for u in cyan-skillfish-governor skillfish-core-unlock skillfish-cu            skillfish-gpu-freq skillfish-gpu-util skillfish-thermal-guard            skillfish-dp-hotswap bc250-smu-oc; do
    f=""
    for d in /etc/systemd/system /usr/lib/systemd/system; do
      [ -f "$d/$u.service" ] && { f="$d/$u.service"; break; }
    done
    [ -n "$f" ] || continue
    grep -q 'ExecCondition=/usr/local/bin/skillfish-is-bc250' "$f" && continue
    grep -q '^ExecStart=' "$f" || continue
    # The newline must be written as \n in the substitution. There used to be a
    # REAL newline inside the single quotes, and sed answered
    #   sed: -e expression #1, char 65: unterminated `s' command
    # that is it inserted NOTHING: the hardware guard was never added to these
    # services, which is exactly the fault it was meant to prevent.
    sed -i '0,/^ExecStart=/s|^ExecStart=|ExecCondition=/usr/local/bin/skillfish-is-bc250\nExecStart=|' "$f" || true
  done
  systemctl daemon-reload || true
  sf_start skillfish-gpu-freq.service
  # the one of the version before goes on with the old program until the next restart
  systemctl try-restart skillfish-gpu-freq.service 2>/dev/null || true
  # the earlier failed state stays stuck even after the fix
  systemctl reset-failed skillfish-wol.service bc250-smu-oc.service 2>/dev/null || true
  sf_start skillfish-wol.service
  udevadm control --reload 2>/dev/null || true
  # Btrfs snapshot: enable the service and take them now, not at the next reboot.
  # Whoever installed from an earlier ISO does not have /.snapshots as a
  # subvolume and so has not even one restore point: with this update they get it
  # right away. On the build machine the script sees that everything is already
  # there and exits in an instant.
  if [ -x /usr/local/bin/skillfish-firstboot-snapshots.sh ]; then
    /usr/local/bin/skillfish-firstboot-snapshots.sh || true
  fi
  # Autologin left over from the live session. On the installed system it points
  # to a user that does not exist there: SDDM tries at every boot, fails with
  # "could not identify user" and falls back to the login screen. No harm, but a
  # red line in the journal at every boot.
  # The condition is precise: the file is touched ONLY if the named user does not
  # exist. On the live session the user is there and the file stays where it is,
  # which is exactly what is needed for the live to start without asking
  # anything.
  AL=/etc/sddm.conf.d/autologin.conf
  if [ -f "$AL" ]; then
    u=$(sed -n 's/^ *User *= *//p' "$AL" | head -1)
    if [ -n "$u" ] && ! id "$u" >/dev/null 2>&1; then
      rm -f "$AL"
      echo "SkillFishOS: removed the automatic login of user «$u», who does not exist on this system"
    fi
  fi
  # and the recovery entries in the menu, right away
  [ -x /usr/local/bin/skillfish-snapshot-menu ] && /usr/local/bin/skillfish-snapshot-menu || true
  modprobe sp5100_tco 2>/dev/null || true
  # Images built with live-build took a second pair of snapshots at every apt run, beside
  # the one of Debian: two updates filled the room meant for three.
  if [ -f /etc/apt/apt.conf.d/80snapper ] && [ -f /etc/apt/apt.conf.d/80-btrfs-snapshot ]; then
    rm -f /etc/apt/apt.conf.d/80-btrfs-snapshot /usr/local/bin/skillfish-apt-snapshot
  fi
  # The image wrote this one too, with force=1 for every machine: ours above asks the
  # board first, and the options of a second file would be added all the same.
  OLDNCT=/etc/modprobe.d/skillfish-nct6687.conf
  if grep -qs "^# The BC-250 fan sensor" "$OLDNCT"; then rm -f "$OLDNCT"; fi
  modprobe nct6687 2>/dev/null || true
  systemctl daemon-reexec || true
fi

# ACPI P-states: the BC-250 firmware exposes no _PSS, so Linux has no cpufreq at all.
# The helper injects an SSDT via GRUB's early initrd and no-ops on anything that is
# not a BC-250. It only rewrites the GRUB config — the change lands on next boot.
# "auto", not "enable": on a machine that is not a BC-250 the table must not just
# be left "not enabled", it must be REMOVED, because the image carries it over
# from the development board where it was active. With "enable" the script only
# said "not a BC-250" and left, leaving the injection in place and 32 ACPI errors
# at every boot.
/usr/local/bin/skillfish-acpi-pstates auto || true

# HUD: no more manual migration of the bars.
# It was needed when the bars were written in the configuration: going from 6 to
# 8 cores the two lines had to be rewritten. Since skillfish-hud-config v11 the
# bars are no longer there (skillfish-hud-cpubars prints them at every conky
# round), and a configuration older than v11 is regenerated by skillfish-hud at
# first start, thanks to the generator signature. Rewriting lines that no longer
# exist would do no harm, but would tell a lie to whoever reads the code.

# The four languages of SkillFishOS.
#
# The Polish translations (by cyryllo) have been in the apps for months, but on
# the image only en_US and it_IT were generated: without the generated locale,
# KDE does not show the language in the settings menu and SDDM does not offer it.
# So Polish was present in the code and unreachable for the user. Checked on the
# board with `locale -a`: two entries in all.
#
# Here we enable all four in locale.gen and regenerate, but only if something
# really changed: locale-gen takes a long time and there is no point redoing it
# at every package update.
if [ -f /etc/locale.gen ]; then
  need=0
  for l in en_US.UTF-8 it_IT.UTF-8 pl_PL.UTF-8 uk_UA.UTF-8; do
    if grep -qE "^${l} UTF-8" /etc/locale.gen; then
      continue
    elif grep -qE "^[#[:space:]]*${l} UTF-8" /etc/locale.gen; then
      sed -i "s|^[#[:space:]]*\(${l} UTF-8\)|\1|" /etc/locale.gen
      need=1
    else
      echo "${l} UTF-8" >> /etc/locale.gen
      need=1
    fi
  done
  if [ "$need" = 1 ]; then
    echo "skillfish-base: generating the it/en/pl/uk locales (this takes a few seconds)"
    locale-gen >/dev/null 2>&1 || true
  fi
fi

# The thermal guard reads from here the temperature above which it slows down the
# CPU. ⚠️ That limit used to be written INSIDE the guard script, and the Tuner
# rewrote the whole script at every change: two copies of the same logic, and a
# fix made in the package file disappeared at the first change from the Tuner.
# Now there is one script and the limit is here.
# Whoever updates from an old version restarts from the default: the value they
# had chosen still lives in the Tuner profile and comes back by itself as soon as
# the profile is reapplied.
if [ ! -f /etc/skillfish/thermal-guard.conf ]; then
  mkdir -p /etc/skillfish
  {
    echo '# Temperature above which the CPU is slowed down by 100 MHz.'
    echo 'LIMITE=95'
  } > /etc/skillfish/thermal-guard.conf
fi

# Migration to the 95 C thermal limit, for machines already installed.
#
# Until now we shipped 85, and that number reaches the silicon:
# bc250-smu-oc.service applies /etc/bc250-smu-oc.conf at every boot and pushes
# it into the SMU with messages 0x8b and 0x8c. So our 85 was overwriting the
# firmware's own value - 95 for the CPU zone, 100 for the GPU zone - on every
# machine. A fresh install now gets 95 from the block above; one that is
# already out there keeps its own file, so it gets moved here.
#
# Only an untouched 85 is moved, and only once. The stamp is what makes it
# once: a user who puts 85 back afterwards keeps it. Any other value is a
# choice somebody made and is left alone.
#
# The guard is restarted so its half takes effect immediately. The firmware
# half waits for the next boot, or for the first time the guard steps in,
# because it applies through the same bc250_apply.py. Nothing talks to the SMU
# from inside an apt transaction on purpose: the user may be in a game.
if [ "$1" = configure ] && [ ! -e /var/lib/skillfish/limite-95-migrato ]; then
  mosso=0
  if [ -f /etc/skillfish/thermal-guard.conf ] &&
     grep -q '^LIMITE=85[[:space:]]*$' /etc/skillfish/thermal-guard.conf; then
    sed -i 's/^LIMITE=85[[:space:]]*$/LIMITE=95/' /etc/skillfish/thermal-guard.conf
    mosso=1
  fi
  if [ -f /etc/bc250-smu-oc.conf ] &&
     grep -q '^max_temperature[[:space:]]*=[[:space:]]*85[[:space:]]*$' /etc/bc250-smu-oc.conf; then
    sed -i 's/^max_temperature[[:space:]]*=[[:space:]]*85[[:space:]]*$/max_temperature = 95/' /etc/bc250-smu-oc.conf
    mosso=1
  fi
  mkdir -p /var/lib/skillfish
  : > /var/lib/skillfish/limite-95-migrato
  if [ "$mosso" = 1 ]; then
    echo "skillfish-base: thermal limit moved from 85 to 95 C, the firmware's own value"
    systemctl try-restart skillfish-thermal-guard.service >/dev/null 2>&1 || true
  fi
fi

# The thermal guard no longer writes the file with the clock the user chose, and
# works from the mark bc250_apply.py leaves in /run. Where the old guard was in the
# middle of something, the value of the user goes back into their file; and since
# the clock in use was set before the mark existed, the mark is made here, once.
# BEGIN guard-migration
if [ "$1" = configure ] && [ -f /var/lib/skillfish/thermal-guard ]; then
  sf_num() { sed -n "s/^$1[[:space:]]*=[[:space:]]*\(-\{0,1\}[0-9]\{1,\}\)[[:space:]]*$/\1/p" "$2" 2>/dev/null | head -1; }
  sf_target=$(sf_num obiettivo /var/lib/skillfish/thermal-guard)
  sf_ours=$(sf_num nostro /var/lib/skillfish/thermal-guard)
  sf_freq=$(sf_num frequency /etc/bc250-smu-oc.conf)
  # applied in this boot? the service says so (and that it worked: a start that was
  # refused has an end too), or a clock no stock CPU reaches
  sf_ran=$(systemctl show -p ExecMainExitTimestampMonotonic --value bc250-smu-oc.service 2>/dev/null || true)
  [ "$(systemctl show -p ExecMainStatus --value bc250-smu-oc.service 2>/dev/null || true)" = 0 ] || sf_ran=0
  sf_mhz=$(awk -F: "/^cpu MHz/ {m = (\$2 > m) ? \$2 : m} END {printf \"%d\", m}" /proc/cpuinfo 2>/dev/null || true)
  if [ -n "$sf_freq" ] && [ ! -e /run/skillfish-cpu-applied ] &&
     { [ "${sf_ran:-0}" -gt 0 ] || [ "${sf_mhz:-0}" -gt 3550 ]; } 2>/dev/null; then
    {
      echo "frequency=$sf_freq"
      echo "scale=$(sf_num scale /etc/bc250-smu-oc.conf)"
      echo "max_temperature=$(sf_num max_temperature /etc/bc250-smu-oc.conf)"
      echo "stamp=1"
    } > /run/skillfish-cpu-applied
  fi
  if [ -n "$sf_freq" ] && [ "$sf_freq" = "$sf_ours" ] && [ "${sf_target:-0}" -gt "$sf_freq" ]; then
    sed -i "s/^frequency[[:space:]]*=.*/frequency = $sf_target/" /etc/bc250-smu-oc.conf
    # the guard still owes those MHz: it gives them back when the board is cool
    printf "obiettivo=%s\nnostro=1\n" "$sf_target" > /run/skillfish-thermal-guard
    echo "skillfish-base: the CPU clock you chose, $sf_target MHz, is back in /etc/bc250-smu-oc.conf"
  fi
  rm -f /var/lib/skillfish/thermal-guard
  systemctl try-restart skillfish-thermal-guard.service >/dev/null 2>&1 || true
fi
# END guard-migration

# The 8-core unlock done BEFORE the bootloader (Hexxeh's EFI program, MIT):
# only on a BC-250, only where the user opted into the unlock, only with an
# ESP. Verified with a cold boot on the dev board (BIOS P3.00): one OS boot
# instead of two. The in-OS service stays as the fallback and does nothing
# when it finds the mask already at 0xFF.
if [ "$1" = configure ] && [ -x /usr/local/bin/skillfish-is-bc250 ] && /usr/local/bin/skillfish-is-bc250 >/dev/null 2>&1 \
   && [ -e /etc/skillfish/core-unlock.abilitato ] && [ ! -e /etc/skillfish/core-unlock-efi.off ] && [ -d /boot/efi/EFI ]; then
  /usr/local/bin/skillfish-coreunlock-efi installa >/dev/null 2>&1 || true
fi

# The Steam overlay fix is a user unit: --global covers every user, later ones
# included. Who is logged in now gets it straight away, without logging out.
if [ "$1" = configure ]; then
  sf_enable --user skillfish-steam-overlay-fix.service skillfish-steam-overlay-fix.path
  if [ -d /run/systemd/system ]; then
    for _run in /run/user/[0-9]*; do
      _uid=${_run##*/}
      [ "$_uid" -ge 1000 ] 2>/dev/null || continue
      timeout 10 systemctl --user -M "$_uid@" daemon-reload >/dev/null 2>&1 || continue
      timeout 10 systemctl --user -M "$_uid@" start --no-block \
        skillfish-steam-overlay-fix.service skillfish-steam-overlay-fix.path >/dev/null 2>&1 || true
    done
  fi
fi
exit 0
POSTINST
# On removal the SSDT would vanish while GRUB still referenced it, so undo the
# bootloader change before the files go away.
cat > "$OUT/$P/DEBIAN/prerm" <<'PRERM'
#!/bin/sh
set -e
if [ "$1" = remove ] || [ "$1" = purge ]; then
  [ -x /usr/local/bin/skillfish-acpi-pstates ] && /usr/local/bin/skillfish-acpi-pstates disable --package || true
  # the entry of the 8-core unlock is in the firmware: nothing else would take it out
  [ -x /usr/local/bin/skillfish-coreunlock-efi ] && /usr/local/bin/skillfish-coreunlock-efi togli >/dev/null 2>&1 || true
fi
exit 0
PRERM
# ⚠️ THE DIVERT MUST BE SET BEFORE THE FILE ARRIVES. /usr/lib/os-release belongs
# to base-files: without diverting it, dpkg refuses to unpack skillfish-base and
# leaves the system half done (it happened on 13/09 with /etc/skel/.face). The
# divert is needed later too: without it, the first base-files update takes the
# file back and the version becomes Debian's again.
cat > "$OUT/$P/DEBIAN/preinst" <<'PREINST'
#!/bin/sh
set -e

# ⚠️ DO NOT DECIDE ON THE CLEAN CASE, DECIDE ON WHAT YOU FIND.
# On a machine where someone ran fix-osrelease-branding.sh by hand there is
# already a LOCAL diversion, which belongs to no package. Adding ours on top makes
# dpkg-divert exit with 2: the preinst fails, dpkg cancels the upgrade, and the
# person updating does not understand why. Tried on the development board on
# 13/09/2026, and that is exactly how it went.
# ⚠️ THREE MORE FILES, SAME STORY. kcm-about-distrorc belongs to desktop-base,
# issue and issue.net to base-files: without diverting them dpkg refuses to unpack
# and leaves the system half done. lsb-release belongs to nobody and is not
# diverted.
for F in /etc/xdg/kcm-about-distrorc /etc/issue /etc/issue.net; do
    Q=$(dpkg-divert --listpackage "$F" 2>/dev/null || true)
    if [ "$Q" != "skillfish-base" ]; then
        if [ "$Q" = LOCAL ]; then
            dpkg-divert --local --no-rename --remove "$F"
        elif [ -n "$Q" ]; then
            dpkg-divert --package "$Q" --no-rename --remove "$F"
        fi
        if [ -e "$F.debian" ]; then
            dpkg-divert --package skillfish-base --divert "$F.debian" \
                --no-rename --add "$F"
        else
            dpkg-divert --package skillfish-base --divert "$F.debian" \
                --rename --add "$F"
        fi
    fi
done

CHI=$(dpkg-divert --listpackage /usr/lib/os-release 2>/dev/null || true)

if [ "$CHI" != "skillfish-base" ]; then
    # ⚠️ REMOVE IT WITHOUT RENAMING. Renaming means putting
    # /usr/lib/os-release.debian back in place of /usr/lib/os-release, where a
    # file is already there: the command fails, and if the error is swallowed the
    # add afterwards runs into the diversion still present (exit 2, upgrade
    # cancelled). Measured on the development board on 13/09/2026.
    # ⚠️ WHOSE DIVERSION IT IS MUST BE SPELLED OUT. Inside a maintainer script
    # dpkg exports DPKG_MAINTSCRIPT_PACKAGE and dpkg-divert takes it as
    # --package: a bare --remove asks to remove skillfish-base's diversion, and
    # if the present one is local the two do not match («package mismatch», exit
    # 2, upgrade cancelled). By hand, in a shell, the same lines worked: that
    # variable is not there.
    if [ "$CHI" = LOCAL ]; then
        dpkg-divert --local --no-rename --remove /usr/lib/os-release
    elif [ -n "$CHI" ]; then
        dpkg-divert --package "$CHI" --no-rename --remove /usr/lib/os-release
    fi

    # ⚠️ AND HERE --rename IS NEEDED, but only if the Debian file is not already
    # set aside: in the clean case it moves the base-files one to .debian instead
    # of leaving it under ours. If .debian is already there, renaming would
    # overwrite it.
    if [ -e /usr/lib/os-release.debian ]; then
        dpkg-divert --package skillfish-base --divert /usr/lib/os-release.debian \
            --no-rename --add /usr/lib/os-release
    else
        dpkg-divert --package skillfish-base --divert /usr/lib/os-release.debian \
            --rename --add /usr/lib/os-release
    fi
fi
# if it was already ours, touch nothing

exit 0
PREINST

# And when the package goes away, the Debian file goes back in its place.
cat > "$OUT/$P/DEBIAN/postrm" <<'POSTRM'
#!/bin/sh
set -e
# abort-install: the preinst put Debian's files aside and the unpacking then failed (a
# full disk), so nobody would bring them back and the machine had no os-release.
if [ "$1" = remove ] || [ "$1" = purge ] || [ "$1" = abort-install ]; then
    dpkg-divert --package skillfish-base --divert /usr/lib/os-release.debian \
        --rename --remove /usr/lib/os-release || true
    for F in /etc/xdg/kcm-about-distrorc /etc/issue /etc/issue.net; do
        dpkg-divert --package skillfish-base --divert "$F.debian" \
            --rename --remove "$F" || true
    done
fi
exit 0
POSTRM

chmod 0755 "$OUT/$P/DEBIAN/postinst" "$OUT/$P/DEBIAN/prerm" \
           "$OUT/$P/DEBIAN/preinst" "$OUT/$P/DEBIAN/postrm"

P=skillfish-console
# The AppStream page: without it the description exists only in English,
# because apt keeps it in control and there is only one language there.
shot $P apps/console/os.skillfish.console.metainfo.xml
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-console.svg usr/share/icons/hicolor/scalable/apps/skillfish-console.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-console.png usr/share/icons/hicolor/48x48/apps/skillfish-console.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-console.png usr/share/icons/hicolor/128x128/apps/skillfish-console.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-console.png usr/share/icons/hicolor/256x256/apps/skillfish-console.png
put $P 0755 system/usr/local/bin/skillfish-gaming-mode usr/local/bin/skillfish-gaming-mode
# Steam's Deck maps send some native games (Portal 2) to Proton, where they
# crash: the console puts them back on the native runtime before starting Steam.
put $P 0755 system/usr/local/bin/skillfish-console-native usr/local/bin/skillfish-console-native
put $P 0644 system/usr/share/wayland-sessions/skillfish-gaming.desktop usr/share/wayland-sessions/skillfish-gaming.desktop
# The command that lets you EXIT the console. With -steamos3 Steam thinks it is
# on SteamOS and to go back to the desktop runs `steamos-session-select
# desktop`: we did not have it, so it stayed forever on "switching to desktop".
#
# Two copies: one on the host, one in /opt because Steam is a flatpak and runs it
# INSIDE the sandbox. It cannot be under /usr: there the sandbox already has its
# own runtime and flatpak refuses to mount the host path over it.
put $P 0755 system/usr/local/bin/steamos-session-select usr/local/bin/steamos-session-select
put $P 0755 system/usr/local/bin/steamos-session-select opt/skillfish/steam-bin/steamos-session-select
put $P 0755 system/usr/local/bin/skillfish-console-permessi usr/local/bin/skillfish-console-permessi
ctrl $P "gamescope, flatpak" "SkillFishOS Console - SteamOS-style Big Picture session" \
  "A session that opens straight into a full-screen interface driven with a
controller. Separate from the desktop session, chosen at login."
# Steam must be able to find and run that command, and to shut down the machine:
# the permissions are all in skillfish-console-permessi, which the postinst calls
# here and skillfish-giochi-cartella again at first boot (the image loses the
# filesystems= lines when it is cleaned up).
cat > "$OUT/$P/DEBIAN/postinst" <<'POSTCONS'
#!/bin/sh
set -e
if command -v flatpak >/dev/null 2>&1; then
  /usr/local/bin/skillfish-console-permessi 2>/dev/null || true
  # The launchers must see /games as soon as they are installed. The installer
  # creates the @games subvolume (compress=zstd:1, copy-on-write disabled) but
  # flatpaks only see what we grant them: without this, Steam cannot write in the
  # games folder and the user has to work it out alone.
  for _app in com.valvesoftware.Steam com.heroicgameslauncher.hgl               io.github.ryubing.Ryujinx org.vinegarhq.Sober; do
    flatpak override --system --filesystem=/games "$_app" 2>/dev/null || true
  done
  # ⚠️ MANGOHUD=1 is NOT shipped: it would turn on the overlay on every game,
  # always. skillfish-banco turns it on when there is something to measure.
fi
exit 0
POSTCONS
chmod 0755 "$OUT/$P/DEBIAN/postinst"

P=skillfish-dashboard
put $P 0755 apps/dashboard/skillfish-dashboardd      usr/local/bin/skillfish-dashboardd
put $P 0755 apps/dashboard/skillfish-remote-manager  usr/local/bin/skillfish-remote-manager
put $P 0755 apps/dashboard/skillfish-remote-ctl      usr/local/bin/skillfish-remote-ctl
# the public key of ZeroTier's archive, for who installs it from the panel
put $P 0644 system/usr/share/skillfish/zerotier.asc  usr/share/skillfish/zerotier.asc
typed $P skillfish-remote-ctl
put $P 0755 system/usr/local/bin/skillfish-dashboard-stop usr/local/bin/skillfish-dashboard-stop
put $P 0755 apps/dashboard/skillfish-hub-catalog     usr/local/bin/skillfish-hub-catalog
put $P 0644 apps/dashboard/web/index.html  usr/share/skillfish/dashboard/index.html
put $P 0644 apps/dashboard/web/app.js      usr/share/skillfish/dashboard/app.js
put $P 0644 apps/dashboard/web/theme.css   usr/share/skillfish/dashboard/theme.css
put $P 0644 apps/dashboard/web/theme.js    usr/share/skillfish/dashboard/theme.js
put $P 0644 apps/dashboard/web/icons.js    usr/share/skillfish/dashboard/icons.js
# ⚠️ telem.js FIRST of all: it contains the charts and the TELEM table that
# app.js uses. If it is missing, the dashboard stays a white screen.
put $P 0644 apps/dashboard/web/telem.js    usr/share/skillfish/dashboard/telem.js
put $P 0644 apps/dashboard/web/telemetry.html usr/share/skillfish/dashboard/telemetry.html
# i18n.js is the shared dictionary of the pages that do NOT load app.js
# (tuner, hub, aichat). If it does not travel in the package those three pages
# request it, get a 404 and stay untranslated: the fault would have gone
# unnoticed because the static text is still readable.
put $P 0644 apps/dashboard/web/i18n.js     usr/share/skillfish/dashboard/i18n.js
put $P 0644 apps/dashboard/web/aichat.html usr/share/skillfish/dashboard/aichat.html
put $P 0644 apps/dashboard/web/tuner.html  usr/share/skillfish/dashboard/tuner.html
# the Control Center sections, mirrored on the web
put $P 0644 apps/dashboard/web/games.html usr/share/skillfish/dashboard/games.html
put $P 0644 apps/dashboard/web/profiles.html usr/share/skillfish/dashboard/profiles.html
put $P 0644 apps/dashboard/web/hub.html    usr/share/skillfish/dashboard/hub.html
put $P 0644 apps/dashboard/web/hud.html    usr/share/skillfish/dashboard/hud.html
put $P 0644 apps/dashboard/web/guide.html  usr/share/skillfish/dashboard/guide.html
put $P 0644 apps/dashboard/web/snapshots.html usr/share/skillfish/dashboard/snapshots.html
# The Fan module of the Remote Manager. ⚠️ It does not redo the control: it reads
# what skillfish-fand publishes and writes through its helper. We have already
# had two controllers on the same PWM once, and it showed.
put $P 0644 apps/dashboard/web/fan.html usr/share/skillfish/dashboard/fan.html
# The favicon of the dashboard pages: the same as the website. Without this line
# the page requests it and gets a 404, which shows in the browser tab as an empty
# icon, that is as before.
put $P 0644 apps/dashboard/web/badge.png   usr/share/skillfish/dashboard/badge.png
put $P 0644 system/etc/skillfish/dashboard.json usr/share/skillfish/dashboard-default.json
put $P 0644 system/etc/systemd/system/skillfish-dashboard.service etc/systemd/system/skillfish-dashboard.service
shot $P apps/dashboard/os.skillfish.remote-manager.metainfo.xml
put $P 0644 system/usr/share/applications/os.skillfish.remote-manager.desktop usr/share/applications/os.skillfish.remote-manager.desktop
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-remote.svg usr/share/icons/hicolor/scalable/apps/skillfish-remote.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-remote.png usr/share/icons/hicolor/48x48/apps/skillfish-remote.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-remote.png usr/share/icons/hicolor/128x128/apps/skillfish-remote.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-remote.png usr/share/icons/hicolor/256x256/apps/skillfish-remote.png
opt $P 0644 system/usr/share/polkit-1/actions/os.skillfish.remote-manager.policy usr/share/polkit-1/actions/os.skillfish.remote-manager.policy
mkdir -p "$OUT/$P/DEBIAN"
# This package writes its own control by hand instead of using ctrl(), so docs()
# must be called explicitly: without it, it was the only one left without
# changelog and copyright.
docs $P
cat > "$OUT/$P/DEBIAN/control" <<EOF
Package: skillfish-dashboard
Version: $VER
Architecture: all
Maintainer: SkillFishOS <info@skillfishos.com>
Depends: python3, python3-pyqt6, python3-apt, gir1.2-appstream-1.0, appstream, curl, openssl, polkitd | policykit-1, skillfish-base (>= $VER), sysbench
Recommends: ttyd, novnc, websockify, x11vnc, ethtool, flatpak, snapd
Suggests: zerotier-one, docker.io
Section: utils
Priority: optional
Homepage: https://skillfishos.com
Description: SkillFishOS Remote Manager - web control dashboard for the BC-250
 A modular, self-hosted web dashboard (PAM login over HTTPS) to control the
 board remotely: live telemetry, software KVM (noVNC), web terminal (ttyd),
 the Tuner (CPU/GPU/compute-unit control), a full Hub app store, AI/OpenWebUI,
 logs, Wake-on-LAN and ZeroTier. Ships the always-available daemon plus the
 native Remote Manager toggle app.
EOF
# ⚠️ ttyd.service is MASKED, not just disabled.
# The Debian ttyd package brings its own enabled unit, which starts with the
# options of /etc/default/ttyd (-W -i lo -p 7681 -O login) and occupies port 7681
# WITHOUT the /terminal base path. The dashboard forwards /terminal/... without
# removing the prefix, because it expects the ttyd it starts itself with
# -b /terminal: with systemd's one in the way, the terminal answered 404.
# Disabling it is not enough: it has Restart=, and a ttyd update would bring it
# up again. With `-O login` on top, the terminal asked for user and password
# again, throwing away the dashboard single sign-on.
printf '#!/bin/sh\nset -e\nmkdir -p /etc/skillfish\n[ -f /etc/skillfish/dashboard.json ] || cp /usr/share/skillfish/dashboard-default.json /etc/skillfish/dashboard.json\nsystemctl disable ttyd.service >/dev/null 2>&1 || true\nsystemctl mask ttyd.service >/dev/null 2>&1 || true\nif [ -d /run/systemd/system ]; then\n  systemctl daemon-reload || true\n  systemctl stop ttyd.service 2>/dev/null || true\n  systemctl try-restart skillfish-dashboard.service 2>/dev/null || true\nfi\nupdate-desktop-database -q 2>/dev/null || true\nexit 0\n' > "$OUT/$P/DEBIAN/postinst"
printf '#!/bin/sh\nset -e\nif [ "$1" = remove ] || [ "$1" = purge ]; then systemctl disable --now skillfish-dashboard.service 2>/dev/null || true; fi\nexit 0\n' > "$OUT/$P/DEBIAN/prerm"
chmod 0755 "$OUT/$P/DEBIAN/postinst" "$OUT/$P/DEBIAN/prerm"

P=skillfish-primo-avvio
# The window that asks what to install, and what is needed to install it.
#
# ⚠️ THE WINDOW INSTALLS NOTHING. It passes the choices to the helper through
# pkexec, and the helper starts the service. A program the user can close must
# never be the one that decides whether the system finishes preparing itself.
put $P 0755 apps/first-boot/skillfish-primo-avvio usr/local/bin/skillfish-primo-avvio
put $P 0755 system/usr/local/bin/skillfish-primo-avvio-helper usr/local/bin/skillfish-primo-avvio-helper
# the window before the installer: keep what is on the computer, or start from scratch
put $P 0755 apps/first-boot/skillfish-install usr/local/bin/skillfish-install
put $P 0644 apps/first-boot/os.skillfish.move.policy usr/share/polkit-1/actions/os.skillfish.move.policy
put $P 0644 system/usr/share/applications/skillfish-install.desktop usr/share/applications/skillfish-install.desktop
put $P 0755 system/usr/local/bin/skillfish-install-flatpaks usr/local/bin/skillfish-install-flatpaks
put $P 0755 system/usr/local/bin/skillfish-giochi-cartella usr/local/bin/skillfish-giochi-cartella
# ⚠️ The list is in a file, not in the code: changing what we offer must not mean
# touching an application. And every id must be checked on Flathub before putting
# it in: org.ryujinx.Ryujinx no longer exists since that project closed, and the
# install failed silently.
put $P 0644 system/usr/share/skillfish/primo-avvio-catalogo.json usr/share/skillfish/primo-avvio-catalogo.json
put $P 0644 apps/first-boot/os.skillfish.primo-avvio.policy usr/share/polkit-1/actions/os.skillfish.primo-avvio.policy
put $P 0644 system/etc/systemd/system/skillfish-firstboot-flatpaks.service etc/systemd/system/skillfish-firstboot-flatpaks.service
put $P 0644 system/etc/skel/.config/autostart/skillfish-primo-avvio.desktop etc/skel/.config/autostart/skillfish-primo-avvio.desktop
ctrl $P "flatpak, curl, polkitd | policykit-1, python3-pyqt6, skillfish-base (>= $VER)" \
  "SkillFishOS first boot - choose what to install" \
  "Asks which applications to install on a freshly installed system, then shows
them being downloaded with a bar each. Nothing is preinstalled and nothing is
decided for you: the browser included."
cat > "$OUT/$P/DEBIAN/postinst" <<'POSTPA'
#!/bin/sh
set -e
# outside the guard: the ISO chroot has no /run/systemd/system (issue #98)
sf_enable skillfish-firstboot-flatpaks.service
if [ -d /run/systemd/system ]; then
  systemctl daemon-reload || true
fi
# our old variable, which took their look away from the GNOME programs
if grep -qx 'GTK_THEME=Adwaita-dark' /var/lib/flatpak/overrides/global 2>/dev/null; then
  /usr/local/bin/skillfish-giochi-cartella look || true
fi
exit 0
POSTPA
chmod 0755 "$OUT/$P/DEBIAN/postinst"

P=skillfish-boot
# How the machine presents itself and boots: the boot menu theme and the
# configuration fragment.
#
# ⚠️ There is NO GRUB inside. The one we use is Debian's binary signed by their
# CA (same md5 as grubx64.efi.signed), and it already has LUKS inside:
# cryptodisk, luks, luks2 (argon2 from 2.14 on, so not in Debian 13). Building our own
# would mean losing that
# signature and having to sign it with our MOK.
putdir $P theme/grub/skillfish boot/grub/themes/skillfish
put $P 0644 system/etc/default/grub.d/80-skillfish-boot.cfg etc/default/grub.d/80-skillfish-boot.cfg
# the kernel to start once, noted where GRUB can tear the note off
put $P 0755 system/etc/grub.d/01_skillfish_once etc/grub.d/01_skillfish_once
put $P 0755 system/usr/local/bin/skillfish-sessione-x11 usr/local/bin/skillfish-sessione-x11
# ⚠️ Cleaning up the command line. The fragment above ADDS the board parameters
# only on a BC-250, which is right, but does not remove those that the published
# images already wrote into /etc/default/grub by cloning it from a board. Tried
# on 17/09/2026: on a Generic install the fragment alone left the line identical.
# On a BC-250 it takes out, once, the 6 GiB those images gave to the GPU.
put $P 0755 system/usr/local/bin/skillfish-clean-cmdline usr/local/bin/skillfish-clean-cmdline
# ⚠️ shim-signed AND grub-efi-amd64-signed ARE THE PART THAT COUNTS.
# The image chroot only had grub-efi-amd64-unsigned: we signed the kernels and
# did not ship the chain that verifies them, so on a board with stock BIOS and
# Secure Boot on the install did not boot.
ctrl $P "grub2-common, grub-efi-amd64-signed, shim-signed, mokutil" \
  "SkillFishOS boot look and kernel command line" \
  "The GRUB theme, the boot-time kernel parameters for the BC-250 and the
signed shim chain, so an installed system boots with Secure Boot on."
cat > "$OUT/$P/DEBIAN/postinst" <<'POSTBOOT'
#!/bin/sh
set -e
# ⚠️ Only on a live system. Inside a chroot update-grub cannot find the disk and
# would write a menu pointing to nothing, and skillfish-acpi-pstates has no real
# /boot to work on.
if [ -d /run/systemd/system ]; then
  # The ACPI frequency table: "auto" puts it on a BC-250 and REMOVES it
  # elsewhere, which is the case that really matters (on a Generic the table
  # would declare the frequencies of another CPU).
  if command -v skillfish-acpi-pstates >/dev/null 2>&1; then
    skillfish-acpi-pstates auto >/dev/null 2>&1 || true
  fi
  # ⚠️ BEFORE update-grub, not after: this way the menu is regenerated only once,
  # from the already cleaned file.
  if [ -x /usr/local/bin/skillfish-clean-cmdline ]; then
    /usr/local/bin/skillfish-clean-cmdline || true
  fi
  if command -v update-grub >/dev/null 2>&1; then
    update-grub >/dev/null 2>&1 || true
  fi
  # ⚠️ THE SPARE GRUB. Many BC-250 boards start from \EFI\BOOT\BOOTX64.EFI, because the
  # firmware forgets the other entries. The installer writes it once, and an update of
  # GRUB renews the modules in /boot/grub but not that copy, unless it is told to: an
  # old core with new modules stops at "grub rescue>". Only where that file is a GRUB
  # already: on a PC with Windows it may be the one of Windows. And only where nobody
  # else has a folder of its own there: with a second Linux it may be the one of that.
  _altri=$(ls /boot/efi/EFI 2>/dev/null | grep -vicx 'BOOT' || true)
  if { [ "$_altri" = 1 ] || /usr/local/bin/skillfish-is-bc250 2>/dev/null; } &&
     grep -qsa 'grub' /boot/efi/EFI/BOOT/BOOTX64.EFI && command -v debconf-set-selections >/dev/null 2>&1; then
    echo "grub-efi-amd64 grub2/force_efi_extra_removable boolean true" |
      timeout 20 debconf-set-selections >/dev/null 2>&1 || true
  fi
  # The session offered at first login: Plasma on X11, not Wayland.
  [ -x /usr/local/bin/skillfish-sessione-x11 ] && /usr/local/bin/skillfish-sessione-x11 || true
fi
exit 0
POSTBOOT
chmod 0755 "$OUT/$P/DEBIAN/postinst"

P=skillfish-theme
# The AppStream page: without it the description exists only in English,
# because apt keeps it in control and there is only one language there.
shot $P apps/theme/os.skillfish.theme.metainfo.xml
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-theme.svg usr/share/icons/hicolor/scalable/apps/skillfish-theme.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-theme.png usr/share/icons/hicolor/48x48/apps/skillfish-theme.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-theme.png usr/share/icons/hicolor/128x128/apps/skillfish-theme.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-theme.png usr/share/icons/hicolor/256x256/apps/skillfish-theme.png
# The installer icon. The .desktop is written by an ISO hook, but the image must
# come from a package, otherwise it lives only inside the image and a fix does not
# reach those who have already installed.
for m in 48x48 128x128 256x256; do
  put $P 0644 "system/usr/share/icons/hicolor/$m/apps/skillfish-installer.png" \
      "usr/share/icons/hicolor/$m/apps/skillfish-installer.png"
done
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-installer.svg usr/share/icons/hicolor/scalable/apps/skillfish-installer.svg
# The steampunk look used to be baked into the ISO filesystem only (no package
# owned it), so a fix could not reach installed systems through apt. It ships
# as a package now — same paths, so it simply takes ownership of the files.
putdir $P theme/icons/SkillFishSteampunk              usr/share/icons/SkillFishSteampunk
# Nine emulator icons are looked up under two names that differ only in case
# (Cemu and cemu, Xenia and xenia, ...): the launchers EmuDeck and ES-DE write
# at runtime use the capitalised one. The repository keeps only the lowercase
# file, because two paths that differ only in case break a checkout on Windows
# and macOS. The capitalised copy is made here, so the package is unchanged.
EMU_ICON_ALIASES="Cemu DuckStation ES-DE Model2 PCSX2 RPCS3 shadPS4 Vita3K Xenia"
for n in $EMU_ICON_ALIASES; do
  lc=$(printf '%s' "$n" | tr '[:upper:]' '[:lower:]')
  put $P 0644 "theme/icons/SkillFishSteampunk/scalable/apps/$lc.svg" \
      "usr/share/icons/SkillFishSteampunk/scalable/apps/$n.svg"
done
# ⚠️ The repair of the menu button, for those who UPDATE.
# The panel configuration is in the user's home and a package does not touch
# homes: /etc/skel only applies to newcomers. Without this, updating the theme
# means handing everyone a menu with the wrong icon, and no way for them to
# understand why.
put $P 0755 system/usr/local/bin/skillfish-menu-icon-fix usr/local/bin/skillfish-menu-icon-fix
putdir $P theme/cursors/SkillFish-Steampunk-Cursors   usr/share/icons/SkillFish-Steampunk-Cursors
putdir $P theme/plasma-theme/SkillFishSteampunk       usr/share/plasma/desktoptheme/SkillFishSteampunk
putdir $P theme/look-and-feel/org.skillfish.steampunk usr/share/plasma/look-and-feel/org.skillfish.steampunk
putdir $P theme/Kvantum/SkillFishSteampunk            usr/share/Kvantum/SkillFishSteampunk
put $P 0644 theme/color-scheme/SkillFishSteampunk.colors usr/share/color-schemes/SkillFishSteampunk.colors
# SkillFish Abyss: the dark theme, chosen by the user in System Settings. It is
# next to the brass one, which stays the default. The icons are drawn by
# theme/abyss/make-icons.py, which is not shipped.
putdir $P theme/icons/SkillFishAbyss                  usr/share/icons/SkillFishAbyss
putdir $P theme/look-and-feel/org.skillfish.abyss     usr/share/plasma/look-and-feel/org.skillfish.abyss
putdir $P theme/wallpapers-abyss/SkillFishAbyss       usr/share/wallpapers/SkillFishAbyss
put $P 0644 theme/color-scheme/SkillFishAbyss.colors  usr/share/color-schemes/SkillFishAbyss.colors
# Three more, all made by theme/make-theme.py from the palettes of our windows.
for look in Coral Medusa Pearl; do
  putdir $P theme/icons/SkillFish$look                    usr/share/icons/SkillFish$look
  putdir $P theme/look-and-feel/org.skillfish.${look,,}   usr/share/plasma/look-and-feel/org.skillfish.${look,,}
  putdir $P theme/wallpapers-looks/SkillFish$look         usr/share/wallpapers/SkillFish$look
  put $P 0644 theme/color-scheme/SkillFish$look.colors    usr/share/color-schemes/SkillFish$look.colors
done
put $P 0644 system/etc/xdg/plasma-workspace/env/skillfish-qt-style.sh etc/xdg/plasma-workspace/env/skillfish-qt-style.sh
# A home written by the Plasma of sid, on Debian 13: without this the desktop is lost.
put $P 0755 system/usr/local/bin/skillfish-plasma-settings usr/local/bin/skillfish-plasma-settings
put $P 0644 system/etc/xdg/plasma-workspace/env/skillfish-plasma-settings.sh etc/xdg/plasma-workspace/env/skillfish-plasma-settings.sh
# What Plasma does not change with the theme (wallpaper, lock screen, HUD, terminal, GTK).
put $P 0755 system/usr/local/bin/skillfish-theme usr/local/bin/skillfish-theme
put $P 0644 system/etc/xdg/autostart/skillfish-theme-sync.desktop etc/xdg/autostart/skillfish-theme-sync.desktop
# The wallpaper as a real wallpaper PACKAGE, not as a loose PNG.
# Plasma, in the look-and-feel Image= key, expects a folder with metadata.json
# and contents/images/: faced with a single file it cannot resolve it and falls
# back to the default wallpaper. That is why nobody saw our wallpaper, neither in
# the live nor after installing. The path is declared in
# theme/look-and-feel/org.skillfish.steampunk/contents/defaults.
#
# These lines used to be further down, among the checks: they ran after dpkg-deb
# and the files never made it into the package.
put $P 0644 system/usr/share/wallpapers/SkillFishOS/metadata.json \
    usr/share/wallpapers/SkillFishOS/metadata.json
put $P 0644 system/usr/share/wallpapers/SkillFishOS/contents/images/3840x2160.png \
    usr/share/wallpapers/SkillFishOS/contents/images/3840x2160.png
# The preconfigured desktop every new user inherits. It was an orphan file on the
# board's disk, like the wallpaper: no package owned it, so a fix could not reach
# those who had already installed.
#
# Its Image= key wins over the look-and-feel one, and that is why the wallpaper
# package alone was not enough: it still pointed to the raw PNG and Plasma, faced
# with a single file, falls back to its default wallpaper.
put $P 0644 system/etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc     etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc
# The KDE welcome window: we turn it off for the live and for the user created by
# the installer. Plasma opens it by itself on a new profile, there is no autostart
# to remove.
put $P 0644 system/etc/skel/.config/plasma-welcomerc                      etc/skel/.config/plasma-welcomerc
# The wallpaper must be SET, not just declared: Plasma rewrites appletsrc at
# first login and throws away our line. This applies it afterwards.
put $P 0755 system/usr/local/bin/skillfish-first-login-wallpaper usr/local/bin/skillfish-first-login-wallpaper
# The login screen theme belonged to NO package: it lived only in the ISO
# filesystem, so a fix could not reach through apt those who had already
# installed. And there was one to make: the texts were hardcoded in Italian
# ("Accedi") even in Polish and Ukrainian: the very first thing you see of the
# system, in the wrong language.
putdir $P system/usr/share/sddm/themes/skillfish-brass usr/share/sddm/themes/skillfish-brass
# It wears the theme of the last user: SDDM asks for it right before it starts.
put $P 0755 system/usr/local/bin/skillfish-login-theme usr/local/bin/skillfish-login-theme
put $P 0644 system/usr/lib/systemd/system/sddm.service.d/skillfish.conf usr/lib/systemd/system/sddm.service.d/skillfish.conf
put $P 0644 system/etc/skel/.config/autostart/skillfish-wallpaper.desktop etc/skel/.config/autostart/skillfish-wallpaper.desktop

# ⚠️ THE INSTALLED THEME IS NOT THE APPLIED THEME.
# Up to 26.09.6 /etc/skel only had the panel and the wallpaper: a new user opened
# the session with Breeze on and our wallpaper behind. It shows clearly in the
# live, and it is exactly what the person installing gets. These are the files
# plasma-apply-lookandfeel writes when the theme is applied by hand; placed here,
# the session finds them ready at first login.
for f in plasmarc kcminputrc ksplashrc ksmserverrc kwalletrc mimeapps.list \
         plasmashellrc Kvantum/kvantum.kvconfig \
         gtk-3.0/settings.ini gtk-3.0/gtk.css \
         gtk-4.0/settings.ini gtk-4.0/gtk.css \
         environment.d/20-theme.conf environment.d/30-cursor.conf \
         kdedefaults/package kdedefaults/kdeglobals kdedefaults/plasmarc \
         kdedefaults/kcminputrc kdedefaults/ksplashrc kdedefaults/kwinrc; do
  put $P 0644 "system/etc/skel/.config/$f" "etc/skel/.config/$f"
done
# The colours of Konsole, one profile for each theme: the terminal is the only window
# that stays open for hours, and with the default colors it clashes with everything
# else. skillfish-theme changes the profile, a home starts from the brass one.
putdir $P theme/konsole usr/share/konsole
put $P 0644 system/etc/skel/.config/konsolerc etc/skel/.config/konsolerc

# ⚠️ /etc/xdg ALSO APPLIES TO THOSE WHO ALREADY HAVE A HOME.
# /etc/skel only serves users created after the package is installed: whoever
# already has a profile never sees it. This line is instead read by KDE for
# everyone, as a starting value.
put $P 0644 system/etc/xdg/kdeglobals etc/xdg/kdeglobals

# The icons that on the .40 belonged to no package. They were in the ISOs only
# because eggs photocopied the board.
for i in 128x128/apps/skillfishos.png 256x256/apps/skillfishos.png \
         512x512/apps/skillfishos.png scalable/apps/skillfishos.svg \
         32x32/apps/skillfish-ai.png 64x64/apps/skillfish-ai.png \
         32x32/apps/skillfish-tuner.png 64x64/apps/skillfish-tuner.png \
         256x256/apps/emudeck.png; do
  put $P 0644 "system/usr/share/icons/hicolor/$i" "usr/share/icons/hicolor/$i"
done

# The COLORS go inside kdeglobals, the scheme name is not enough: KDE reads the
# tints from there, and the .colors file only serves the settings page to let you
# pick it. Generated from the same .colors we ship, so the values are written in
# one place only.
install -d "$OUT/$P/etc/skel/.config"
{
  cat theme/color-scheme/SkillFishSteampunk.colors
  printf '\n[General]\nAccentColor=216,168,73\n\n[Icons]\nTheme=SkillFishSteampunk\n\n[KDE]\nwidgetStyle=kvantum\nLookAndFeel=org.skillfish.steampunk\ncontrast=7\nframeContrast=0.2\n'
} > "$OUT/$P/etc/skel/.config/kdeglobals"
chmod 0644 "$OUT/$P/etc/skel/.config/kdeglobals"

# ⚠️ THE BOOT THEME BELONGED TO NO PACKAGE.
# On both boards /usr/share/plymouth/themes/skillfish-brass has existed since
# June, but `dpkg -S` on that folder gives no answer: someone (me) put it there by
# hand. Outside those two boards it did not exist, so whoever installed booted to
# systemd's wall of text. Now it travels in the package.
putdir $P system/usr/share/plymouth/themes/skillfish-brass usr/share/plymouth/themes/skillfish-brass
# The user avatar and the lock screen wallpaper.
# ⚠️ KDE reads .face.icon (KUser::faceIconPath), accountsservice reads .face:
# they are two different paths for the same image and it is best to cover both,
# because which one is used depends on who draws the screen.
# ⚠️ And kscreenlockerrc is NOT the same file as the desktop wallpaper: without
# its [Greeter][Wallpaper] section the lock screen shows Debian's default
# wallpaper, as happened on the test install of 13/09/2026.
put $P 0644 system/usr/share/skillfish/avatar-fish.png usr/share/skillfish/avatar-fish.png
# ⚠️ /etc/skel/.face and .face.icon are NOT shipped: they belong to desktop-base,
# and dpkg refuses the upgrade with "trying to overwrite ... which is also in
# package desktop-base" leaving half the system unpacked and unconfigured (it
# really happened with 26.09.12). skillfish-first-login-wallpaper sets the avatar
# at first login, copying it from /usr/share/skillfish.
put $P 0644 system/etc/skel/.config/kscreenlockerrc    etc/skel/.config/kscreenlockerrc

for a in theme/avatars/steampunk-*.png; do
  put $P 0644 "$a" "usr/share/plasma/avatars/$(basename "$a")"
done
ctrl $P "hicolor-icon-theme, plymouth, plymouth-label" "SkillFishOS themes - Steampunk (default), Abyss, Coral, Medusa and Pearl: icons, cursors, Plasma theme and colours" \
  "Icons, cursors, Plasma theme, colours and panel layout. Also puts the menu
button back if an update changed it."
# Do NOT generate an icon-theme.cache for our themes: REMOVE it.
#
# There used to be `gtk-update-icon-cache -f` on the theme here, with `|| rm -f`
# as a fallback. The intent was "build the cache, and if you cannot, remove the
# old one". But the command SUCCEEDS, and Qt cannot use the cache it produces:
# result, all the panel launchers become blank sheets. It really happened on
# 11/08/2026 on the board, and would have happened again on EVERY machine at
# every package update.
#
# Without a cache Qt reads the theme folders directly, which always works.
# The hicolor cache must be updated instead, and ctrl() already does it.
cat > "$OUT/$P/DEBIAN/postinst" <<'POSTTHEME'
#!/bin/sh
set -e
for t in SkillFishSteampunk SkillFish-Steampunk-Cursors; do
  rm -f "/usr/share/icons/$t/icon-theme.cache" 2>/dev/null || true
done
[ -x /usr/local/bin/skillfish-menu-icon-fix ] && /usr/local/bin/skillfish-menu-icon-fix || true

# The boot theme. plymouth-set-default-theme only changes the link: the theme
# really enters the initramfs when it is regenerated.
#
# ⚠️ Regeneration happens ONLY on a live system. Inside the live-build chroot
# /run/systemd/system does not exist, and there the hook that builds the
# initramfs after us already takes care of it: doing it here would mean
# generating it twice, the second time against the wrong kernel.
if [ -x /usr/sbin/plymouth-set-default-theme ] || command -v plymouth-set-default-theme >/dev/null 2>&1; then
  # On an update a boot theme that is not ours was chosen by the user: it stays,
  # and there is nothing to rebuild.
  now=$(plymouth-set-default-theme 2>/dev/null || true)
  ours=1
  if [ -n "${2:-}" ]; then
    case "$now" in ""|skillfish*) ;; *) ours=0 ;; esac
  fi
  if [ "$ours" = 1 ]; then
    plymouth-set-default-theme skillfish-brass >/dev/null 2>&1 || true
  fi
  if [ "$ours" = 1 ] && [ -d /run/systemd/system ]; then
    if command -v update-initramfs >/dev/null 2>&1; then
      update-initramfs -u >/dev/null 2>&1 || true
    elif command -v dracut >/dev/null 2>&1; then
      dracut --force >/dev/null 2>&1 || true
    fi
  fi
fi
exit 0
POSTTHEME
chmod 0755 "$OUT/$P/DEBIAN/postinst"
cat > "$OUT/$P/DEBIAN/prerm" <<'PRERMTHEME'
#!/bin/sh
# the colours of the login screen, written at every start: dpkg knows nothing of them
set -e
f=/usr/share/sddm/themes/skillfish-brass/theme.conf.user
if [ "$1" = remove ] && head -n1 "$f" 2>/dev/null | grep -q skillfish-login-theme; then rm -f "$f"; fi
exit 0
PRERMTHEME
chmod 0755 "$OUT/$P/DEBIAN/prerm"


# ⚠️ COMPILING IS NOT STARTING. The AI panel of 26.08.37 compiled and did not
# open: a constant called L() twenty lines before L() existed, that is a runtime
# error that py_compile and text checks do not see.
#
# Here the module body is really EXECUTED (imports, constants, classes) with a
# name other than __main__, so main() does not run: no windows, no passwords, no
# daemons. It only answers the question "does it open?".
#
# ⚠️⚠️ AND THIS IS NOT ENOUGH. DO NOT MISTAKE THIS CHECK FOR A TEST.
# On 22/08/2026 this step was green while the Hub, already in users' hands, showed
# NO installed flatpak (ever, on any machine) and died of SIGSEGV at the first
# filter change. Neither shows by executing the module body: they live behind a
# click.
#
# Before publishing an application, open it on the BC-250 and touch EVERY tab,
# EVERY filter, EVERY dropdown, EVERY button, looking at the result with a
# screenshot. The empty case too. And check coredumpctl afterwards, because a
# native crash prints nothing in Python.
avvia() { # avvia <sorgente-python>
  # On a real machine the shared modules (hud_dati, aiuto, i18n) are in
  # /usr/share/skillfish, put there by skillfish-base. Here that package is not
  # installed: point to the same folder inside the source, otherwise the check
  # fails the app for a file that was never there in CI.
  if QT_QPA_PLATFORM=offscreen \
     PYTHONPATH="$PWD/system/usr/share/skillfish:${PYTHONPATH:-}" \
     python3 - "$1" <<'PYAVVIO' >/tmp/avvio.$$ 2>&1
import runpy, sys
runpy.run_path(sys.argv[1], run_name="prova_di_avvio")
PYAVVIO
  then
    echo "OK  starts: $1"
  else
    echo "FAIL does not start: $1"
    sed 's/^/     /' /tmp/avvio.$$ | tail -12
    rm -f /tmp/avvio.$$
    exit 1
  fi
  rm -f /tmp/avvio.$$
}

echo "== building =="
P=skillfish-iso-mount
# The AppStream page: without it the description exists only in English,
# because apt keeps it in control and there is only one language there.
shot $P apps/iso-mount/os.skillfish.iso-mount.metainfo.xml
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-iso-mount.svg usr/share/icons/hicolor/scalable/apps/skillfish-iso-mount.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-iso-mount.png usr/share/icons/hicolor/48x48/apps/skillfish-iso-mount.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-iso-mount.png usr/share/icons/hicolor/128x128/apps/skillfish-iso-mount.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-iso-mount.png usr/share/icons/hicolor/256x256/apps/skillfish-iso-mount.png
# It had been left in the old apps/build-debs.sh, which takes files from the
# board's disk: outside the automatic chain, so stuck at 26.06 while everything
# else moved on, and a fix here would never have reached anyone.
put $P 0755 system/usr/local/bin/skillfish-iso-mount usr/local/bin/skillfish-iso-mount
put $P 0644 system/usr/share/kio/servicemenus/skillfish-iso.desktop usr/share/kio/servicemenus/skillfish-iso.desktop
put $P 0644 system/etc/polkit-1/rules.d/49-skillfish-udisks.rules etc/polkit-1/rules.d/49-skillfish-udisks.rules
ctrl $P "udisks2, polkitd | policykit-1" "SkillFishOS native ISO mounting for KDE" \
  "Mounts an ISO from the file manager and releases it from the same menu,
through udisks. No terminal, no root."
P=skillfish-snapshots
# «SkillFishOS Snapshot»: snapshots in a window, without a terminal and without
# filesystem vocabulary. It answers three questions and that is all: which
# snapshots do I have, make me one now, take me back there.
# ⚠️ Btrfs Assistant is NO LONGER installed: removed on 20/08/2026, because this
# application does not rely on it anywhere and two doors to the same thing are
# one more choice to explain to the user.
#
# Three files and not one because /.snapshots is readable only by root: even just
# to SHOW the list you must go through pkexec, and polkit binds authorization to
# the program path. Separating reading from changing lets the list be given
# without a password and the password be asked to delete or restore.
# If they were a single program, either the password is asked every time the
# window opens, or it is never asked, not even to delete.
put $P 0755 apps/control-center/launchers/skillfish-snapshots usr/local/bin/skillfish-snapshots
put $P 0755 apps/snapshots/skillfish-snapshots-read   usr/local/bin/skillfish-snapshots-read
put $P 0755 apps/snapshots/skillfish-snapshots-helper usr/local/bin/skillfish-snapshots-helper
# Scheduled maintenance: both the reading program (for the status) and the helper
# (to set it) call it, so a third polkit authorization is not needed.
put $P 0755 apps/snapshots/skillfish-btrfs-manutenzione usr/local/bin/skillfish-btrfs-manutenzione
put $P 0644 system/usr/share/polkit-1/actions/os.skillfish.snapshots.policy usr/share/polkit-1/actions/os.skillfish.snapshots.policy
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-snapshots.svg usr/share/icons/hicolor/scalable/apps/skillfish-snapshots.svg
# The icon: the theme already carries it inside skillfish-theme (the whole tree),
# but it is also needed in hicolor, for those who change theme and for the window
# itself.
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-snapshots.png usr/share/icons/hicolor/48x48/apps/skillfish-snapshots.png
put $P 0644 system/usr/share/icons/hicolor/64x64/apps/skillfish-snapshots.png usr/share/icons/hicolor/64x64/apps/skillfish-snapshots.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-snapshots.png usr/share/icons/hicolor/128x128/apps/skillfish-snapshots.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-snapshots.png usr/share/icons/hicolor/256x256/apps/skillfish-snapshots.png
put $P 0644 system/usr/share/icons/hicolor/512x512/apps/skillfish-snapshots.png usr/share/icons/hicolor/512x512/apps/skillfish-snapshots.png
ctrl $P "python3-pyqt6, snapper, btrfs-progs, btrfsmaintenance, polkitd | policykit-1, skillfish-base, skillfish-control-center" "SkillFishOS Snapshots - system snapshots and scheduled btrfs maintenance" \
  "Snapshots before and after every apt operation, restored in seconds because
btrfs swaps the subvolume. The second tab keeps btrfs in shape on a schedule."


P=skillfish-menu
# The AppStream page: without it the description exists only in English,
# because apt keeps it in control and there is only one language there.
shot $P apps/menu/os.skillfish.menu.metainfo.xml
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-menu.svg usr/share/icons/hicolor/scalable/apps/skillfish-menu.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-menu.png usr/share/icons/hicolor/48x48/apps/skillfish-menu.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-menu.png usr/share/icons/hicolor/128x128/apps/skillfish-menu.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-menu.png usr/share/icons/hicolor/256x256/apps/skillfish-menu.png
# This one was in NO script: it existed only as a .deb built by hand who knows
# when. It defines the "SkillFishOS" category in the application menu: the two
# .menu files (one for the XDG menu, one for Plasma's) and the category entry
# with name and description.
put $P 0644 system/etc/xdg/menus/applications-merged/skillfishos.menu etc/xdg/menus/applications-merged/skillfishos.menu
put $P 0644 system/etc/xdg/menus/plasma-applications-merged/skillfishos.menu etc/xdg/menus/plasma-applications-merged/skillfishos.menu
put $P 0644 system/usr/share/desktop-directories/skillfishos.directory usr/share/desktop-directories/skillfishos.directory

ctrl $P "" "SkillFishOS application menu group" \
  "One group in the application menu holding the SkillFishOS tools, instead of
leaving them among the system entries."

P=skillfish-emulators
# The AppStream page: without it the description exists only in English,
# because apt keeps it in control and there is only one language there.
shot $P apps/emulators/os.skillfish.emulators.metainfo.xml
# The emulators CANNOT travel in the ISO: EmuDeck installs everything in the
# user's home (flatpak --user and AppImage in ~/Applications), and the ISO
# replicates /etc/skel, not the home of whoever built the system. So they must be
# reinstalled on every machine, and two entries are needed in the GAMES menu,
# which is exactly where people look for them and found nothing.
# Two entries and not one because they do different things: EmuDeck also
# configures ROM folders, BIOS and controllers but was made for Steam Deck; the
# other just takes individual emulators from Flathub.
put $P 0755 scripts/install-emudeck.sh    usr/local/share/skillfish/install-emudeck.sh
put $P 0755 scripts/install-emulators.sh  usr/local/share/skillfish/install-emulators.sh
put $P 0644 system/usr/share/applications/os.skillfish.emudeck.desktop   usr/share/applications/os.skillfish.emudeck.desktop
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-emudeck.svg usr/share/icons/hicolor/scalable/apps/skillfish-emudeck.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-emudeck.png usr/share/icons/hicolor/48x48/apps/skillfish-emudeck.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-emudeck.png usr/share/icons/hicolor/128x128/apps/skillfish-emudeck.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-emudeck.png usr/share/icons/hicolor/256x256/apps/skillfish-emudeck.png
put $P 0644 system/usr/share/applications/os.skillfish.emulators.desktop usr/share/applications/os.skillfish.emulators.desktop
put $P 0644 system/usr/share/icons/hicolor/scalable/apps/skillfish-emulators.svg usr/share/icons/hicolor/scalable/apps/skillfish-emulators.svg
put $P 0644 system/usr/share/icons/hicolor/48x48/apps/skillfish-emulators.png usr/share/icons/hicolor/48x48/apps/skillfish-emulators.png
put $P 0644 system/usr/share/icons/hicolor/128x128/apps/skillfish-emulators.png usr/share/icons/hicolor/128x128/apps/skillfish-emulators.png
put $P 0644 system/usr/share/icons/hicolor/256x256/apps/skillfish-emulators.png usr/share/icons/hicolor/256x256/apps/skillfish-emulators.png
ctrl $P "flatpak, curl" "SkillFishOS Emulators - install emulators after the installation" \
  "Installs console emulators after the system is in place: the whole EmuDeck set
or one at a time. Upstream installers, nothing repackaged."

P=skillfish-desktop-guard
# Issue #87, 21/09/2026: during a Qt6/KF6 transition in sid, Discover
# (PackageKit) offered an "update" that removed 170 packages, Plasma, KWin,
# Dolphin and Konsole among them, and a user pressed Proceed. apt on the same
# machine only keeps those packages back; PackageKit's resolver removes them.
# This package has no files. It depends on the desktop and is Protected: apt
# refuses to remove it without --allow-remove-essential, and PackageKit stops
# with "unmet dependencies" instead of offering the removal. Verified on the x64
# test VM: apt full-upgrade identical with and without it, PackageKit no longer
# lists a single desktop package for removal.
# ⚠️ Only packages every install has: the ISO list has kwin-x11 and pulls
# kwin-wayland through kde-plasma-desktop, hence the alternative.
ctrl $P "plasma-desktop, plasma-workspace, kwin-wayland | kwin-x11, sddm, systemsettings, konsole, dolphin" "SkillFishOS desktop guard - keeps updates from removing KDE Plasma" \
  "Holds the KDE Plasma desktop in place. When Debian is in the middle of
rebuilding Qt and KDE, a graphical updater can offer to remove the whole desktop
to finish an update. With this package installed that update is refused, and
the desktop stays until the new packages are all there.
To remove KDE on purpose, remove this package first with
apt remove --allow-remove-essential skillfish-desktop-guard."
sed -i 's/^Priority: optional$/Priority: important\nProtected: yes/' "$OUT/$P/DEBIAN/control"
# nothing to refresh: no desktop files, icons or metainfo in here
rm -f "$OUT/$P/DEBIAN/postinst"

P=skillfish-smu-oc
# The CPU clock/undervolt backend for the BC-250 (bc250-collective/bc250_smu_oc,
# MIT) in /opt/bc250_smu_oc, where the Control Center, the Remote Manager,
# bc250-smu-oc.service and the thermal guard all look for it (issue #96). The ISO
# used to pipx-install it into /opt/pipx, best effort, so on a normal install
# Tuner > CPU > Apply answered that bc250_apply.py was missing.
for f in bc250_apply.py bc250_detect.py bc250_limits.py stress_helper.py; do
  put $P 0644 system/opt/bc250_smu_oc/$f opt/bc250_smu_oc/$f
done
chmod 0755 "$OUT/$P/opt/bc250_smu_oc/bc250_detect.py"
for f in vendor/bc250_smu_oc/bc250_smu/*.py; do
  put $P 0644 "$f" "opt/bc250_smu_oc/bc250_smu/$(basename "$f")"
done
put $P 0644 vendor/bc250_smu_oc/LICENSE opt/bc250_smu_oc/LICENSE
put $P 0644 vendor/bc250_smu_oc/UPSTREAM.md opt/bc250_smu_oc/UPSTREAM.md
# ⚠️ The unit is ours, with ExecCondition=skillfish-is-bc250: upstream's
# `bc250_apply.py --install` writes one without it. It is NOT enabled here:
# "Save at boot" in the Tuner enables it, after writing /etc/bc250-smu-oc.conf.
# ⚠️ And that conf file is not shipped: the one in system/etc is a dev board's
# overclock (3900 MHz, -24). The Control Center writes it with the user's values.
put $P 0644 system/etc/systemd/system/bc250-smu-oc.service etc/systemd/system/bc250-smu-oc.service
ctrl $P "python3" "SkillFishOS SMU backend - CPU clock and undervolt for the BC-250" \
  "bc250_smu_oc by bc250-collective (MIT), the tool that sets the BC-250's CPU
clock, voltage offset and thermal limit through the SMU. The Tuner's CPU panel,
the Remote Manager and the thermal guard use it. On any other machine it stays
installed and does nothing: its boot service checks for a BC-250 first."
printf '#!/bin/sh\nset -e\nif [ -d /run/systemd/system ]; then systemctl daemon-reload || true; fi\nexit 0\n' > "$OUT/$P/DEBIAN/postinst"
chmod 0755 "$OUT/$P/DEBIAN/postinst"

# ⚠️ EVERY NEW PACKAGE MUST BE ADDED HERE, or it sits in $OUT and never becomes a
# .deb. It happens without a sound: the files are there, the control is there,
# and in the end only the archive is missing.
for P in skillfish-primo-avvio skillfish-boot skillfish-control-center skillfish-audio-dolby skillfish-tuner skillfish-fan skillfish-hub skillfish-monitor skillfish-kernel-manager skillfish-ai-panel skillfish-base skillfish-console skillfish-dashboard skillfish-theme skillfish-emulators skillfish-iso-mount skillfish-snapshots skillfish-menu skillfish-scx skillfish-gddr6 skillfish-desktop-guard skillfish-smu-oc skillfishos-archive-keyring; do
  find "$OUT/$P" -name '__pycache__' -type d -exec rm -rf {} + 2>/dev/null || true
  # .sources is the work list used to generate the changelog: it is in the package
  # root, so it would end up inside the .deb as a stray file.
  rm -f "$OUT/$P/.sources"
  # settings changed by hand and units turned off by hand survive an update
  bash scripts/deb-snippets/apply.sh "$P" "$OUT/$P"
  dpkg-deb --root-owner-group --build "$OUT/$P" "$OUT/out/${P}_${VER}_all.deb" >/dev/null
done
ls -l "$OUT/out"

echo "== does every package have a changelog and a copyright? =="
# Debian Policy makes them mandatory, and until today they were NOT there: our
# .debs did not even have /usr/share/doc/<pkg>/. Here we check they are all there,
# because it is the sort of thing forgotten with the first new package.
manca=0
for d in "$OUT"/out/*.deb; do
  p=$(dpkg-deb -f "$d" Package)
  # the list is written to a file: with `dpkg-deb -c | grep -q` grep exits at the
  # first match, closes the pipe and dpkg-deb dies of SIGPIPE; with pipefail on,
  # the result is a false negative on a perfectly fine package (it really
  # happened with skillfish-theme, 839 files).
  dpkg-deb -c "$d" > /tmp/elenco.$$ 2>/dev/null || true
  for f in "usr/share/doc/$p/changelog.Debian.gz" "usr/share/doc/$p/copyright"; do
    grep -qF "$f" /tmp/elenco.$$ || { echo "FAIL $p: $f is missing" >&2; manca=1; }
  done
  grep -qF '/.sources' /tmp/elenco.$$ && { echo "FAIL $p: .sources ended up inside the package" >&2; manca=1; }
  rm -f /tmp/elenco.$$
done
[ "$manca" = 0 ] && echo "OK  all packages have a changelog and a copyright" || exit 1

echo "== content verification (the bogus-deb guard) =="
notcheck() { # like check, but FAILS if the text is present
  dpkg-deb --fsys-tarfile "$OUT/out/$1" | tar -xO "$2" | grep -F "$3" >/dev/null   && { echo "FAIL $1: $2 contains '$3' and it should not" >&2; exit 1; }   || echo "OK  $1: $2 does not contain '$3'"; }
# Like check(), but for a file that must EXIST in the staging folder instead of
# for a string inside a file.
deve_esserci() { [ -s "$1" ] && echo "OK  $2" || { echo "FAIL missing: $2 ($1)" >&2; exit 1; }; }
check() { dpkg-deb --fsys-tarfile "$OUT/out/$1" | tar -xO "$2" | grep "$3" >/dev/null \
  && echo "OK  $1: $2 contains '$3'" || { echo "FAIL $1: $2 missing '$3'" >&2; exit 1; }; }
check skillfish-tuner_${VER}_all.deb         ./usr/local/bin/skillfish-tuner-helper  gov-mode
check skillfish-hub_${VER}_all.deb           ./usr/local/bin/skillfish-hub           "return None"
# The flatpak scope must always be given: without --system, with flathub
# configured both system-wide and per user, every install from the Hub failed
# with "Remote flathub found in multiple installations".
check skillfish-hub_${VER}_all.deb           ./usr/local/bin/skillfish-hub           '"--system", "flathub"' 
# The keyring must contain the RIGHT key: an RSA one that does NOT sign the
# archive was going around in the repository, and whoever used it would have found
# apt rejecting the repository without understanding why. The fingerprint is that
# of the ed25519 reprepro really signs with.
# The keyring must contain the RIGHT key: an RSA one that does NOT sign the
# archive was going around in the repository, and whoever used it would have found
# apt rejecting the repository without understanding why.
#
# Two traps I fell into while writing this check:
#  - with pipefail, `... | grep -q` exits at the first match and makes dpkg-deb
#    die of SIGPIPE: false negative on a perfect package (the same thing already
#    documented above for `dpkg-deb -c`). Go through a temporary file.
#  - gpg, in human-readable form, prints the fingerprint in groups of four:
#    the comparison would never match. --with-colons is needed.
dpkg-deb --fsys-tarfile "$OUT/out/skillfishos-archive-keyring_${VER}_all.deb" > /tmp/kr.$$ 2>/dev/null || true
tar -xOf /tmp/kr.$$ ./usr/share/keyrings/skillfishos-archive-keyring.gpg > /tmp/krg.$$ 2>/dev/null || true
gpg --show-keys --with-colons /tmp/krg.$$ 2>/dev/null | grep "^fpr" > /tmp/krf.$$ || true
if grep -q "AD1BF591E4DF48164D93BF8A567685099ACF0C94" /tmp/krf.$$; then
  echo "OK  keyring: holds the key that really signs the archive"
else
  echo "FAIL keyring: the key is not the one that signs the archive" >&2
  cat /tmp/krf.$$ >&2 || true
  rm -f /tmp/kr.$$ /tmp/krg.$$ /tmp/krf.$$; exit 1
fi
rm -f /tmp/kr.$$ /tmp/krg.$$ /tmp/krf.$$
check skillfishos-archive-keyring_${VER}_all.deb ./etc/apt/sources.list.d/skillfishos.sources 'Signed-By: /usr/share/keyrings/skillfishos-archive-keyring.gpg'
# ⚠️ If these two are missing, the source points to a list that is not shipped and
# the machine is left without an archive: check it.
check skillfishos-archive-keyring_${VER}_all.deb ./etc/apt/sources.list.d/skillfishos.sources 'URIs: mirror+file:/etc/apt/mirrors/skillfishos.list'
check skillfishos-archive-keyring_${VER}_all.deb ./etc/apt/mirrors/skillfishos.list 'https://mtsistemi.github.io/SkillFishOS'
deve_esserci "$OUT/skillfishos-archive-keyring/usr/local/bin/skillfish-aggiorna-mirror" "keyring: the script that updates the mirrors"
check skillfishos-archive-keyring_${VER}_all.deb ./etc/apt/sources.list.d/skillfishos.sources 'Suites: aetherium'
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-dp-hotswap.sh trigger_hotplug
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-dp-hotswap.sh 'DP/status'
check skillfish-base_${VER}_all.deb          ./etc/systemd/system/skillfish-dp-hotswap.service 'ExecCondition=/usr/local/bin/skillfish-is-bc250'
check skillfish-console_${VER}_all.deb       ./usr/local/bin/skillfish-gaming-mode    have_screen
# The name of the system subvolume is NOT derived from findmnt: after a restore it
# answers with the name of the system set aside, and --annulla no longer finds
# anything to recover (seen on the Generic).
check skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-rollback 'sottovol_da_fstab'
check skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-repair-desktop 'zz-skillfish-repair-testing'
check skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-report 'def without_private'
check skillfish-base_${VER}_all.deb ./usr/share/skillfish/health.py 'def findings'
check skillfish-base_${VER}_all.deb ./usr/share/skillfish/next_release.py 'def offered'
check skillfish-base_${VER}_all.deb ./usr/share/skillfish/next-release.json '"debian"'
# The leftovers of the 26.06 ISOs found by the SYSFORM review (27/10/2026):
# empty apt indices, Debian's conky launcher in the menu, no Recommends.
check skillfish-base_${VER}_all.deb ./etc/systemd/system/skillfish-apt-lists.service 'ConditionPathExistsGlob=!/var/lib/apt/lists/\*_Packages'
check skillfish-base_${VER}_all.deb ./usr/local/share/applications/conky.desktop '^NoDisplay=true$'
grep -q '^Breaks: skillfish-smu-oc (<< 26.12.8~)$' "$OUT/skillfish-base/DEBIAN/control" \
  || { echo "::error:: skillfish-base goes with any skillfish-smu-oc: the thermal guard of the CPU would do nothing"; exit 1; }
grep -q '^Depends:.*alsa-ucm-conf' "$OUT/skillfish-base/DEBIAN/control" \
  && echo "OK  skillfish-base: depends on alsa-ucm-conf" \
  || { echo "FAIL skillfish-base: alsa-ucm-conf missing from Depends" >&2; exit 1; }
grep -q '^Depends:.*usb-modeswitch-data' "$OUT/skillfish-base/DEBIAN/control" \
  && echo "OK  skillfish-base: depends on usb-modeswitch-data (#136)" \
  || { echo "FAIL skillfish-base: usb-modeswitch-data missing from Depends" >&2; exit 1; }
grep -q 'unit=skillfish-kernel-catchup' "$OUT/skillfish-base/DEBIAN/postinst" \
  && echo "OK  skillfish-base: postinst catches up skillfishos-kernel (#137)" \
  || { echo "FAIL skillfish-base: kernel catch-up missing from postinst" >&2; exit 1; }
while read -r leftover_pkg leftover_file; do
  grep -q "$leftover_file" "$OUT/$leftover_pkg/DEBIAN/postinst" \
    && echo "OK  $leftover_pkg: postinst moves the 26.06 leftover $leftover_file" \
    || { echo "FAIL $leftover_pkg: postinst does not handle $leftover_file" >&2; exit 1; }
done <<'LEFTOVERS'
skillfish-base 00recommends.live-build
skillfishos-archive-keyring aetherium.key.binary.asc
LEFTOVERS
check skillfish-smu-oc_${VER}_all.deb ./opt/bc250_smu_oc/bc250_smu/api.py 'class'
check skillfish-smu-oc_${VER}_all.deb ./etc/systemd/system/bc250-smu-oc.service 'ExecCondition=/usr/local/bin/skillfish-is-bc250'
notcheck skillfish-smu-oc_${VER}_all.deb ./opt/bc250_smu_oc/bc250_apply.py 'sudo rm'
check skillfish-base_${VER}_all.deb ./usr/lib/udev/rules.d/60-skillfish-cpu-governor.rules 'skillfish-cpu-governor apply'
check skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-cpu-governor 'GOVERNOR='
check skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-snapshot-menu 'GRUB_BTRFS_DISABLE'
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-freeze-check.sh unclean-shutdown
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-no-sleep 'AllowSuspend=no'
check skillfish-base_${VER}_all.deb          ./etc/systemd/system/skillfish-no-sleep.service 'WantedBy=sysinit.target'
check skillfish-base_${VER}_all.deb          ./etc/systemd/system/skillfish-heartbeat.service 'FailureAction=reboot-immediate'
check skillfish-base_${VER}_all.deb          ./etc/systemd/system/skillfish-heartbeat.service 'product_name = "AMD BC-250"'
check skillfish-base_${VER}_all.deb          ./etc/systemd/system/skillfish-panic.service 'product_name = "AMD BC-250"'
check skillfish-base_${VER}_all.deb          ./usr/local/lib/skillfish/panic.sysctl 'kernel.panic_on_oops = 1'
check skillfish-base_${VER}_all.deb          ./etc/modprobe.d/zz-skillfish-gpu-recovery.conf 'options amdgpu gpu_recovery=-1'
# The hang detector decides by looking at a marker that it writes ITSELF at
# shutdown. The two lines below are what make this possible: without
# RemainAfterExit systemd never runs ExecStop, the marker is not written and every
# boot reports a hang that never happened.
check skillfish-base_${VER}_all.deb          ./etc/systemd/system/skillfish-freeze-check.service RemainAfterExit=yes
check skillfish-base_${VER}_all.deb          ./etc/systemd/system/skillfish-freeze-check.service 'ExecStop=/usr/local/bin/skillfish-freeze-check.sh shutdown'
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-core-unlock     0x5A870
check skillfish-base_${VER}_all.deb          ./etc/modules-load.d/skillfish-ntsync.conf ntsync
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-fix-boot-extents sparse=never
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-clean-live-autologin '\[Autologin\]'
# The same script also masks the getty generator that live-config-systemd leaves
# behind: without it, the error appeared 32 times per boot on an installed
# BC-250. The check is there because it is a single line, easy to lose.
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-clean-live-autologin live-config-getty-generator
# The hook MUST be called 00-: it is the only thing that makes it run before dkms.
check skillfish-base_${VER}_all.deb          ./etc/kernel/postinst.d/00-skillfish-nct6687 skillfish-fix-nct6687
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-fix-nct6687 'strscpy(valcp, val, sizeof(valcp))'
# The snapshot detector must be suspended during the install: with snapshots
# already on the target, grub-mkconfig dies with exit 32 inside the chroot, where
# /dev/disk/by-uuid does not exist. Reported by Cyryl Sochacki.
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-grub-btrfs GRUB_BTRFS_DISABLE
# chattr +C on /games only works while it is empty: the flag does not convert
# files already written. If that line disappears, the games end up in
# copy-on-write and nobody notices, because everything keeps working, slowly.
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-games-subvolume 'chattr +C'
# Taking "the first uid >= 1000" during the install means taking the live user,
# which is then deleted: /games stays owned by an orphan uid.
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-games-subvolume 'nessuna password: e. la live'
# The condition is what keeps the fix out of the installed system: without it,
# everyone would get a system with no screen lock.
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-live-no-lock 'run/live/medium'
# Same reason for the snapshot permission: the condition on the live session is
# what keeps it out of the installed system. Without it, everyone would get a
# system where rolling the system back no longer asks for anything.
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-live-polkit 'run/live'
# Without this file umr cannot read a register and the CUs stay 0/40. We check
# precisely the register that skillfish-cu writes to route them: so if one day
# the database subset is trimmed too much, the build stops here instead of
# letting the person installing find the hole.
check skillfish-tuner_${VER}_all.deb         ./usr/local/share/umr/database/ip/gc_10_1_0.reg 'SPI_PG_ENABLE_STATIC_WGP_MASK'
# The safety net of the calibration is the flag file: without it, a calibration
# interrupted by a hang would leave applied exactly the curve that has just
# brought the machine down. If it disappears from the program, the build stops
# here.
check skillfish-tuner_${VER}_all.deb         ./usr/local/bin/skillfish-gpu-calibrate 'gpu-calibrazione-in-corso'
# idleTime=0 for powerdevil means IMMEDIATELY, not never: with zero the live turns
# off the screen as soon as it sits idle. The check demands the long value.
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-live-no-lock 'idleTime=86400'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n.py 'def traduttore'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n.py '__main__'
check skillfish-base_${VER}_all.deb          ./usr/local/lib/skillfish/lang.sh 'SF_LANG'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/aiuto.py 'class Aiuto'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/palette.py 'def restyle'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/last_resort.py 'def install'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/ui/check-dark.svg '<svg'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/hwmon.py 'def scopri'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/steamconf.py 'def with_default'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/chat_stream.py 'def pieces'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/ai_fit.py 'def refusal'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/hub_search.py 'def relevance'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/apt_updates.py 'def updates'
# The fan. The daemon must contain its brakes: the emergency that does not go
# through the curve, and the restore called by ExecStopPost. These are the two
# lines that make the difference between a fan and a cooked board.
check skillfish-fan_${VER}_all.deb           ./usr/local/bin/skillfish-fand 'emergency'
check skillfish-fan_${VER}_all.deb           ./usr/local/bin/skillfish-fand 'ripristina_da_fuori'
check skillfish-fan_${VER}_all.deb           ./etc/systemd/system/skillfish-fand.service 'ExecStopPost'
check skillfish-fan_${VER}_all.deb           ./usr/local/bin/skillfish-fand-restore 'ventola-originale.txt'
check skillfish-fan_${VER}_all.deb           ./usr/local/bin/skillfish-fand 'blocca_in_memoria'
check skillfish-fan_${VER}_all.deb           ./usr/local/bin/skillfish-fan-helper 'MINIMO_ASSOLUTO'
# The threshold decides whether the explanation comes out as a bubble or as a
# panel: if it disappeared, the long texts of the Tuner would go back into a
# bubble that closes at the first mouse movement.
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/aiuto.py 'SOGLIA'
# ⚠️ The three applications must cope with the module being absent: base and the
# apps are different packages. Without the try, a half-done update would take
# down three windows instead of removing three bubbles.
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/ru.json 'Телеметрия'
# ⚠️ The apps do NOT need it.json (for them Italian is in the code, and i18n.py
# excludes it on purpose). The dashboard WEB PAGES need it, since they only read a
# dictionary: without it, an Italian user would see the Hub categories in
# English. And it is generated from the sources, so if someone deletes it nobody
# notices: English is also the good fallback.
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/it.json 'Giochi da tavolo'
# ⚠️ All languages, always: it is a project rule, and so far it only lived in the
# head of whoever was writing. Here the build stops if even one of the eight
# lacks the phrases of the snapshot application.
# A missing translation gives no sign: the app falls back to English and
# everything looks fine.
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/de.json 'Jetzt einen Schnappschuss machen'
# and the maintenance strings, which came later
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/de.json 'Datenprüfung'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/fr.json 'Vérification des données'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/pl.json 'Sprawdzenie danych'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/uk.json 'Перевірка даних'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/ru.json 'Проверка данных'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/es.json 'Comprobación de los datos'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/pt.json 'Verificação dos dados'
# and the Italian, which now says «snapshot» and no longer «fotografie»
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/it.json 'Fai uno snapshot adesso'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/es.json 'Hacer una instantánea ahora'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/fr.json 'Prendre un instantané maintenant'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/pl.json 'Zrób migawkę teraz'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/pt.json 'Tirar um snapshot agora'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/ru.json 'Сделать снимок сейчас'
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/i18n/uk.json 'Зробити знімок зараз'
check skillfish-base_${VER}_all.deb          ./etc/systemd/system/skillfish-live-no-lock.service 'ConditionPathExists=/run/live/medium'
check skillfish-base_${VER}_all.deb          ./etc/systemd/system/skillfish-live-no-lock.service 'Before=sddm.service'
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-is-bc250        0x13fe
check skillfish-base_${VER}_all.deb          ./etc/systemd/system/skillfish-sshd-keygen.service ssh-keygen
check skillfish-base_${VER}_all.deb          ./etc/ssh/sshd_config.d/10-skillfish.conf PasswordAuthentication
check skillfish-base_${VER}_all.deb          ./etc/systemd/coredump.conf.d/10-skillfish.conf ExternalSizeMax
check skillfish-base_${VER}_all.deb          ./usr/lib/systemd/system/drkonqi-coredump-processor@.service.d/10-skillfish-no-desktop.conf ConditionPathExistsGlob
check skillfish-base_${VER}_all.deb          ./usr/lib/systemd/user-generators/skillfish-drkonqi-quiet 'sockets.target.upholds'
# The three faults found installing 26.06.4 in a virtual machine.
# 1. The snapshot service must decide by looking at the filesystem: if it goes back
#    to trusting the marker alone, the ISO carries it over from the build machine
#    and nobody gets restore points any more.
check    skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-firstboot-snapshots.sh 'btrfs subvolume show /.snapshots'
notcheck skillfish-base_${VER}_all.deb ./etc/systemd/system/skillfish-firstboot-snapshots.service 'ConditionPathExists=!/var/lib/skillfish/.snapshots-setup-done'
# 2. Wake-on-LAN must not live inside the unit: systemd eats \K and \S.
check    skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-wol-arm 'Supports Wake-on'
check    skillfish-base_${VER}_all.deb ./etc/systemd/system/skillfish-wol.service '/usr/local/bin/skillfish-wol-arm'
notcheck skillfish-base_${VER}_all.deb ./etc/systemd/system/skillfish-wol.service 'grep -oP'
# 9. The eight-core unlock must request the reboot WITHOUT waiting for it:
#    with a plain `systemctl reboot` the service waits for systemd and systemd waits
#    for the service — 90 seconds of stall per boot, measured, and a dirty reboot
#    that did not keep the mask (so two rounds instead of one).
check    skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-core-unlock 'systemctl --no-block reboot'
# The guards that stop the board from rebooting during installation (issue #31).
# Without these three lines one careless edit is enough to bring back the worst
# defect we have had: an ISO that cannot be installed on real hardware.
check    skillfish-base_${VER}_all.deb ./etc/systemd/system/skillfish-core-unlock.service 'ConditionKernelCommandLine=!boot=live'
check    skillfish-base_${VER}_all.deb ./etc/systemd/system/skillfish-core-unlock.service 'ConditionPathExists=/etc/skillfish/core-unlock.abilitato'
check    skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-core-unlock 'core-unlock.abilitato'
# And the switch in the Tuner, which is the user's only way to turn it on.
notcheck skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-core-unlock 'os.system("systemctl reboot")'
# 7. The restore menu must not depend on grub-btrfsd, which does not update it.
check    skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-snapshot-menu 'grub-mkconfig'
check    skillfish-base_${VER}_all.deb ./etc/apt/apt.conf.d/99-skillfish-snapshots 'DPkg::Post-Invoke'
# 8. The permanent restore: it must move the .snapshots subvolume too,
#    otherwise rolling back throws away the whole history.
check    skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-rollback 'btrfs subvolume snapshot'
check    skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-rollback 'mv "$DAPARTE/.snapshots"'
check    skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-rollback 'annulla|--undo)'
# 4. Turning the dashboard off must not live inside the unit: pkill found its
#    own shell and killed itself, leaving the service in failed state.
check    skillfish-dashboard_${VER}_all.deb ./usr/local/bin/skillfish-dashboard-stop 'ttyd -i lo'
# The terminal answered 404 because the ttyd from the Debian package held the
# port without -b /terminal. The postinst must mask it: if this line goes away,
# the fault comes back and nobody connects it to the cause.
grep -q 'mask ttyd.service' "$OUT/skillfish-dashboard/DEBIAN/postinst" \
  && echo "OK  dashboard postinst: ttyd.service masked" \
  || { echo "FATAL: the postinst does not mask ttyd.service" >&2; exit 1; }
check    skillfish-dashboard_${VER}_all.deb ./etc/systemd/system/skillfish-dashboard.service 'ExecStopPost=/usr/local/bin/skillfish-dashboard-stop'
notcheck skillfish-dashboard_${VER}_all.deb ./etc/systemd/system/skillfish-dashboard.service 'ExecStopPost=/bin/sh'
# the fan page, and that it talks to the daemon and not to the PWM
check skillfish-dashboard_${VER}_all.deb  ./usr/share/skillfish/dashboard/fan.html '/api/ventola'
check skillfish-dashboard_${VER}_all.deb  ./usr/local/bin/skillfish-dashboardd 'ventola_demone'
# 5. The BC-250 ACPI table must be REMOVED on machines that are not one, not just
#    "not enabled": the image carries it already enabled.
check    skillfish-base_${VER}_all.deb ./usr/local/bin/skillfish-acpi-pstates '  auto)'
# 6. Menu categories: only one main category, or the entry shows up several times.
notcheck skillfish-dashboard_${VER}_all.deb ./usr/share/applications/os.skillfish.remote-manager.desktop 'Categories=System;Settings;Network'
# 3. The hardware guard must also cover bc250-smu-oc, the eighth service.
#    It is in the postinst, which lives in the control archive and not in the data
#    one: --fsys-tarfile would not see it, `dpkg-deb -I` is needed.
if dpkg-deb -I "$OUT/out/skillfish-base_${VER}_all.deb" postinst 2>/dev/null | grep -q 'bc250-smu-oc'; then
  echo "OK  skillfish-base: the hardware guard covers bc250-smu-oc too"
else
  echo "FAIL skillfish-base: bc250-smu-oc is not in the list of the hardware guard" >&2; exit 1
fi
check skillfish-console_${VER}_all.deb       ./opt/skillfish/steam-bin/steamos-session-select flatpak-spawn
check skillfish-console_${VER}_all.deb       ./usr/local/bin/skillfish-gaming-mode    /usr/games
check skillfish-console_${VER}_all.deb       ./usr/local/bin/skillfish-gaming-mode    skillfish-console-native
check skillfish-console_${VER}_all.deb       ./usr/local/bin/skillfish-console-native steamlinuxruntime
# Shut down / Restart / Suspend from the Steam menu in the console: Steam calls
# logind from the sandbox, and without the permission you get a blank screen on a
# running machine. The console permissions are in skillfish-console-permessi,
# which must run both from the postinst and at first boot (the image cleanup
# removes the filesystems= lines).
check skillfish-console_${VER}_all.deb       ./usr/local/bin/skillfish-console-permessi 'system-talk-name=org.freedesktop.login1'
check skillfish-console_${VER}_all.deb       ./usr/local/bin/skillfish-console-permessi '/opt/skillfish/steam-bin:ro'
if dpkg-deb -I "$OUT/out/skillfish-console_${VER}_all.deb" postinst 2>/dev/null | grep -q 'skillfish-console-permessi'; then
  echo "OK  skillfish-console: the postinst applies the console permissions"
else
  echo "FAIL skillfish-console: the postinst does not call skillfish-console-permessi" >&2; exit 1
fi
check skillfish-primo-avvio_${VER}_all.deb     ./usr/local/bin/skillfish-giochi-cartella 'skillfish-console-permessi'
# and that first boot ADDS to the overrides instead of rewriting them: rewritten,
# they wiped the permissions set by the other packages.
notcheck skillfish-primo-avvio_${VER}_all.deb  ./usr/local/bin/skillfish-giochi-cartella '> "/var/lib/flatpak/overrides'
notcheck skillfish-primo-avvio_${VER}_all.deb  ./usr/local/bin/skillfish-giochi-cartella 'env=GTK_THEME'
check skillfish-dashboard_${VER}_all.deb     ./usr/local/bin/skillfish-dashboardd     "SkillFish Remote"
# The AI engine must no longer point to /root: it does not exist in the image, and
# as a result on a fresh install it started for nobody.
# ⚠️ Check the CODE, not the comments: the script EXPLAINS the old defect, so the
#    string /root rightly appears in a comment.
dpkg-deb --fsys-tarfile "$OUT/out/skillfish-ai-panel_${VER}_all.deb"   | tar -xO ./usr/local/bin/skillfish-unsloth 2>/dev/null   | grep -vE '^[[:space:]]*#' | grep -qE '/root/\.unsloth|HOME=/root'   && { echo "FATAL: skillfish-unsloth still points to /root in the code" >&2; exit 1; }   || echo "OK  skillfish-unsloth: the code no longer points to /root"
check    skillfish-ai-panel_${VER}_all.deb ./usr/local/bin/skillfish-unsloth '127.0.0.1'
dpkg-deb --control "$OUT/out/skillfish-ai-panel_${VER}_all.deb" "$OUT/.ctrl-ai" >/dev/null 2>&1
grep -q 'systemctl enable skillfish-unsloth' "$OUT/.ctrl-ai/postinst" \
  && echo "OK  skillfish-ai-panel: the postinst enables skillfish-unsloth.service" \
  || { echo "FATAL: the postinst does not enable skillfish-unsloth.service" >&2; exit 1; }
grep -q 'exit 0' "$OUT/../sfx-src/system/usr/local/bin/skillfish-unsloth" 2>/dev/null || true
rm -rf "$OUT/.ctrl-ai"
check    skillfish-ai-panel_${VER}_all.deb ./usr/local/bin/skillfish-unsloth-update 'install.unsloth.ai'
check    skillfish-ai-panel_${VER}_all.deb ./usr/local/bin/skillfish-unsloth-update 'Desktop/unsloth-studio.desktop'
check skillfish-dashboard_${VER}_all.deb     ./usr/local/bin/skillfish-hub-catalog    AppStream
check skillfish-dashboard_${VER}_all.deb     ./usr/share/skillfish/dashboard/hub.html "SkillFishOS Hub"
# The web dashboard must be in four languages: the shared dictionary is there, and
# the pages hook into it. Without i18n.js the three pages that do not load app.js
# would stay hardcoded in English.
check skillfish-dashboard_${VER}_all.deb     ./usr/share/skillfish/dashboard/i18n.js  'uk:'
# The shared dictionary reaches the pages through the server's /api/i18n route, and
# sfC() is the function that looks it up. If either one goes missing, the Hub
# categories stay in English in every language — with no error on screen.
check skillfish-dashboard_${VER}_all.deb     ./usr/share/skillfish/dashboard/i18n.js  'function sfC'
check skillfish-dashboard_${VER}_all.deb     ./usr/local/bin/skillfish-dashboardd      '/api/i18n'
# The category tables must carry the ENGLISH names: they are the keys of the
# shared dictionary. If someone puts the Italian back, the translation no longer
# matches anything.
check skillfish-dashboard_${VER}_all.deb     ./usr/share/skillfish/dashboard/hub.html  '"Word processors"'
# The language drop-down and the favicon: if they break, the page works anyway and
# nobody notices — a row of nine buttons and an empty icon are not an error, just
# ugly.
check skillfish-dashboard_${VER}_all.deb     ./usr/share/skillfish/dashboard/index.html '<details class="langmenu"'
check skillfish-dashboard_${VER}_all.deb     ./usr/share/skillfish/dashboard/tuner.html data-i18n
check skillfish-dashboard_${VER}_all.deb     ./usr/share/skillfish/dashboard/app.js   'pl:'
# app.js must NOT contain S("...": the translation function is called T().
# My scripts had written 52 of them: ReferenceError at the first tab and a
# dashboard with an empty page. `node --check` does not see it: valid syntax.
notcheck skillfish-dashboard_${VER}_all.deb  ./usr/share/skillfish/dashboard/app.js   'S("'
# The HUD: the launcher must be there AND contain the hardware check, otherwise it
# would start on PCs where the window collapses to 15x15.
# The HUD no longer backs out outside the BC-250: it generates the configuration
# from the sensors the machine exposes. Here we check that the two pieces of that
# mechanism really are in the package - without the generator, skillfish-hud
# would fall back to the /etc/skel configuration, hardwired to the board, and on
# any other PC conky would again shrink until it disappeared.
check skillfish-tuner_${VER}_all.deb         ./usr/local/bin/skillfish-hud            skillfish-hud-config
# and the piece that draws the bars: the configuration calls it by name, so it
# must be there, and it is the only place where the thread count is decided.
check skillfish-tuner_${VER}_all.deb         ./usr/local/bin/skillfish-hud-cpubars    cpubar
check skillfish-tuner_${VER}_all.deb         ./usr/local/bin/skillfish-hud-config     skillfish-hud-cpubars
# and that the generic sensor fallbacks are not lost in a rewrite
check skillfish-tuner_${VER}_all.deb         ./usr/local/bin/skillfish-hud-val        cpu_temp_generico
# The payload that goes into the SMU, and the address queue 3 points to: if the
# binary and patcher.py drift apart, the queue jumps into the middle of a constant.
check skillfish-gddr6_${VER}_all.deb         ./usr/lib/skillfish/gddr6/patcher.py    0x3AACC
check skillfish-gddr6_${VER}_all.deb         ./usr/local/bin/skillfish-gddr6-helper  systemd-run
# The motherboard sensors: the script AND the unit that starts it.
# This file sat in the repository for months without being in any package and
# without anything running it, and nobody noticed, because a file left out of
# every list is missed by no one. Now it is missed here.
check skillfish-tuner_${VER}_all.deb         ./usr/local/bin/skillfish-sensori        modprobe
# The HUD configurator and the generator must stay in agreement: the block keys
# are the same ones written in the preferences, and if either side renames them
# the saved order is no longer understood — silently.
check skillfish-tuner_${VER}_all.deb         ./usr/local/bin/skillfish-hud-editor     'ORDINE_PREDEFINITO'
check skillfish-tuner_${VER}_all.deb         ./usr/local/bin/skillfish-hud-config     'ORDINE_PREDEFINITO'
check skillfish-tuner_${VER}_all.deb         ./usr/local/bin/skillfish-hud-config     'if_existing /sys/class/bluetooth/hci0'
# and that the generator does not execute a made-up entry in the preferences file
check skillfish-tuner_${VER}_all.deb         ./usr/local/bin/skillfish-hud-config     'type "b_\$voce"'
check skillfish-tuner_${VER}_all.deb         ./etc/systemd/system/skillfish-sensori.service  ExecStart=/usr/local/bin/skillfish-sensori
# The autostart must call the absolute path: with "sh -c" and quotes,
# KDE turns it into a systemd service and $HOME stays literal.
check skillfish-base_${VER}_all.deb          ./etc/skel/.config/autostart/skillfish-conky.desktop "Exec=/usr/local/bin/skillfish-hud"
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-info           fastfetch
check skillfish-base_${VER}_all.deb          ./etc/skel/.config/autostart/blueman.desktop 'Hidden=true'
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-kde-firstrun.sh 'blueman'
check skillfish-base_${VER}_all.deb          ./usr/local/bin/skillfish-steam-overlay-fix 'steamrt'
check skillfish-base_${VER}_all.deb          ./usr/lib/systemd/user/skillfish-steam-overlay-fix.path 'steamoverlayvulkanlayer.so'
grep -q -- 'sf_enable --user skillfish-steam-overlay-fix' "$OUT/skillfish-base/DEBIAN/postinst" \
  || { echo "FAIL skillfish-base: the postinst does not enable the Steam overlay fix" >&2; exit 1; }
# The Hub icon: it must really be an image and not an empty file.
check skillfish-hub_${VER}_all.deb           ./usr/share/icons/hicolor/scalable/apps/skillfish-hub.svg "svg"
# The emulators: the right repository is emudeck-electron, not dragoonDorise —
# the latter has no release assets and the download would fail.
check skillfish-emulators_${VER}_all.deb     ./usr/local/share/skillfish/install-emudeck.sh   emudeck-electron
check skillfish-emulators_${VER}_all.deb     ./usr/local/share/skillfish/install-emulators.sh flathub
# The two packages brought back into the automatic chain today: they were stuck at
# 26.06 because one was in the old script and the other in none.
check skillfish-iso-mount_${VER}_all.deb    ./usr/local/bin/skillfish-iso-mount              udisks
# Search for the Polish TEXT, not the key "Comment[pl]": grep takes that as a
# regular expression, where [pl] means "one character, p or l" and never
# matches. Looking for the actual translation also checks more.
check skillfish-menu_${VER}_all.deb         ./usr/share/desktop-directories/skillfishos.directory "Narzędzia SkillFishOS"
# The three things that, if broken, go unseen until a restore is needed: the
# application without its menu entry, the entry outside our group, and above all
# the polkit rule without which the list asks for the password every time it is
# opened (or worse, deletion no longer asks for it).
check skillfish-snapshots_${VER}_all.deb ./usr/share/polkit-1/actions/os.skillfish.snapshots.policy '<allow_active>yes</allow_active>'
check skillfish-snapshots_${VER}_all.deb ./usr/share/polkit-1/actions/os.skillfish.snapshots.policy 'auth_admin_keep'
# The helper must NOT accept just any number: snapshot 0 is the running
# system, and deleting it makes no sense.
# The helper speaks English with a label in front: the window does the
# translating. We check the LABEL, which is what the application recognizes;
# the English text can change without breaking the build.
check skillfish-snapshots_${VER}_all.deb ./usr/local/bin/skillfish-snapshots-helper 'ERR:zero'
# And the read-only program must not accept arguments: it is the one that
# runs without a password.
check skillfish-snapshots_${VER}_all.deb ./usr/local/bin/skillfish-snapshots-read 'ERR:argomenti'
# The drop-in MUST be named zz-...: systemd reads drop-ins in alphabetical order,
# and this one must come after schedule.conf, which btrfsmaintenance
# regenerates with the periodicity only. Renaming it would mean the chosen time
# no longer has any effect, and nobody would notice.
check skillfish-snapshots_${VER}_all.deb ./usr/local/bin/skillfish-btrfs-manutenzione 'zz-skillfish.conf'
# WE trigger the timer refresh: the .path that should do it is off, and without
# this line the configuration would change with no effect.
check skillfish-snapshots_${VER}_all.deb ./usr/local/bin/skillfish-btrfs-manutenzione 'btrfsmaintenance-refresh-cron.sh'
check skillfish-snapshots_${VER}_all.deb ./usr/local/bin/skillfish-snapshots-read 'skillfish-btrfs-manutenzione stato'
# Explanations live behind a «?», not on the page: it is the standard for new
# applications (as on PrintFlow). If someone put the paragraphs back in the
# window this check would not notice, but at least the dot must be there.
# The bar must hold OUR Hub. The link to Discover had survived only in skel, so
# it did not show on the board — where the panel had already been fixed by
# hand — but anyone installing from the ISO inherited it.
check skillfish-theme_${VER}_all.deb         ./etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc os.skillfish.hub.desktop
# THE MENU ICON GOES BY PATH, AND THE FILE MUST BE IN THE THEME.
# This used to say the opposite — «by name, an absolute path leaves the button
# empty» — and on 22/08 the test on the board said otherwise: by NAME the panel
# draws the icon smaller than the others and washed out, because it treats it as
# a theme icon (margins and recolouring); by PATH it comes out exactly as it is.
# The empty button back then is explained by the file pointed to not being in
# any package: now the path points into the theme, which installs that file,
# and the line below verifies it.
# ⚠️ It is no longer «skillfish-tuner»: that was an application name holding the
# logo, and the day the Tuner got its own icon the menu ended up with the
# sliders.
check skillfish-theme_${VER}_all.deb         ./etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc '^icon=skillfish-menu-button$'
# ...and the icon with that name must be INSIDE our theme. If it is missing, KDE
# cuts after the hyphen, finds "skillfish" in the theme and draws the stylized
# fish instead of the brass one, without telling anyone.
deve_esserci "$OUT/skillfish-theme/usr/share/icons/SkillFishSteampunk/256x256/apps/skillfish-tuner.png" "skillfish-theme: the Tuner icon is inside the theme"
# Both spellings of every emulator icon must be in the package: the repository
# only carries the lowercase one, the capitalised one is made at build time.
for n in $EMU_ICON_ALIASES; do
  lc=$(printf '%s' "$n" | tr '[:upper:]' '[:lower:]')
  for f in "$n" "$lc"; do
    deve_esserci "$OUT/skillfish-theme/usr/share/icons/SkillFishSteampunk/scalable/apps/$f.svg" "skillfish-theme: emulator icon $f.svg"
  done
done
# The login screen must no longer say "Accedi" to a Polish user: check that the
# text goes through the translation function and is no longer a constant.
check skillfish-theme_${VER}_all.deb         ./usr/share/sddm/themes/skillfish-brass/Main.qml "root.tr(root.txtLogin)"
check skillfish-theme_${VER}_all.deb         ./usr/share/sddm/themes/skillfish-brass/Choice.qml ComboBox
check skillfish-theme_${VER}_all.deb         ./usr/lib/systemd/system/sddm.service.d/skillfish.conf skillfish-login-theme
# The Polish diacritics in the presets: "Wydajnosc" does not exist, it is written
# "Wydajnosc" with an accented n. Without this check they would get lost again.
check skillfish-tuner_${VER}_all.deb         ./usr/share/skillfish/tuner-presets.json "Wydajność"
check skillfish-theme_${VER}_all.deb         ./usr/share/icons/SkillFishSteampunk/index.theme        SkillFish
check skillfish-theme_${VER}_all.deb ./usr/share/icons/SkillFishAbyss/index.theme "Inherits=breeze-dark,hicolor"
check skillfish-theme_${VER}_all.deb ./usr/share/plasma/look-and-feel/org.skillfish.abyss/contents/defaults ColorScheme=SkillFishAbyss
check skillfish-theme_${VER}_all.deb ./usr/share/wallpapers/SkillFishAbyss/metadata.json SkillFishAbyss
check skillfish-theme_${VER}_all.deb ./etc/skel/.config/konsolerc DefaultProfile=SkillFishSteampunk.profile
for look in Steampunk Abyss Coral Medusa Pearl; do
  check skillfish-theme_${VER}_all.deb ./usr/share/konsole/SkillFish$look.profile ColorScheme=SkillFish$look
done
for look in Coral Medusa Pearl; do
  check skillfish-theme_${VER}_all.deb ./usr/share/icons/SkillFish$look/index.theme "Name=SkillFish $look"
  check skillfish-theme_${VER}_all.deb ./usr/share/plasma/look-and-feel/org.skillfish.${look,,}/contents/defaults ColorScheme=SkillFish$look
  check skillfish-theme_${VER}_all.deb ./usr/share/plasma/look-and-feel/org.skillfish.${look,,}/contents/previews/preview.png PNG
  check skillfish-theme_${VER}_all.deb ./usr/share/wallpapers/SkillFish$look/metadata.json SkillFish$look
  check skillfish-theme_${VER}_all.deb ./usr/share/konsole/SkillFish$look.colorscheme "Description=SkillFish $look"
done
check skillfish-theme_${VER}_all.deb ./etc/xdg/plasma-workspace/env/skillfish-qt-style.sh QT_STYLE_OVERRIDE
check skillfish-theme_${VER}_all.deb ./etc/xdg/plasma-workspace/env/skillfish-plasma-settings.sh skillfish-plasma-settings
check skillfish-theme_${VER}_all.deb ./usr/local/bin/skillfish-plasma-settings SystrayContainmentId
check skillfish-theme_${VER}_all.deb ./usr/share/plasma/look-and-feel/org.skillfish.steampunk/contents/previews/preview.png PNG
check skillfish-theme_${VER}_all.deb ./usr/share/plasma/look-and-feel/org.skillfish.abyss/contents/previews/preview.png PNG
check skillfish-theme_${VER}_all.deb ./usr/local/bin/skillfish-theme take_along
check skillfish-theme_${VER}_all.deb ./etc/xdg/autostart/skillfish-theme-sync.desktop "skillfish-theme --sync"
# guard: the icon must paint with its OWN gradient — a dangling cross-icon ref
# renders as an empty frame on qt6-svg >= 6.10.2-9 (see fix-icon-gradient-refs.py)
check skillfish-theme_${VER}_all.deb ./usr/share/icons/SkillFishSteampunk/scalable/actions/document-open.svg document_open_copper
check skillfish-theme_${VER}_all.deb ./usr/share/wallpapers/SkillFishOS/metadata.json SkillFishOS
check skillfish-theme_${VER}_all.deb ./etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc usr/share/wallpapers/SkillFishOS
check skillfish-theme_${VER}_all.deb ./usr/local/bin/skillfish-first-login-wallpaper plasma-apply-wallpaperimage
check skillfish-theme_${VER}_all.deb ./usr/share/plasma/look-and-feel/org.skillfish.steampunk/contents/defaults usr/share/wallpapers/SkillFishOS

# The applications with a window: check that they OPEN, not just that they
# compile. This is the check that was missing when the AI panel shipped broken.
avvia apps/fan/skillfish-fan
avvia apps/hud/skillfish-hud-editor

# ⚠️ Every window must tell KDE which .desktop file is its own, or the taskbar
# shows «python3» and loses the icon too. Seven apps out of eight already did:
# the eighth was noticed only by hovering over it with the mouse.
# ⚠️ apps/monitor/skillfish-monitor is no longer in this list because it no longer
# exists: since 26.09 the Monitor is a Control Center page, the .deb installs a
# launcher, and that source had been left behind, still being improved by people
# who did not know nobody installed it.
for _app in apps/fan/skillfish-fan apps/hud/skillfish-hud-editor \
            apps/hub/skillfish-hub \
            apps/snapshots/skillfish-snapshots apps/ai-panel/skillfish-ai-panel \
            apps/kernel-manager/skillfish-kernel-manager \
            apps/dashboard/skillfish-remote-manager; do
  if grep -q 'setDesktopFileName' "$_app"; then
    echo "OK  names its .desktop: $_app"
  else
    echo "FAIL $_app does not call setDesktopFileName: the taskbar will call it python3" >&2
    exit 1
  fi
done

avvia apps/fan/skillfish-fand
avvia apps/fan/skillfish-fan-helper
avvia apps/ai-panel/skillfish-ai-panel
avvia apps/snapshots/skillfish-snapshots
avvia apps/kernel-manager/skillfish-kernel-manager


# THE APPLICATION ICONS.
# Each application has its own: until 21/08 AI, Tuner and Info showed the very
# same file and could not be told apart in the menu. Here we check both that the
# artwork travels inside the package and that the .desktop calls it BY NAME —
# with a PNG path the theme cannot replace it and KDE cannot choose the size.
check skillfish-monitor_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-monitor.svg "<svg"
check skillfish-tuner_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-tuner.svg "<svg"
check skillfish-fan_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-fan.svg "<svg"
check skillfish-tuner_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-hud.svg "<svg"
check skillfish-tuner_${VER}_all.deb ./usr/share/applications/os.skillfish.hud.desktop "Icon=skillfish-hud"
check skillfish-kernel-manager_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-kernel.svg "<svg"
check skillfish-dashboard_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-remote.svg "<svg"
check skillfish-dashboard_${VER}_all.deb ./usr/share/applications/os.skillfish.remote-manager.desktop "Icon=skillfish-remote"
check skillfish-snapshots_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-snapshots.svg "<svg"
check skillfish-ai-panel_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-ai.svg "<svg"
check skillfish-base_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-info.svg "<svg"
check skillfish-base_${VER}_all.deb ./usr/share/applications/skillfish-info.desktop "Icon=skillfish-info"
check skillfish-emulators_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-emudeck.svg "<svg"
check skillfish-emulators_${VER}_all.deb ./usr/share/applications/os.skillfish.emudeck.desktop "Icon=skillfish-emudeck"
check skillfish-emulators_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-emulators.svg "<svg"
check skillfish-emulators_${VER}_all.deb ./usr/share/applications/os.skillfish.emulators.desktop "Icon=skillfish-emulators"


# THE HUB WITHOUT DISCOVER.
# ⚠️ The transaction must start DETACHED (systemd-run): if it goes back to being a
# child process of the window, the first update that replaces Qt kills it
# halfway and leaves dpkg to be repaired by hand.
check skillfish-hub_${VER}_all.deb ./usr/local/lib/skillfish/hub-comune.sh "systemd-run"
check skillfish-hub_${VER}_all.deb ./usr/local/bin/skillfish-hub-helper "tx-start"
# The firmware is there, and «Aggiorna tutto» does NOT remove it.
check skillfish-hub_${VER}_all.deb ./usr/local/bin/skillfish-hub-helper "fw-list"
check skillfish-hub_${VER}_all.deb ./usr/local/bin/skillfish-hub "def firmware"
# L'avviso e i suoi due timer.
check skillfish-hub_${VER}_all.deb ./usr/local/bin/skillfish-hub-notify "notify-send"
check skillfish-hub_${VER}_all.deb ./etc/systemd/system/skillfish-hub-refresh.timer "OnCalendar=hourly"
check skillfish-hub_${VER}_all.deb ./usr/lib/systemd/user/skillfish-hub-notify.timer "OnUnitActiveSec"
check skillfish-hub_${VER}_all.deb ./usr/lib/systemd/user/skillfish-hub-notify.service "ConditionUser=!@system"


# THE HUD CONFIGURATOR, FROM THE WEB TOO.
# ⚠️ The window and the page must say the SAME thing about which entries the
# machine can offer: the logic is in hud_dati.py and both paths import it. If
# someone put a copy of it back inside the application, at the first new sensor
# the two would say different things.
check skillfish-base_${VER}_all.deb          ./usr/share/skillfish/hud_dati.py 'def disponibili'
check skillfish-tuner_${VER}_all.deb         ./usr/local/bin/skillfish-hud-editor 'import hud_dati'
check skillfish-dashboard_${VER}_all.deb     ./usr/local/bin/skillfish-dashboardd 'import hud_dati'
check skillfish-dashboard_${VER}_all.deb     ./usr/share/skillfish/dashboard/hud.html 'api/hud/conf'
# ⚠️ The HUD belongs to the desktop user: the daemon runs as root, and if it wrote
# into root's home nothing would change on anyone's screen.
check skillfish-dashboard_${VER}_all.deb     ./usr/local/bin/skillfish-dashboardd 'def hud_utente'

# THE HUB OPENS THE FILES DISCOVER USED TO OPEN.
# .deb, .flatpakref, .flatpakrepo and appstream:// and apt:// links. Without these
# three lines one can remove Discover and find out later that double-clicking a
# downloaded package no longer opens anything.
check skillfish-hub_${VER}_all.deb ./usr/local/bin/skillfish-hub "def bersaglio"
check skillfish-hub_${VER}_all.deb ./usr/share/applications/os.skillfish.hub.desktop 'application/vnd.flatpak.ref'
# ⚠️ The helper runs as root: every path coming from outside is checked.
check skillfish-hub_${VER}_all.deb ./usr/local/lib/skillfish/hub-comune.sh 'percorso_sicuro'

# THE MENU BUTTON.
# ⚠️ The panel fish is in the theme under the logo's name, and the panel asks for
# it by PATH: by name Plasma recolours and shrinks it.
# It used to be in a file called «skillfish-tuner» — an application name holding
# the logo — and the day the Tuner got its own icon the menu ended up with the
# sliders.
deve_esserci "$OUT/skillfish-theme/usr/share/icons/SkillFishSteampunk/256x256/apps/skillfish-menu-button.png" "skillfish-theme: the fish of the panel"
check skillfish-theme_${VER}_all.deb ./etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc 'customButtonImage=skillfish-menu-button$'
check skillfish-theme_${VER}_all.deb ./usr/local/bin/skillfish-menu-icon-fix 'org.kde.plasma.kickoff'


# THE ICONS OF THE SERVICE PACKAGES.
# ⚠️ The file name MUST be the package name: the Hub looks for exactly that, and
# one wrong letter brings back the grey box without telling anyone.
check skillfish-base_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-base.svg '<svg'
check skillfish-console_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-console.svg '<svg'
check skillfish-iso-mount_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-iso-mount.svg '<svg'
check skillfish-menu_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-menu.svg '<svg'
check skillfish-theme_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-theme.svg '<svg'
check skillfishos-archive-keyring_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfishos-archive-keyring.svg '<svg'


# ⚠️ THE TUNER MUST ASK FOR THE PASSWORD.
# Until 22/08 its policy said <allow_any>yes</allow_any>: the helper that changes
# frequencies and voltages started without authentication, even from a remote
# session. If someone puts 'yes' back, this line stops it.
check skillfish-tuner_${VER}_all.deb ./usr/share/polkit-1/actions/os.skillfish.tuner.policy '<allow_active>auth_admin_keep</allow_active>'
notcheck skillfish-tuner_${VER}_all.deb ./usr/share/polkit-1/actions/os.skillfish.tuner.policy '<allow_any>yes</allow_any>'


check skillfish-hub_${VER}_all.deb ./etc/apt/preferences.d/skillfish-no-discover.pref 'Pin-Priority: -1'
dpkg-deb -f "$OUT/out/skillfish-hub_${VER}_all.deb" Conflicts | grep -qx 'plasma-discover'   && echo "OK  skillfish-hub: Conflicts plasma-discover"   || { echo "FAIL skillfish-hub: the Conflicts on plasma-discover is gone" >&2; exit 1; }


# THE HUB'S TWO DOORS.
# ⚠️ The difference between the two rules rests on the convenient helper NOT being
# able to do the other's actions. If someone adds «deb» to it, the
# once-per-session password would also cover a package nobody has signed, and
# the split would be pointless.
check skillfish-hub_${VER}_all.deb ./usr/share/polkit-1/actions/os.skillfish.hub.policy 'os.skillfish.hub.local'
check skillfish-hub_${VER}_all.deb ./usr/local/bin/skillfish-hub-local 'flatpakbundle'
notcheck skillfish-hub_${VER}_all.deb ./usr/local/bin/skillfish-hub-helper 'flatpakbundle'
check skillfish-hub_${VER}_all.deb ./usr/local/lib/skillfish/hub-comune.sh 'systemd-run'

# THE CONTROL CENTER. The helper must ask for the password like the Tuner did,
# the trial must exist (a curve applied without one hangs boards), and the
# system Mesa must be switched through skillfish-mesa and not by the helper
# itself: two implementations of that would sooner or later disagree about what
# is installed.
check skillfish-control-center_${VER}_all.deb ./usr/share/polkit-1/actions/os.skillfish.control-center.policy '<allow_active>auth_admin_keep</allow_active>'
check skillfish-audio-dolby_${VER}_all.deb ./usr/share/skillfish-audio-dolby/alsa-0.5.21.lua 'bc250'
check skillfish-audio-dolby_${VER}_all.deb ./usr/share/skillfish-audio-dolby/alsa-0.5.12.lua 'bc250'
notcheck skillfish-control-center_${VER}_all.deb ./usr/share/polkit-1/actions/os.skillfish.control-center.policy '<allow_any>yes</allow_any>'
check skillfish-control-center_${VER}_all.deb ./usr/local/bin/skillfish-cc-helper 'gov-prova'
# FreeFG: the pinned release with its hash, and the command the page and the terminal use
check skillfish-control-center_${VER}_all.deb ./usr/share/skillfish/control-center/sfcc/freefg.py 'SHA256 = "6fa3a44d'
check skillfish-control-center_${VER}_all.deb ./usr/local/bin/skillfish-freefg 'freefg.main'
check skillfish-control-center_${VER}_all.deb ./usr/share/skillfish/control-center/sfcc/protonfix.py 'def make_copy'
check skillfish-control-center_${VER}_all.deb ./usr/share/skillfish/control-center/proton-fix/GE-Proton11-19.tar.xz 7zXZ
check skillfish-control-center_${VER}_all.deb ./usr/share/skillfish/control-center/proton-fix/GE-Proton11-20.tar.xz 7zXZ
check skillfish-control-center_${VER}_all.deb ./usr/local/bin/skillfish-cc-helper 'reset-failed'
check skillfish-control-center_${VER}_all.deb ./usr/local/bin/skillfish-cc-helper '/usr/bin/skillfish-mesa'
check skillfish-control-center_${VER}_all.deb ./usr/share/skillfish/control-center/sfcc/pages/tuner.py 'ProvaCurva'
check skillfish-control-center_${VER}_all.deb ./usr/share/applications/os.skillfish.control-center.desktop 'StartupWMClass=os.skillfish.control-center'
check skillfish-control-center_${VER}_all.deb ./usr/share/icons/hicolor/scalable/apps/skillfish-control-center.svg '<svg'
# the old commands still work: they open the right section
check skillfish-tuner_${VER}_all.deb ./usr/local/bin/skillfish-tuner 'pagina tuner'
check skillfish-fan_${VER}_all.deb ./usr/local/bin/skillfish-fan 'pagina ventola'
check skillfish-monitor_${VER}_all.deb ./usr/local/bin/skillfish-monitor 'pagina monitor'
check skillfish-kernel-manager_${VER}_all.deb ./usr/local/bin/skillfish-kernel-manager 'pagina kernel'
check skillfish-snapshots_${VER}_all.deb ./usr/local/bin/skillfish-snapshots 'pagina snapshots'
check skillfish-ai-panel_${VER}_all.deb ./usr/local/bin/skillfish-ai-panel 'pagina ai'

echo "
ALL DEBS VERIFIED"

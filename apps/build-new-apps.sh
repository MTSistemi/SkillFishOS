#!/bin/bash
# Build .deb for the 3 new SkillFishOS apps from the installed files on the box.
set -euo pipefail
VER=26.06
OUT=/tmp/newdebs; rm -rf "$OUT"; mkdir -p "$OUT/out"
POST='#!/bin/sh
set -e
gtk-update-icon-cache -q -f /usr/share/icons/hicolor 2>/dev/null || true
update-desktop-database -q 2>/dev/null || true
exit 0'

build() { # build <pkg> <depends> <desc> <file1> [file2...]
  P="$1"; DEPS="$2"; DESC="$3"; shift 3
  D="$OUT/$P"; mkdir -p "$D/DEBIAN"
  for f in "$@"; do install -D -m "$( [ -x "$f" ] && echo 0755 || echo 0644 )" "$f" "$D$f"; done
  cat > "$D/DEBIAN/control" <<EOF
Package: $P
Version: $VER
Architecture: all
Maintainer: SkillFishOS <info@skillfishos.com>
Depends: $DEPS
Section: utils
Priority: optional
Homepage: https://skillfishos.com
Description: $DESC
EOF
  printf '%s\n' "$POST" > "$D/DEBIAN/postinst"; chmod 0755 "$D/DEBIAN/postinst"
  dpkg-deb --root-owner-group --build "$D" "$OUT/out/${P}_${VER}_all.deb" >/dev/null
  echo "built ${P}_${VER}_all.deb"
}

build skillfish-kernel-switch "python3, python3-pyqt6, polkitd | policykit-1, grub2-common" \
  "SkillFishOS Kernel Switch - choose the boot kernel (GRUB default / boot-once)" \
  /usr/local/bin/skillfish-kernel-manager /usr/local/bin/skillfish-kernel-helper /usr/share/applications/os.skillfish.kernel.desktop
# The two files were called skillfish-kernel-switch and skillfish-grub-helper,
# they were renamed and this script had not been updated: the build stopped
# here. The PACKAGE NAME stays skillfish-kernel-switch on purpose, because
# changing it would force whoever has it installed to reinstall it by hand.

build skillfish-monitor "python3, python3-pyqt6, skillfish-tuner" \
  "SkillFishOS Monitor - live temperature/frequency/voltage/fan charts" \
  /usr/local/bin/skillfish-monitor /usr/share/applications/os.skillfish.monitor.desktop

# The icon is the steampunk bag of OUR theme — the one SkillFishSteampunk uses
# for Discover, whose place in the panel the Hub takes — copied as
# skillfish-hub instead of pointing to the name "plasmadiscover". That name
# belongs to plasma-discover-common: if one day we remove Discover from the ISO
# the Hub would be left with an empty square.
# It goes into two themes on purpose: SkillFishSteampunk, the active one, and
# hicolor, the fallback for whoever changes theme — without the hicolor copy it
# would fall back to KDE's blue bag, which has nothing to do with our brass.
# The PNGs are needed because in the code the window icon is a PATH passed to
# QPixmap, not a theme name.
build skillfish-hub "python3, python3-pyqt6, polkitd | policykit-1" \
  "SkillFishOS Hub - install and update SkillFishOS software from our repo" \
  /usr/local/bin/skillfish-hub /usr/share/applications/os.skillfish.hub.desktop \
  /usr/share/icons/hicolor/48x48/apps/skillfish-hub.png \
  /usr/share/icons/hicolor/128x128/apps/skillfish-hub.png \
  /usr/share/icons/hicolor/256x256/apps/skillfish-hub.png \
  /usr/share/icons/hicolor/scalable/apps/skillfish-hub.svg \
  /usr/share/icons/SkillFishSteampunk/scalable/apps/skillfish-hub.svg

# The emulators can NOT be in the ISO: EmuDeck installs everything in the
# user's home (flatpak --user and AppImage in ~/Applications), and the ISO
# replicates /etc/skel, not the home of whoever built the system. So they have
# to be reinstalled on every machine, and two entries are needed in the Games
# menu — which is exactly where people go looking and find nothing.
# A separate package rather than inside another because it has nothing to do
# with any of our apps: two scripts and two menu entries, a few KB.
build skillfish-emulators "flatpak, curl" \
  "SkillFishOS Emulators - install emulators after the installation (EmuDeck or one by one)" \
  /usr/local/share/skillfish/install-emudeck.sh \
  /usr/local/share/skillfish/install-emulators.sh \
  /usr/share/applications/os.skillfish.emudeck.desktop \
  /usr/share/applications/os.skillfish.emulators.desktop

echo "=== built debs ==="; ls -l "$OUT/out/"

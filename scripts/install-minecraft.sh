#!/bin/bash
# install-minecraft.sh — official Minecraft: Java Edition on SkillFishOS (BC-250).
#
# Installs the *official* Mojang launcher (the real Minecraft, not a clone):
# the launcher signs you in with your own Microsoft/Mojang account and
# downloads the game itself. The BC-250's Mesa driver exposes full hardware
# OpenGL 4.6 on gfx1013 (radeonsi/ACO), so Java Edition runs natively — no
# Zink/translation layer needed.
#
# Run as root ON THE BOX:  sudo bash install-minecraft.sh
# Optional: MINECRAFT_DEB=/path/to/Minecraft.deb to install a local file.
set -euo pipefail
USER_NAME="${SKILLFISH_USER:-${SUDO_USER:-skillfish}}"
DEB_URL="https://launcher.mojang.com/download/Minecraft.deb"

echo ">>> [1/4] Java (backup runtime; the launcher brings its own JRE anyway)"
# Minecraft 1.20.5+ wants Java 21. The launcher downloads the right JRE itself,
# but a system JRE is needed for mod loaders (Prism/Fabric) and does no harm.
JRE=""
for cand in openjdk-21-jre openjdk-22-jre openjdk-23-jre default-jre; do
  if apt-cache show "$cand" >/dev/null 2>&1; then JRE="$cand"; break; fi
done
if [ -n "$JRE" ]; then
  apt-get update -qq || true
  DEBIAN_FRONTEND=noninteractive apt-get install -y "$JRE" || echo "  (system Java not installed: the launcher will use its own JRE)"
else
  echo "  (no JRE package found in apt: the launcher will use its own JRE)"
fi

echo ">>> [2/4] official Mojang launcher"
if [ -n "${MINECRAFT_DEB:-}" ]; then
  ORIG="$MINECRAFT_DEB"
else
  TMP="$(mktemp -d)"; ORIG="$TMP/Minecraft.deb"
  echo "    downloading: $DEB_URL"
  curl -L --fail --retry 3 -o "$ORIG" "$DEB_URL"
fi
echo "    size: $(du -h "$ORIG" | cut -f1)"

# The Mojang .deb (2.1.x) declares dependencies with LEGACY NAMES that no longer
# exist on Debian sid: `libgdk-pixbuf2.0-0` (now `libgdk-pixbuf-2.0-0`) and
# `default-jre`. The actual libraries/JRE are there - only the control file is
# old - so we repackage it, mapping the names to the current packages.
echo "    fixing the legacy dependencies for Debian sid"
WRK="$(mktemp -d)"; dpkg-deb -R "$ORIG" "$WRK"
sed -i -E \
  -e 's/\bdefault-jre\b/openjdk-21-jre | default-jre/' \
  -e 's/\blibgdk-pixbuf2\.0-0\b/libgdk-pixbuf-2.0-0/g' \
  -e 's/^(Version: .*)$/\1+skillfish1/' \
  "$WRK/DEBIAN/control"
DEB="$(dirname "$ORIG")/minecraft-launcher_skillfish.deb"
dpkg-deb --root-owner-group --build "$WRK" "$DEB" >/dev/null

echo ">>> [3/4] installing (apt resolves the other dependencies)"
DEBIAN_FRONTEND=noninteractive apt-get install -y "$DEB"

echo ">>> [4/4] check"
BIN="$(command -v minecraft-launcher || echo /opt/minecraft-launcher/minecraft-launcher)"
if [ -x "$BIN" ]; then
  echo "    launcher: $BIN"
  # GL sanity (native path, no Zink)
  echo "    OpenGL: $(sudo -u "$USER_NAME" glxinfo -B 2>/dev/null | grep -m1 'OpenGL renderer' || echo 'glxinfo missing')"
else
  echo "FATAL: launcher not installed" >&2; exit 1
fi

cat <<EOF

=========================================================================
 Minecraft: Java Edition (official) installed.

 Start it from the menu (Games -> Minecraft Launcher) or with:  minecraft-launcher
 At the first start sign in with YOUR Microsoft/Mojang account: the launcher
 downloads the game. The BC-250 GPU offers native OpenGL 4.6, so it runs
 without a translation layer.

 Performance tip (optional, later): Fabric + Sodium raise the FPS a lot
 compared with vanilla Minecraft.
=========================================================================
EOF

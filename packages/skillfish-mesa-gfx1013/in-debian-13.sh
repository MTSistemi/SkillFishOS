#!/bin/bash
# Build and package our Mesa inside Debian 13, on a sid machine. Run as root:
#
#     in-debian-13.sh <package version> <mesa version> [llvm]     e.g. 26.12.8 26.3.4
#
# A build made on sid asks for the glibc of sid and apt refuses it on Debian 13; one
# made on Debian 13 runs on both. The package ends up in $WORK.
#
# $WORK (default /home/dev) holds the sources as build-mesa.sh wants them,
# mesa-fsr4-src and bc250-fsr4, and keeps the Debian 13 tree between two builds:
# making it takes about ten minutes, updating it a few seconds.
set -eu
PKG=${1:?package version}; MESA=${2:?Mesa version}; LLVM=${3:-22}
WORK=${WORK:-/home/dev}
HERE=$(cd "$(dirname "$0")" && pwd)
TREE=$WORK/trixie                # the system
HOUSE=$WORK/tx-home              # the home inside it: sources, build, package
export LC_ALL=C DEBIAN_FRONTEND=noninteractive
[ "$(id -u)" = 0 ] || { echo "run it as root" >&2; exit 1; }
git -c safe.directory='*' -C "$WORK/mesa-fsr4-src" rev-parse -q --verify "mesa-$MESA^{commit}" >/dev/null || {
    echo "no tag mesa-$MESA in $WORK/mesa-fsr4-src: git fetch --tags first" >&2; exit 1; }
for c in debootstrap systemd-nspawn; do
    command -v $c >/dev/null || { echo "$c is missing: apt install debootstrap systemd-container" >&2; exit 1; }
done
inside() {
    systemd-nspawn -q -D "$TREE" --bind="$HOUSE:/root/build" --setenv=HOME=/root/build \
        --setenv=DEBIAN_FRONTEND=noninteractive --setenv=LC_ALL=C.UTF-8 "$@"
}

echo "=== the Debian 13 tree"
mkdir -p "$HOUSE"
[ -x "$TREE/usr/bin/apt" ] || debootstrap --variant=minbase --include=ca-certificates trixie "$TREE" http://deb.debian.org/debian
cat > "$TREE/etc/apt/sources.list" <<'L'
deb http://deb.debian.org/debian trixie main contrib
deb http://deb.debian.org/debian trixie-updates main contrib
deb http://security.debian.org/debian-security trixie-security main
deb http://deb.debian.org/debian trixie-backports main contrib
deb-src http://deb.debian.org/debian trixie-backports main
L
inside apt-get -qq update
inside apt-get -y -qq --no-install-recommends upgrade
inside apt-get -y -qq --no-install-recommends -t trixie-backports build-dep mesa
inside apt-get -y -qq --no-install-recommends install "llvm-$LLVM-dev" dpkg-dev git ccache python3 file
# Mesa wants a newer libdrm and newer Wayland protocols than Debian 13 and its
# backports have. Those of sid install there as they are (they ask for glibc 2.38).
SID="wayland-protocols libdrm-dev libdrm2 libdrm-common libdrm-amdgpu1 libdrm-radeon1 libdrm-nouveau2 libdrm-intel1 libdrm-freedreno1"
rm -rf "$TREE/var/tmp/sid"; install -d -m 777 "$TREE/var/tmp/sid"
(cd "$TREE/var/tmp/sid" && apt-get -qq download $SID)
inside bash -c 'apt-get -y -qq --no-install-recommends install /var/tmp/sid/*.deb'

echo "=== sources"
[ -d "$HOUSE/mesa-fsr4-src" ] || git -c safe.directory='*' clone -q --no-checkout "$WORK/mesa-fsr4-src" "$HOUSE/mesa-fsr4-src"
git -c safe.directory='*' -C "$HOUSE/mesa-fsr4-src" fetch -q --tags origin
rm -rf "$HOUSE/bc250-fsr4" "$HOUSE/recipe"
cp -a "$WORK/bc250-fsr4" "$HOUSE/bc250-fsr4"
cp -a "$HERE" "$HOUSE/recipe"
chown -R root: "$HOUSE"

inside git config --global --replace-all safe.directory '*'
inside bash /root/build/recipe/build-mesa.sh "$MESA" "$LLVM"
inside bash /root/build/recipe/package-mesa.sh "$PKG" "$MESA" "$LLVM"
DEB=skillfish-mesa-gfx1013_${PKG}_amd64.deb
cp "$HOUSE/$DEB" "$WORK/"
chown --reference="$WORK" "$WORK/$DEB"
echo "=== $WORK/$DEB"

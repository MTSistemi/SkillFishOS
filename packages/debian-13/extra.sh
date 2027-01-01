#!/bin/bash
# The packages of Debian that SkillFishOS needs and Debian 13 does not have, for
# our own archive. Run as root on a sid machine:
#
#     extra.sh <output folder> [libdrm] [ttyd] [calamares]      (all of them by default)
#
# libdrm     our Mesa asks for 2.4.133 when it starts, Debian 13 has 2.4.124 and the
#            backports have none. The packages of sid ask for glibc 2.38 and install on
#            Debian 13 as they are, 64 and 32 bit.
# ttyd       the terminal of the Remote Manager. Only in testing and sid, where it is
#            built against OpenSSL 4: rebuilt here, from the source of Debian.
# calamares  the installer of the image. Debian 13 has 3.3, and our settings are written
#            and tried for 3.4: rebuilt here, from the source of Debian.
#
# The rebuilt ones have a number lower than any later version of Debian, so that one
# wins. They are made in $WORK/trixie-plain (default /home/dev), a Debian 13 without
# backports, made if missing: what it builds installs with and without them.
set -eu
OUT=$(realpath -m "${1:?output folder}"); shift
TREE=${WORK:-/home/dev}/trixie-plain
export LC_ALL=C DEBIAN_FRONTEND=noninteractive
[ "$(id -u)" = 0 ] || { echo "run it as root" >&2; exit 1; }
inside() { systemd-nspawn -q -D "$TREE" --setenv=DEBIAN_FRONTEND=noninteractive --setenv=LC_ALL=C.UTF-8 "$@"; }
mkdir -p "$OUT"

make_libdrm() {
    local tmp d p need
    tmp=$(mktemp -d); chmod 755 "$tmp"
    for p in libdrm2 libdrm-common libdrm-amdgpu1 libdrm-radeon1 libdrm-nouveau2 libdrm-intel1 libdrm-freedreno1; do
        (cd "$tmp" && apt-get -qq -o APT::Sandbox::User=root download "$p")
        [ "$p" = libdrm-common ] || (cd "$tmp" && apt-get -qq -o APT::Sandbox::User=root download "$p:i386") || echo "no 32 bit $p in sid"
    done
    for d in "$tmp"/*.deb; do
        need=$(dpkg-deb -f "$d" Depends | grep -oE 'libc6 \(>= [0-9.]+' | grep -oE '[0-9.]+$' || true)
        if [ -n "$need" ] && dpkg --compare-versions "$need" gt 2.41; then
            echo "$(basename "$d") wants glibc $need, newer than Debian 13: rebuild it" >&2; exit 1
        fi
    done
    mv "$tmp"/*.deb "$OUT"/; rmdir "$tmp"
}

# rebuild <source package> <shell commands for its source folder>
rebuild() {
    [ -x "$TREE/usr/bin/apt" ] || debootstrap --variant=buildd --include=ca-certificates,tzdata trixie "$TREE" http://deb.debian.org/debian >/dev/null
    # sources only: no package of sid can be installed through this line
    echo "deb-src http://deb.debian.org/debian sid main" > "$TREE/etc/apt/sources.list.d/sid-src.list"
    rm -rf "$TREE/var/tmp/$1"; install -d "$TREE/var/tmp/$1"
    printf '%s\n' "$2" > "$TREE/var/tmp/$1/changes.sh"
    inside bash -ec '
        cd "/var/tmp/$1"; APT="apt-get -qq -o APT::Sandbox::User=root"
        $APT update
        $APT --download-only source "$1"
        dpkg-source -x "$1"_*.dsc src >/dev/null 2>&1; cd src
        sed -i "s/debhelper-compat (= 14)/debhelper-compat (= 13)/" debian/control
        . ../changes.sh
        $APT -y --no-install-recommends build-dep ./ >../deps.log 2>&1 || { tail -30 ../deps.log; exit 1; }
        v=$(dpkg-parsechangelog -S Version)~skf13+1
        { printf "%s (%s) trixie; urgency=medium\n\n  * Rebuild for SkillFishOS on Debian 13.\n\n -- SkillFishOS <info@skillfishos.com>  %s\n\n" "$1" "$v" "$(date -R)"
          cat debian/changelog; } > ../changelog.new
        mv ../changelog.new debian/changelog
        DEB_BUILD_OPTIONS="nocheck parallel=$(nproc)" dpkg-buildpackage -b -uc -us >../build.log 2>&1 || { tail -30 ../build.log; exit 1; }
    ' _ "$1"
    find "$TREE/var/tmp/$1" -maxdepth 1 -name '*.deb' ! -name '*-dbgsym_*' -exec mv -t "$OUT" {} +
}

make_ttyd() {
    # The page of the terminal needs a newer node-xterm than Debian 13 has: the one ready
    # in the source, with the patches of Debian applied, is used instead. And debhelper 14
    # adds the libraries to Depends on its own, 13 wants to be told.
    rebuild ttyd '
sed -i "/^execute_before_dh_auto_build:/,\$ d; /rm -f src\/html.h/d" debian/rules
sed -i -E "/^ (node-|nodejs|ts-node|webpack|libjs-filesaver)/d" debian/control
sed -i "s/^ libwebsockets-evlib-uv,/&\n \${shlibs:Depends},/" debian/control'
    dpkg-deb -f "$OUT"/ttyd_*.deb Depends | grep -q libjson-c5 || { echo "ttyd without its libraries in Depends" >&2; exit 1; }
}

make_calamares() {
    # The tool that finds the QML modules is older in Debian 13 and does not know these
    # lists: the modules are those the package of sid depends on.
    rebuild calamares '
sed -i "/dh-sequence-qmldeps/d" debian/control; rm debian/calamares.qmlfiles debian/qmldeps.overrides
qml=$(printf ", qml6-module-%s" org-kde-kirigami qt5compat-graphicaleffects qtlocation qtpositioning qtqml-xmllistmodel qtquick qtquick-controls qtquick-layouts qtquick-window)
sed -i "s/^Depends: os-prober$/Depends: os-prober, \${shlibs:Depends}, \${misc:Depends}$qml/" debian/control'
    dpkg-deb -f "$OUT"/calamares_*.deb Depends | grep -q libkpmcore || { echo "calamares without its libraries in Depends" >&2; exit 1; }
}

[ $# -gt 0 ] || set -- libdrm ttyd calamares
for what; do
    echo "=== $what"
    "make_$what"
done
ls -l "$OUT"

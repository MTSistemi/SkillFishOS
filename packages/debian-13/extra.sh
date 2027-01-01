#!/bin/bash
# The packages of Debian that SkillFishOS needs and Debian 13 does not have, for
# our own archive. Run as root on a sid machine:
#
#     extra.sh <output folder>
#
# ttyd    the terminal of the Remote Manager. Only in testing and sid, where it is
#         built against OpenSSL 4: rebuilt here, from the source of Debian.
# libdrm  our Mesa asks for 2.4.133 when it starts, Debian 13 has 2.4.124 and the
#         backports have none. The packages of sid ask for glibc 2.38 and install on
#         Debian 13 as they are, 64 and 32 bit.
#
# $WORK (default /home/dev) is where packages/skillfish-mesa-gfx1013/in-debian-13.sh
# keeps its Debian 13 tree; the same tree is used here, and made if missing.
set -eu
OUT=$(realpath -m "${1:?output folder}"); TREE=${WORK:-/home/dev}/trixie
export LC_ALL=C DEBIAN_FRONTEND=noninteractive
[ "$(id -u)" = 0 ] || { echo "run it as root" >&2; exit 1; }
inside() { systemd-nspawn -q -D "$TREE" --setenv=DEBIAN_FRONTEND=noninteractive --setenv=LC_ALL=C.UTF-8 "$@"; }
mkdir -p "$OUT"

echo "=== libdrm, from sid"
tmp=$(mktemp -d); chmod 755 "$tmp"
LIBDRM="libdrm2 libdrm-common libdrm-amdgpu1 libdrm-radeon1 libdrm-nouveau2 libdrm-intel1 libdrm-freedreno1"
(cd "$tmp" && for p in $LIBDRM; do
    apt-get -qq -o APT::Sandbox::User=root download "$p"
    [ "$p" = libdrm-common ] || apt-get -qq -o APT::Sandbox::User=root download "$p:i386" || echo "no 32 bit $p in sid"
done)
for d in "$tmp"/*.deb; do
    need=$(dpkg-deb -f "$d" Depends | grep -oE 'libc6 \(>= [0-9.]+' | grep -oE '[0-9.]+$' || true)
    if [ -n "$need" ] && dpkg --compare-versions "$need" gt 2.41; then
        echo "$(basename "$d") wants glibc $need, newer than Debian 13: rebuild it like ttyd" >&2; exit 1
    fi
done
mv "$tmp"/*.deb "$OUT"/

echo "=== ttyd, rebuilt"
[ -x "$TREE/usr/bin/apt" ] || debootstrap --variant=minbase --include=ca-certificates trixie "$TREE" http://deb.debian.org/debian
rm -rf "$TREE/var/tmp/ttyd"; install -d -m 777 "$TREE/var/tmp/ttyd"
rmdir "$tmp"
# sources only: no package of sid can be installed through this line
echo "deb-src http://deb.debian.org/debian sid main" > "$TREE/etc/apt/sources.list.d/sid-src.list"
inside bash -ec '
    apt-get -qq update
    apt-get -y -qq --no-install-recommends install dpkg-dev >/dev/null
    cd /var/tmp/ttyd
    apt-get -qq --download-only source ttyd
    dpkg-source -x ttyd_*.dsc src >/dev/null; cd src
    # the page of the terminal needs a newer node-xterm than Debian 13 has: the one
    # ready in the source, with the patches of Debian applied, is used instead
    sed -i "/^execute_before_dh_auto_build:/,\$ d; /rm -f src\/html.h/d" debian/rules
    sed -i -E "/^ (node-|nodejs|ts-node|webpack|libjs-filesaver)/d; s/debhelper-compat \(= 14\)/debhelper-compat (= 13)/" debian/control
    # debhelper 14 adds the libraries to Depends on its own, 13 wants to be told
    sed -i "s/^ libwebsockets-evlib-uv,/&\n \${shlibs:Depends},/" debian/control
    apt-get -y -qq --no-install-recommends build-dep ./ >/dev/null
    # lower than any later version of Debian, so that one wins
    v=$(dpkg-parsechangelog -S Version)~skf13+1
    { printf "ttyd (%s) trixie; urgency=medium\n\n  * Rebuild for SkillFishOS on Debian 13.\n\n -- SkillFishOS <info@skillfishos.com>  %s\n\n" "$v" "$(date -R)"
      cat debian/changelog; } > ../changelog.new
    mv ../changelog.new debian/changelog
    dpkg-buildpackage -b -uc -us -j"$(nproc)" >../build.log 2>&1 || { tail -30 ../build.log; exit 1; }'
mv "$TREE"/var/tmp/ttyd/ttyd_*.deb "$OUT"/
dpkg-deb -f "$OUT"/ttyd_*.deb Depends | grep -q libjson-c5 || { echo "ttyd without its libraries in Depends" >&2; exit 1; }
ls -l "$OUT"

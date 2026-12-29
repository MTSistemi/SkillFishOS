#!/bin/bash
# Put the snippets of this folder in the maintainer scripts of one package.
#   apply.sh <package> <build folder of that package>
# build-debs-ci.sh calls it for every package just before dpkg-deb; the tests call
# it on a small one.
set -euo pipefail
PKG="$1"; DIR="$2"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

add() { # add <script> <snippet> [files]: after "set -e", creating the script if needed
  local s="$DIR/DEBIAN/$1" t
  [ -f "$s" ] || printf '#!/bin/sh\nset -e\nexit 0\n' > "$s"
  grep -qx 'set -e' "$s" || { echo "FATAL: no 'set -e' line in $s" >&2; exit 1; }
  t=$(mktemp)
  sed -e "s|@PKG@|$PKG|g" -e "s|@FILES@|${3:-}|g" "$HERE/$2" > "$t"
  sed -i "0,/^set -e\$/{/^set -e\$/r $t
}" "$s"
  rm -f "$t"
  chmod 0755 "$s"
  sh -n "$s"
}

# The settings a person may want to change. Not here: our own units (drop-ins are
# made for that), what is copied into new homes, the version files, the mirror
# list, which a timer rewrites.
FILES=""
if [ -d "$DIR/etc" ]; then
  FILES=$(cd "$DIR" && find etc -type f \
    ! -path 'etc/systemd/system/*' ! -path 'etc/systemd/user/*' ! -path 'etc/skel/*' \
    ! -path 'etc/kernel/*' ! -path 'etc/xdg/*' ! -path 'etc/dkms/*' ! -path 'etc/apt/mirrors/*' \
    ! -name lsb-release ! -name issue ! -name issue.net | LC_ALL=C sort | tr '\n' ' ' | sed 's/ $//')
fi
if [ -n "$FILES" ]; then
  add preinst etc-keep.preinst.sh "$FILES"
  add postinst etc-keep.postinst.sh "$FILES"
fi
if [ -f "$DIR/DEBIAN/postinst" ] && grep -q '\bsf_\(enable\|start\) ' "$DIR/DEBIAN/postinst"; then
  add postinst enable-units.sh
fi

#!/bin/bash
# Do our packages fit this Debian? Run as root in a throw-away container:
#
#     scripts/check-debian.sh <folder with the .deb files>
#
# For each package apt works out a real installation, without doing it, from
# Debian plus the folder plus our published archive. Then the Control Center is
# opened from its package, every section, with the Qt and the Python of this
# Debian. A package listed in KNOWN is reported and does not fail the run; one
# listed there that installs again does, so the list cannot grow old.
set -u
DEBS=$(realpath "${1:?folder with the .deb files}")
ROOT=$(cd "$(dirname "$0")/.." && pwd)
# package=why it cannot be installed here yet
KNOWN="${KNOWN-skillfish-audio-dolby=built for WirePlumber 0.5.21}"
export DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8

work=$(mktemp -d); chmod 755 "$work"
cp "$DEBS"/*.deb "$work"/ && (cd "$work" && apt-ftparchive packages . > Packages) || exit 2
echo "deb [trusted=yes] file:$work ./" > /etc/apt/sources.list.d/zz-built-here.list
printf 'Package: *\nPin: origin ""\nPin-Priority: 1001\n' > /etc/apt/preferences.d/zz-built-here
install -D -m 0644 "$ROOT/repo-server/keyring/skillfishos-archive-keyring.asc" /usr/share/keyrings/skillfishos-archive-keyring.asc
sed 's#^Signed-By:.*#Signed-By: /usr/share/keyrings/skillfishos-archive-keyring.asc#' \
  "$ROOT/system/etc/apt/sources.list.d/skillfishos.sources" > /etc/apt/sources.list.d/skillfishos.sources
[ -d /etc/apt/mirrors ] || cp -r "$ROOT/system/etc/apt/mirrors" /etc/apt/mirrors
dpkg --add-architecture i386
apt-get -qq update || exit 2

. /etc/os-release; echo "== $PRETTY_NAME"
bad=0
for deb in "$work"/*.deb; do
  p=$(dpkg-deb -f "$deb" Package)
  why=$(printf '%s\n' "$KNOWN" | sed -n "s/^$p=//p")
  if out=$(apt-get -s install --no-install-recommends "$p" 2>&1); then
    if [ -n "$why" ]; then echo "KNOWN no more   $p installs: take it off the list"; bad=1
    else echo "installs        $p ($(grep -c '^Inst' <<<"$out") packages)"; fi
  elif [ -n "$why" ]; then echo "known           $p: $why"
  else echo "DOES NOT FIT    $p"; grep -E "Depends:|Conflicts:|Breaks:|Unable|but it" <<<"$out" | sed 's/^/                  /'; bad=1; fi
done

echo "== the Control Center, from its package"
for p in skillfish-control-center skillfish-base; do dpkg-deb -x "$work/${p}"_*.deb "$work/tree"; done
mkdir -p /usr/share/skillfish && cp -a "$work/tree/usr/share/skillfish/." /usr/share/skillfish/
cat > "$work/sections.py" <<'P'
import os
import sys
sys.path[:0] = ["/usr/share/skillfish/control-center", "/usr/share/skillfish"]
from PyQt6.QtCore import PYQT_VERSION_STR, QT_VERSION_STR
from PyQt6.QtWidgets import QApplication
app = QApplication([])
from sfcc import style, window
style.applica(app)
w = window.Finestra("stato", None)
bad = 0
for s in window.SEZIONI:
    w.mostra(s[0])
    app.processEvents()
    page = type(w.pagine[s[0]])
    if page.__name__ != "Pagina":
        bad += 1
        print("DOES NOT OPEN   " + s[0])
print("%d sections, %d errors (Python %s, Qt %s, PyQt %s)" % (
    len(window.SEZIONI), bad, sys.version.split()[0], QT_VERSION_STR, PYQT_VERSION_STR), flush=True)
os._exit(bad)
P
runuser -u nobody -- env HOME="$(mktemp -d -p /tmp)" QT_QPA_PLATFORM=offscreen timeout 120 python3 "$work/sections.py" || bad=1
rm -r "$work"
exit $bad

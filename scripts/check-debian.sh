(cd "$work" && apt-ftparchive packages . > Packages &&
  apt-ftparchive -o APT::FTPArchive::Release::Label=built-here release . > ../release.$$ && mv ../release.$$ Release) || exit 2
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
KNOWN="${KNOWN-skillfish-mesa-gfx1013=the published one is built on sid (glibc 2.43); the next one wants libdrm 2.4.133, which is not in Debian 13}"
export DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8

work=$(mktemp -d); chmod 755 "$work"
cp "$DEBS"/*.deb "$work"/ && (cd "$work" && apt-ftparchive packages . > Packages &&
  apt-ftparchive -o APT::FTPArchive::Release::Label=built-here release . > /tmp/Release.here && mv /tmp/Release.here Release) || exit 2
echo "deb [trusted=yes] file:$work ./" > /etc/apt/sources.list.d/zz-built-here.list
# by label: the mirror list of our archive has an empty origin too, and the published
# packages, with a higher number, were the ones looked at
printf 'Package: *\nPin: release l=built-here\nPin-Priority: 1001\n' > /etc/apt/preferences.d/zz-built-here
install -D -m 0644 "$ROOT/repo-server/keyring/skillfishos-archive-keyring.asc" /usr/share/keyrings/skillfishos-archive-keyring.asc
sed 's#^Signed-By:.*#Signed-By: /usr/share/keyrings/skillfishos-archive-keyring.asc#' \
  "$ROOT/system/etc/apt/sources.list.d/skillfishos.sources" > /etc/apt/sources.list.d/skillfishos.sources
[ -d /etc/apt/mirrors ] || cp -r "$ROOT/system/etc/apt/mirrors" /etc/apt/mirrors
. /etc/os-release
# gamescope is only in the backports, and in contrib; the priorities are those we ship
cp "$ROOT/system/etc/apt/preferences.d/skillfishos-backports.pref" /etc/apt/preferences.d/
echo "deb http://deb.debian.org/debian $VERSION_CODENAME-backports main contrib non-free non-free-firmware" > /etc/apt/sources.list.d/backports.list
# the container has only main, the images all of Debian
for f in /etc/apt/sources.list /etc/apt/sources.list.d/debian.sources; do
  [ ! -f "$f" ] || sed -i -E "s/^(Components:|deb .*) main$/\1 main contrib non-free non-free-firmware/" "$f"
done
dpkg --add-architecture i386
apt-get -qq update || exit 2

echo "== $PRETTY_NAME"
bad=0
for deb in "$work"/*.deb; do
  p=$(dpkg-deb -f "$deb" Package)
  v=$(apt-cache policy "$p" | sed -n "s/^  Candidate: //p")
  [ "$v" = "$(dpkg-deb -f "$deb" Version)" ] || { echo "NOT OURS        $p: apt would take $v"; bad=1; }
done
fit() {
  p=$1
  why=$(printf '%s\n' "$KNOWN" | sed -n "s/^$p=//p")
  if out=$(apt-get -s install --no-install-recommends "$p" 2>&1); then
    [ -z "$why" ] || { echo "KNOWN no more   $p installs: take it off the list"; return 1; }
    echo "installs        $p ($(grep -c '^Inst' <<<"$out") packages)"
  elif [ -n "$why" ]; then echo "known           $p: $why"
  else echo "DOES NOT FIT    $p"; grep -E "Depends:|Conflicts:|Breaks:|Unable|but it" <<<"$out" | sed 's/^/                  /'; return 1; fi
}
export -f fit; export KNOWN
# the ones built here, then those built by hand that live in our archive
BY_HAND="skillfish-mesa-gfx1013 skillfish-vf-governor skillfish-vaapi-encoder skillfish-vkpeak"
{ for deb in "$work"/*.deb; do dpkg-deb -f "$deb" Package; done; printf '%s\n' $BY_HAND skillfishos-kernel
} | xargs -P 4 -I{} bash -c 'fit "$1"' _ {} || bad=1


echo "== the packages of the two images"
# what iso/build.sh wants in our archive (packages/debian-13/extra.sh makes them)
OURS=$(sed -n "s/^for ATTESO in \(ttyd .*\); do/\1/p" "$ROOT/iso/build.sh")
later="$(printf '%s\n' "$KNOWN" | cut -d= -f1) $OURS"
names() { # names <list that stays out>
  for l in "$ROOT"/iso/config/package-lists/*.list.chroot; do
    [ "${l##*/}" = "$1" ] || sed 's/#.*//' "$l" | tr -s ' \t' '\n'
  done | grep . | grep -vxF "$(tr ' ' '\n' <<<"$later")" | sort -u
}
for image in "BC-250 31-hardware-pc.list.chroot" "PC 30-hardware-bc250.list.chroot"; do
  if out=$(apt-get -s install --no-install-recommends $(names "${image#* }") 2>&1); then
    echo "installs        ${image%% *}: $(grep -c '^Inst' <<<"$out") packages"
  else echo "DOES NOT FIT    the list of the image for ${image%% *}"; grep -E "^E:|Depends:|Conflicts:|Unable" <<<"$out" | sed 's/^/                  /'; bad=1; fi
done
echo "== what we ship already compiled, against the libraries of this Debian"
mkdir "$work/hand" && chmod 777 "$work/hand" && (cd "$work/hand" && apt-get -qq download $BY_HAND) || bad=1
for deb in "$work"/*.deb "$work"/hand/*.deb; do 
  grep -q "^$(dpkg-deb -f "$deb" Package)=" <<<"$KNOWN" || dpkg-deb -x "$deb" "$work/tree"
done
n=0
while IFS= read -r -d '' f; do
  head -c 4 "$f" | grep -qa "^.ELF" || continue
  n=$((n + 1))
  new=$(ldd "$f" 2>&1 | grep -oE "version .[A-Z]+_[0-9.]+' not found" | sort -u | tr '\n' ' ')
  [ -z "$new" ] || { echo "TOO NEW         ${f#"$work/tree"}: $new"; bad=1; }
done < <(find "$work/tree" -type f -size +3k ! -name '*.png' ! -name '*.svg' ! -name '*.json' -print0)
echo "$n programs and libraries looked at"

echo "== the Dolby output and the WirePlumber of this Debian"
(cd "$work/hand" && apt-get -qq download wireplumber && dpkg-deb -x wireplumber_*.deb "$work/wp")
cp -a "$work/tree/usr/share/skillfish-audio-dolby" "$work/wp/usr/share/"
if DOLBY_ROOT="$work/wp" sh "$work/tree/usr/lib/skillfish/skillfish-dolby-select"; then
  DOLBY_ROOT="$work/wp" sh "$work/tree/usr/lib/skillfish/skillfish-dolby-select" --status || {
    echo "NO SCRIPT        for $(cd "$work/hand" && ls wireplumber_*.deb): see CHANGES.SkillFishOS"; bad=1; }
else bad=1; fi

echo "== the Control Center, from its package"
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

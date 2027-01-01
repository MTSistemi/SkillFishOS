#!/bin/bash
# Does an update from the published release to the packages built here go through,
# for somebody who runs "apt full-upgrade" and answers nothing? Run as root in a
# throw-away container of the Debian the users have:
#
#     scripts/check-upgrade.sh <folder with the .deb files>
#
# The published packages are installed for real, then updated, installed a second
# time and removed. What has to hold: no question and no error at any step, every
# file on the disk is the one of the package, a setting changed by hand stays, and
# a service that was switched on or off is found as it was left.
set -u
DEBS=$(realpath "${1:?folder with the .deb files}")
ROOT=$(cd "$(dirname "$0")/.." && pwd)
export DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8
bad=0
fail() { echo "WRONG           $*"; bad=1; }

log=$(mktemp -d)
apt_() { # apt_ <name of the step> <arguments>: no answers and no output, unless it goes wrong
  local name=$1; shift
  if apt-get -y -q --no-install-recommends "$@" > "$log/$name" 2>&1 < /dev/null; then
    echo "ok              $name ($(grep -cE '^(Setting up|Removing|Purging) ' "$log/$name") steps)"
  else fail "$name"; grep -vE '^(Get|Selecting|Preparing|Unpacking|Setting up|Processing)' "$log/$name" | tail -40 | sed 's/^/                  /'; fi
  # what a script of ours let out on the way, even when it went on
  grep -nE "skillfish.*(Traceback|command not found|No such file|syntax error|Permission denied)|^(sed|grep|cp|mv|ln|install|chown|chmod|rm|cat|python3): |line [0-9]+: " \
    "$log/$name" | sort -u | head -20 | sed 's/^/  said           /'
}

install -D -m 0644 "$ROOT/repo-server/keyring/skillfishos-archive-keyring.asc" /usr/share/keyrings/skillfishos-archive-keyring.asc
echo "deb [signed-by=/usr/share/keyrings/skillfishos-archive-keyring.asc] https://mtsistemi.github.io/SkillFishOS/ aetherium main" \
  > /etc/apt/sources.list.d/zz-published.list
for f in /etc/apt/sources.list /etc/apt/sources.list.d/debian.sources; do
  [ ! -f "$f" ] || sed -i -E "s/^(Components:|deb .*) main$/\1 main contrib non-free non-free-firmware/" "$f"
done
dpkg --add-architecture i386
apt-get -qq update || exit 2
. /etc/os-release; echo "== $PRETTY_NAME"

# the packages of the release that are built here, as published
ours=()
for deb in "$DEBS"/*.deb; do
  p=$(dpkg-deb -f "$deb" Package)
  if ! apt-cache show "$p" > /dev/null 2>&1; then echo "new             $p"
  # Debian goes on: a published package may no longer fit, and that is what the update is for
  elif ! why=$(apt-get -s --no-install-recommends install "$p" 2>&1); then
    echo "not any more    $p: $(grep -m1 -oE 'Depends .*' <<< "$why")"
  else ours+=("$p"); fi
done
id player > /dev/null 2>&1 || useradd -m -s /bin/bash player
echo "== the published release"
apt_ install install "${ours[@]}"; [ $bad = 0 ] || exit 1
dpkg-query -W -f '${Version}\n' "${ours[@]}" | sort | uniq -c | sort -rn | head -3

units() { for u in $(dpkg -L "${ours[@]}" 2> /dev/null | sed -n 's#^\(/usr\)\?/lib/systemd/system/\([^/]*\.\(service\|timer\|path\|socket\)\)$#\2#p' | sort -u); do
  printf '%s %s\n' "$u" "$(systemctl is-enabled "$u" 2> /dev/null)"; done; }
# the files that are kept when changed: the others are ours, see scripts/deb-snippets/apply.sh
mine() { dpkg -L "${ours[@]}" 2> /dev/null | grep '^/etc/' | grep -vE '^/etc/(systemd/(system|user)|skel|kernel|xdg|dkms|apt/mirrors)/|/(lsb-release|issue|issue\.net)$' \
  | while read -r f; do [ -f "$f" ] && [ ! -L "$f" ] && echo "$f"; done | sort -u; }

# what somebody did by hand: a comment in every second file of settings, one service off, one on
n=0; changed=()
while read -r f; do
  n=$((n + 1)); [ $((n % 2)) = 0 ] && grep -Iq . "$f" && [[ $f != *.json ]] || continue
  echo "# changed by hand" >> "$f"; changed+=("$f")
done < <(mine)
off=$(units | awk '$2 == "enabled" { print $1; exit }'); on=$(units | awk '$2 == "disabled" && /service$/ { print $1; exit }')
[ -z "$off" ] || systemctl -q disable "$off" 2> /dev/null; [ -z "$on" ] || systemctl -q enable "$on" 2> /dev/null
units > "$log/units.before"
echo "by hand         ${#changed[@]} files of $n, $off off, $on on"

echo "== the update"
work=$(mktemp -d); chmod 755 "$work"; cp "$DEBS"/*.deb "$work"/
(cd "$work" && apt-ftparchive packages . > Packages && apt-ftparchive -o APT::FTPArchive::Release::Label=built-here release . > ../rel.$$ && mv ../rel.$$ Release) || exit 2
echo "deb [trusted=yes] file:$work ./" > /etc/apt/sources.list.d/zz-built-here.list
printf 'Package: *\nPin: release l=built-here\nPin-Priority: 1001\n' > /etc/apt/preferences.d/zz-built-here
apt-get -qq update || exit 2
# the files nobody touched must not raise a question: only the changed ones are kept as they are
apt_ simulate -s full-upgrade
grep '^Remv' "$log/simulate" | sed 's/^/  goes away      /'
apt_ update -o Dpkg::Options::=--force-confold full-upgrade
for p in "${ours[@]}"; do
  deb=$(ls "$work/${p}"_*.deb); v=$(dpkg-query -W -f '${db:Status-Status} ${Version}' "$p" 2> /dev/null)
  [ "$v" = "installed $(dpkg-deb -f "$deb" Version)" ] || fail "$p is: $v"
done

looked() { # the state after a step
  [ -z "$(dpkg --audit)" ] || { fail "left halfway:"; dpkg --audit | head; }
  local f; for f in "${changed[@]}"; do grep -q "changed by hand" "$f" 2> /dev/null || { [ -e "$f" ] && fail "$1: a setting was replaced: $f"; }; done
  # the files nobody changed by hand; c: a file of settings
  dpkg -V "${ours[@]}" 2> /dev/null | while read -r flags rest; do
    f=${rest#c }; printf '%s\n' "${changed[@]}" | grep -qxF "$f" || echo "$flags $rest"; done > "$log/differ.$1"
  while read -r line; do fail "$1: not the file of the package: $line"; done < "$log/differ.$1"
  units > "$log/units.$1"
  while read -r u was; do
    now=$(awk -v u="$u" '$1 == u { print $2 }' "$log/units.$1"); [ "$was" = "$now" ] || fail "$1: $u was $was, is ${now:-gone}"
  done < <(grep -E ' (enabled|disabled)$' "$log/units.before")
}
looked update
find /etc -name '*.dpkg-new' -o -name '*.dpkg-dist' | while read -r f; do
  printf '%s\n' "${changed[@]}" | grep -qxF "${f%.dpkg-*}" && continue; echo "$f"; done > "$log/asked"
while read -r f; do fail "a question about a file nobody touched: $f"; done < "$log/asked"

echo "== the same packages once more"
apt_ again -o Dpkg::Options::=--force-confold --reinstall install "${ours[@]}"
looked again

echo "== and away"
apt_ remove --allow-remove-essential purge "${ours[@]}"     # the guard of the desktop is essential
for p in "${ours[@]}"; do
  [ -z "$(dpkg-query -W -f '${db:Status-Status}' "$p" 2> /dev/null | grep -v not-installed)" ] || fail "$p is still there"
done
find /etc -lname '*skillfish*' ! -exec test -e {} \; -print | sed 's/^/  broken link    /'
rm -r "$work"
[ $bad = 0 ] && echo "== fine" || echo "== not fine, the logs are in $log"
exit $bad

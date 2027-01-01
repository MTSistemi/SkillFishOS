#!/bin/bash
# The desktop of a new user, photographed for the manual: a Plasma session of its
# own, without a screen, in a home made from /etc/skel.
#
#     desktop.sh LANG OUTDIR        LANG is it_IT or en_US; the caller is an ordinary user
#
# The session has its own D-Bus and its own runtime directory: the settings and the
# session of whoever uses the board are not touched. KWIN_SCREENSHOT_NO_PERMISSION_CHECKS
# is for this compositor only.
set -u
if [ -z "${DBUS_SESSION_BUS_ADDRESS:-}" ]; then exec dbus-run-session -- "$0" "$@"; fi
lang=$1; out=$2; here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d /tmp/skf-demo-desk-XXXXXX)
trap 'kill $(jobs -p) 2>/dev/null; sleep 1; fusermount3 -u "$work/run/doc" 2>/dev/null; rm -rf "$work"' EXIT
mkdir -p "$out" "$work/run"; chmod 700 "$work/run"; cp -r /etc/skel "$work/home"
export HOME=$work/home XDG_RUNTIME_DIR=$work/run LANG=$lang.UTF-8 LC_ALL=$lang.UTF-8 LANGUAGE=${lang%_*} \
       XDG_CURRENT_DESKTOP=KDE KDE_FULL_SESSION=true KDE_SESSION_VERSION=6 XDG_SESSION_TYPE=wayland \
       XDG_MENU_PREFIX=plasma- XDG_DATA_DIRS=/usr/local/share:/usr/share:/var/lib/snapd/desktop \
       WAYLAND_DISPLAY=skf-desk QT_QPA_PLATFORM=wayland KWIN_SCREENSHOT_NO_PERMISSION_CHECKS=1
/usr/local/bin/skillfish-hud-config "$HOME/.config/conky/skillfish.conf" >/dev/null 2>&1
sed -i "s/\${kernel}/7.4.1-skillfishos/; s/$(uname -r)/7.4.1-skillfishos/" "$HOME/.config/conky/skillfish.conf"
cd "$HOME" || exit 1
kwin_wayland --virtual --width 1600 --height 900 --socket skf-desk --no-lockscreen --xwayland \
    --exit-with-session "$here/desktop-inside.sh $here $out" >"$work/kwin.log" 2>&1 &
wait $! ; grep -h "pictures\|FAILED" "$work/kwin.log"

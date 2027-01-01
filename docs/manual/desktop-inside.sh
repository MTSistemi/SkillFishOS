#!/bin/bash
# What desktop.sh starts inside its session: the desktop, then the pictures.
here=$1; out=$2
dbus-update-activation-environment --all
kbuildsycoca6 >/dev/null 2>&1
plasmashell >/dev/null 2>&1 &
sleep 7
plasma-apply-wallpaperimage /usr/share/wallpapers/SkillFishOS >/dev/null 2>&1
env LANG=C.UTF-8 conky -c "$HOME/.config/conky/skillfish.conf" >/dev/null 2>&1 &
sleep 9
qdbus=$(command -v qdbus6 || command -v qdbus-qt6 || command -v qdbus)
shot() { python3 "$here/desktop_shot.py" "$out/$1.png" || echo "FAILED $1"; }
shot desktop
"$qdbus" org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.activateLauncherMenu >/dev/null
sleep 3
shot desktop-menu
# where things are: the layout is ours and the size of the screen is fixed
case $LANG in it*) ours=690 off=476 ;; *) ours=656 off=458 ;; esac
cat > "$out/marks-desktop.json" <<J
{"desktop": {"size": [1600, 900], "marks": {"@menu": [16, 850, 38, 38], "@hub": [118, 850, 38, 38],
  "@tray": [1366, 852, 108, 34], "@hud": [1330, 2, 268, 232], "@games": [4, 10, 106, 86]}},
 "desktop-menu": {"size": [1600, 900], "marks": {"@ours": [16, $ours, 206, 30], "@off": [$off, 802, 94, 26]}}}
J
echo "desktop: pictures done"
kill $(jobs -p)

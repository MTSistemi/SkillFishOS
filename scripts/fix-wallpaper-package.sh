#!/bin/bash
# Makes the SkillFishOS wallpaper the default one, for real.
#
# THE PROBLEM
# The look-and-feel org.skillfish.steampunk declared:
#     [Wallpaper]
#     Image=/usr/share/skillfish/skillfish-wallpaper.png
# that is, a raw PNG. In that key Plasma expects a wallpaper **package** (a
# folder with metadata.json and contents/images/), not a file: unable to resolve
# it, it falls back to the default Plasma wallpaper.
#
# Result: whoever installs does not see the SkillFishOS wallpaper, neither in
# the live nor in the installed system. It seemed to work on the development
# machine only because it had been set by hand.
#
# Besides, the image belonged to NO package: it sat on the board's disk and got
# into the ISO only because the image is built from the live system. Installing
# skillfish-theme from apt on another machine did not bring it along.
#
# THE FIX
# Create a real wallpaper package in /usr/share/wallpapers/SkillFishOS and point
# the look-and-feel at it. This way the wallpaper also shows up in the Plasma
# chooser, which did not list it before.
set -u

SRC=/usr/share/skillfish/skillfish-wallpaper.png
PKG=/usr/share/wallpapers/SkillFishOS
LNF=/usr/share/plasma/look-and-feel/org.skillfish.steampunk/contents/defaults

[ -f "$SRC" ] || { echo "FATAL: $SRC is missing" >&2; exit 1; }

echo "=== creating the wallpaper package ==="
mkdir -p "$PKG/contents/images" "$PKG/contents/screenshots"

# Plasma picks the image from its name <width>x<height>.png
read -r W H <<EOF
$(python3 - "$SRC" <<'PY' 2>/dev/null || echo "3840 2160"
import struct, sys
d = open(sys.argv[1], 'rb').read(33)
print(struct.unpack('>II', d[16:24])[0], struct.unpack('>II', d[16:24])[1])
PY
)
EOF
echo "  resolution found: ${W}x${H}"

cp -f "$SRC" "$PKG/contents/images/${W}x${H}.png"
cp -f "$SRC" "$PKG/contents/screenshots/${W}x${H}.png"

cat > "$PKG/metadata.json" <<'JSON'
{
    "KPlugin": {
        "Authors": [
            {
                "Name": "SkillFishOS"
            }
        ],
        "Id": "SkillFishOS",
        "License": "CC-BY-SA-4.0",
        "Name": "SkillFishOS",
        "Name[it]": "SkillFishOS",
        "Website": "https://skillfishos.com"
    },
    "X-KDE-PluginInfo-Category": "Wallpaper"
}
JSON

echo "  created $PKG"
find "$PKG" -type f -printf '     %p (%s bytes)\n'

echo
echo "=== pointing the look-and-feel at the package instead of the file ==="
if [ -f "$LNF" ]; then
    [ -f "$LNF.skfbak" ] || cp "$LNF" "$LNF.skfbak"
    if grep -q '^Image=' "$LNF"; then
        sed -i "s|^Image=.*|Image=$PKG|" "$LNF"
    else
        printf '\n[Wallpaper]\nImage=%s\n' "$PKG" >> "$LNF"
    fi
    echo "  it now says:"
    grep -A 1 '\[Wallpaper\]' "$LNF" | sed 's/^/     /'
else
    echo "  WARNING: $LNF is missing"
fi

echo
echo "=== bringing the skel configuration in line too ==="
for f in /etc/skel/.config/plasma-org.kde.plasma.desktop-appletsrc \
         /home/*/.config/plasma-org.kde.plasma.desktop-appletsrc; do
    [ -f "$f" ] || continue
    grep -q 'skillfish-wallpaper.png' "$f" || continue
    echo "     $f (left as it is: the direct path works for those who already have it)"
done
echo
echo "done. The package must be shipped by skillfish-theme, see build-debs-ci.sh"

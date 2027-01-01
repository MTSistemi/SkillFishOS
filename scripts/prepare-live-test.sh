#!/bin/bash
# Tests skillfish-prepara-live in a fake system, without touching anything.
#
# WHY IT EXISTS
# skillfish-prepara-live runs at every boot of the live and decides three things
# that show at once: who logs in and with which graphical session, whether the
# screensaver locks the screen, and whether the install icon is on the desktop.
# A defect in it is not found by reading the code: it is found after three hours
# of ISO build and a test in a virtual machine. This tests it in one minute, on
# the development machine, without booting anything.
#
# The three situations that matter:
#   1. live with the user "user"   - the live-build default
#   2. live with the user "live"   - the one eggs uses
#   3. installed system            - here it must do absolutely nothing
#
# ⚠️ A TRAP OF THE TEST BENCH, not of the script
# The user's home declared in the fake /etc/passwd must be the REAL one inside
# the test bench. In the first draft I had written /home/user, which does not
# exist on the development machine: the script exited at once on
# `[ -d "$CASA" ] || exit 0`, the test said "does nothing" and it looked like a
# serious fault. It was not. It is always worth checking the test before
# believing what it says.
set -u
export LC_ALL=C

QUI="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HOOK="$QUI/iso/config/hooks/normal/0112-live-session-setup.hook.chroot"
BANCO=/tmp/banco-prepara-live
GUASTI=0

[ -f "$HOOK" ] || { echo "cannot find $HOOK"; exit 1; }

# The hook is a generator: the real code is inside a heredoc, and sh -n on the
# wrapper does not even look at it.
rm -rf "$BANCO"; mkdir -p "$BANCO"
sed -n '/^cat > \/usr\/local\/bin\/skillfish-prepara-live/,/^SCR$/p' "$HOOK" \
    | sed '1d;$d' > "$BANCO/originale.sh"

echo "=== generated script: $(wc -l < "$BANCO/originale.sh") lines ==="
sh -n "$BANCO/originale.sh" || { echo "   INVALID SYNTAX"; exit 1; }
echo "   syntax ok"

prova() {   # $1 = name, $2 = fake boot line, $3 = user (empty = none)
    local nome="$1" cmdline="$2" utente="$3"
    local B="$BANCO/$nome"
    rm -rf "$B"
    mkdir -p "$B/proc" "$B/etc/sddm.conf.d" "$B/usr/share/applications" "$B/usr/share/xsessions"
    echo "$cmdline" > "$B/proc/cmdline"

    printf 'root:x:0:0:root:/root:/bin/bash\n' > "$B/etc/passwd"
    if [ -n "$utente" ]; then
        mkdir -p "$B/home/$utente"
        printf '%s:x:1000:1000:Live:%s:/bin/bash\n' "$utente" "$B/home/$utente" >> "$B/etc/passwd"
    fi

    # how the system is set up beforehand: live-config has already written its
    # autologin, with the Wayland session
    printf '[Autologin]\nUser=%s\nSession=plasma.desktop\n' "${utente:-nessuno}" > "$B/etc/sddm.conf"
    touch "$B/usr/share/xsessions/plasmax11.desktop"
    printf '[Desktop Entry]\nName=Install SkillFishOS\nExec=pkexec calamares\n' \
        > "$B/usr/share/applications/calamares.desktop"

    sed -e "s|/proc/cmdline|$B/proc/cmdline|g" \
        -e "s|/etc/passwd|$B/etc/passwd|g" \
        -e "s|/etc/sddm.conf|$B/etc/sddm.conf|g" \
        -e "s|/usr/share/xsessions|$B/usr/share/xsessions|g" \
        -e "s|/usr/share/applications|$B/usr/share/applications|g" \
        "$BANCO/originale.sh" > "$B/prova.sh"
    # the fake users do not really exist: chown would just fail
    sed -i 's|^chown |chown 2>/dev/null |' "$B/prova.sh"

    echo
    echo "--- $nome ---"
    sh "$B/prova.sh"
}

verifica() {   # $1 = description, $2 = "si" if the thing is expected, $3 = file
    local desc="$1" atteso="$2" file="$3"
    if [ -e "$file" ]; then
        if [ "$atteso" = "si" ]; then echo "   OK    $desc"
        else echo "   BROKEN: $desc should not have happened"; GUASTI=$((GUASTI + 1)); fi
    else
        if [ "$atteso" = "no" ]; then echo "   OK    $desc (rightly absent)"
        else echo "   BROKEN: $desc is missing"; GUASTI=$((GUASTI + 1)); fi
    fi
}

contiene() {   # $1 = descrizione, $2 = file, $3 = testo atteso
    if grep -q -- "$3" "$2" 2>/dev/null; then
        echo "   OK    $1"
    else
        echo "   BROKEN: $1 (there is no \"$3\" in $2)"; GUASTI=$((GUASTI + 1))
    fi
}

# --- 1. live with the live-build user ----------------------------------------
prova "1-live-user" "BOOT_IMAGE=/live/vmlinuz boot=live components" "user"
B="$BANCO/1-live-user"
verifica "automatic login written"     si "$B/etc/sddm.conf.d/01-live-autologin.conf"
contiene "names the real user"            "$B/etc/sddm.conf.d/01-live-autologin.conf" "User=user"
contiene "X11 session, not Wayland"       "$B/etc/sddm.conf.d/01-live-autologin.conf" "Session=plasmax11"
contiene "fixes /etc/sddm.conf too"       "$B/etc/sddm.conf" "Session=plasmax11"
contiene "screen lock off"                "$B/home/user/.config/kscreenlockerrc" "Autolock=false"
verifica "icon on the desktop"         si "$B/home/user/Desktop/calamares.desktop"
[ -x "$B/home/user/Desktop/calamares.desktop" ] \
    && echo "   OK    the icon is executable (otherwise KDE asks to confirm)" \
    || { echo "   BROKEN: icon not executable"; GUASTI=$((GUASTI + 1)); }

# --- 2. live with the eggs user ----------------------------------------------
prova "2-live-live" "BOOT_IMAGE=/live/vmlinuz boot=live components" "live"
B="$BANCO/2-live-live"
contiene "adapts to the other name" "$B/etc/sddm.conf.d/01-live-autologin.conf" "User=live"
verifica "icon here too"          si "$B/home/live/Desktop/calamares.desktop"

# --- 3. installed system: it must touch NOTHING ------------------------------
prova "3-installato" "BOOT_IMAGE=/vmlinuz root=UUID=abc ro quiet" "mattia"
B="$BANCO/3-installato"
verifica "no automatic login"        no "$B/etc/sddm.conf.d/01-live-autologin.conf"
verifica "screen lock untouched"      no "$B/home/mattia/.config/kscreenlockerrc"
verifica "no icon added"             no "$B/home/mattia/Desktop/calamares.desktop"
contiene "session left as it was"       "$B/etc/sddm.conf" "Session=plasma.desktop"

rm -rf "$BANCO"
echo
if [ "$GUASTI" -eq 0 ]; then
    echo "=== all fine ==="
    exit 0
fi
echo "=== $GUASTI checks failed ==="
exit 1

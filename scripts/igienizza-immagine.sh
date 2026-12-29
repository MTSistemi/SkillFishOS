#!/bin/bash
# Removes from the board, only while the image is being produced, everything
# that belongs to THIS machine and not to the product. Then puts it back.
#
#   igienizza-immagine.sh applica      before `eggs produce`
#   igienizza-immagine.sh ripristina   after, always, even if produce fails
#   igienizza-immagine.sh controlla    says what it would find, touching nothing
#
# WHY IT EXISTS, and it is no cleanup detail.
# On 16/08/2026, opening the images already built, we found inside:
#
#   /var/lib/zerotier-one/identity.secret   the private key of Mattia's private
#                                           network, with the service enabled:
#                                           whoever installed became one of
#                                           HIS nodes
#   /etc/skillfish/dashboard.json           his real Unsloth API key, and the
#                                           panel listening on 0.0.0.0 as root
#   /var/lib/dkms/mok.key                   the private key that signs modules
#                                           for Secure Boot, the same for all
#   ~/.config/autostart/x11vnc.desktop      starts x11vnc WITHOUT A PASSWORD on
#                                           all interfaces at login. Needed on
#                                           the development board and stays
#                                           there; inside the image it would be
#                                           the desktop of everyone installing,
#                                           open to anyone passing by. The VNC
#                                           the user should have is the Remote
#                                           Manager's: 5901, localhost only,
#                                           with a password.
#   /var/lib/bluetooth/                     pairing keys and MACs of his
#                                           personal devices
#   /etc/shadow                             the hash of the root password of
#                                           the development board
#
# The same files are also in the already published 26.06.3. Not a recent slip:
# nobody had ever looked. The mechanism that already protected the dashboard TLS
# key was right, just too short.
#
# ⚠️ MOVE, DO NOT DELETE. This is Mattia's work machine: his ZeroTier identity,
# his Bluetooth pairings and his password must be back in place as soon as we
# are done. The stash is outside the image (/root is excluded from the squashfs)
# and the restore sits in a trap.
set -u
export LC_ALL=C

AZIONE="${1:-controlla}"
DEP=/root/.igiene-immagine
REG="$DEP/registro.txt"

# --- 1. things that identify THIS machine --------------------------------------
# Everything here regenerates by itself on the user's machine at first boot:
# ZeroTier makes a new identity, dkms a new signing pair, systemd a new seed,
# NetworkManager a new key.
IDENTITA_MACCHINA="
/var/lib/zerotier-one/identity.secret
/var/lib/zerotier-one/identity.public
/var/lib/zerotier-one/authtoken.secret
/var/lib/zerotier-one/metricstoken.secret
/var/lib/zerotier-one/peers.d
/var/lib/zerotier-one/controller.d
/var/lib/zerotier-one/networks.d
/var/lib/bluetooth
/var/lib/dkms/mok.key
/var/lib/dkms/mok.pub
/etc/ssl/private/ssl-cert-snakeoil.key
/etc/ssl/certs/ssl-cert-snakeoil.pem
/var/lib/systemd/random-seed
/var/lib/systemd/timers
/var/lib/systemd/credential.secret
/etc/NetworkManager/system-connections
/var/lib/NetworkManager
/etc/dhcpcd.duid
/etc/dhcpcd.secret
/var/lib/dhcpcd
/var/lib/fwupd
/var/lib/transmission-daemon
/var/lib/AccountsService/users
/home/skillfish/.config/autostart/x11vnc.desktop
"

# --- 1bis. how one gets into THIS machine --------------------------------------
# ⚠️ Needed since Generic is produced from the development machine and no longer
# by cloning the BC-250. That machine has a user with a password, automatic
# login and the keys we use to get in remotely: if they end up in the image,
# every installation starts with the same door open. It is the same mistake as
# 26.06.3, on different files.
#
# eggs already removes the HOST keys when producing, and skillfish-sshd-keygen
# regenerates them at first boot: they are added here anyway, because a
# behaviour that depends on another team is not a guarantee.
ACCESSO_DI_SVILUPPO="
/etc/ssh/ssh_host_rsa_key
/etc/ssh/ssh_host_rsa_key.pub
/etc/ssh/ssh_host_ecdsa_key
/etc/ssh/ssh_host_ecdsa_key.pub
/etc/ssh/ssh_host_ed25519_key
/etc/ssh/ssh_host_ed25519_key.pub
/etc/ssh/ssh_host_mldsa44_ed25519_key
/etc/ssh/ssh_host_mldsa44_ed25519_key.pub
/root/.ssh
/root/.bash_history
/root/.python_history
/root/.lesshst
# Core dumps are MEMORY IMAGES of crashed processes: they may contain whatever
# those had in RAM, typed passwords included. On the board there were 62 MB
# piled up from tests and development, and nothing removed them.
/etc/sddm.conf.d/90-autologin-dev.conf
/var/lib/systemd/coredump
/etc/ssh/sshd_config.d/90-skillfish-dev-root.conf
"

# The same things inside the home folders, whatever the user name: on the BC-250
# it was "skillfish", on the development machine it is "skillfishdev", and
# tomorrow it could be another. They are discovered at runtime, not listed.
# --- home folders inside the flatpak settings ----------------------------------
# ⚠️ Do NOT move the whole file. /var/lib/flatpak/overrides/ holds two different
# things: the folders Mattia shared with an application (/mnt/nas: his stuff,
# not to be distributed) and the workarounds WE add so that certain flatpaks
# start - for instance QT_XCB_GL_INTEGRATION=none, without which ProtonUp-Qt
# aborts at startup on the BC-250. Taking the file away would take the fix away
# too, and the user would get an application that does not start.
#
# So ONLY the filesystems= line is removed, leaving [Environment] intact.
igiene_flatpak() {
    local f
    for f in /var/lib/flatpak/overrides/* /home/*/.local/share/flatpak/overrides/*; do
        [ -f "$f" ] || continue
        grep -q '^filesystems=' "$f" 2>/dev/null || continue
        cp -a "$f" "$DEP/$(echo "$f" | tr / _)" 2>/dev/null
        sed -i '/^filesystems=/d' "$f"
        echo "   tolte le cartelle condivise da $(basename "$f")"
    done
}

casa_da_ripulire() {
    local u
    for u in /home/*; do
        [ -d "$u" ] || continue
        printf '%s\n' "$u/.ssh" "$u/.bash_history" "$u/.python_history" \
                       "$u/.lesshst" "$u/.local/share/krunnerstaterc"
    done
}

# --- 1ter. the development machine's workbench ---------------------------------
# The repository clone with the build tree inside: hundreds of MB the user does
# not need, with our working files in it.
BANCO_DI_SVILUPPO="
/root/sfx-src
/root/k72
/root/debs-2608-26
/root/dist-debs
"

# --- 2. board state that is wrong or dead in the image -------------------------
# grub-btrfs.cfg lists the snapshots of THIS board, with its UUID: on the user's
# disk those are eleven menu entries leading nowhere.
STATO_SCHEDA="
/boot/grub/grub-btrfs.cfg
/boot/grub/grubenv
/var/lib/btrfs
/var/log/journal
/var/crash
"

# --- 3. workbench, not product -------------------------------------------------
# umr alone weighs 215 MB and has its git tree inside.
BANCO_DI_LAVORO="
/opt/umr
/opt/bench
/opt/bc250-cu-ref
/opt/aider-venv
/opt/dockge
/opt/realesrgan
/usr/local/bin/opencode
"

# --- 3bis. services that make sense on the board and not in the image ----------
# The enablement LINKS are moved, not the units: on Mattia's machine the
# services stay as he had them, in the image they start disabled.
#   waydroid-container   enabled but Waydroid is not initialised: at the user's
#                        first boot it goes straight to failed
#   snapper-timeline     the project says out loud that the timeline is off on
#                        purpose, and then shipped it on
#   lxc / lxcfs          development infrastructure: it is for container .103,
#                        nothing to do on the installer's machine
#   kscreenlockerrc      in /etc/skel it removes screen locking for EVERY new
#                        user of the installed system, not just the live one
SERVIZI_DA_NON_SPEDIRE="
/etc/systemd/system/multi-user.target.wants/waydroid-container.service
/etc/systemd/system/timers.target.wants/snapper-timeline.timer
/etc/systemd/system/multi-user.target.wants/lxc.service
/etc/systemd/system/multi-user.target.wants/lxc-net.service
/etc/systemd/system/multi-user.target.wants/lxcfs.service
/etc/skel/.config/kscreenlockerrc
"

# --- 4. files to REPLACE in the image, not remove ------------------------------
# (the original returns to its place on restore)

deposita() { # <percorso assoluto>
    [ -e "$1" ] || [ -L "$1" ] || return 0
    local dest="$DEP/albero$1"
    mkdir -p "$(dirname "$dest")"
    mv -f "$1" "$dest" || return 1
    echo "$1" >> "$REG"
    return 0
}

rimetti_tutto() {
    [ -f "$REG" ] || { echo "   niente da rimettere"; return 0; }
    local n=0
    while IFS= read -r p; do
        [ -n "$p" ] || continue
        local src="$DEP/albero$p"
        if [ -e "$src" ] || [ -L "$src" ]; then
            mkdir -p "$(dirname "$p")"
            mv -f "$src" "$p" && n=$((n + 1))
        fi
    done < "$REG"
    rm -f "$REG"
    echo "   rimessi al loro posto: $n"
}

case "$AZIONE" in

applica)
    # ⚠️ FIRST OF ALL: a copy of THIS script in the stash.
    #
    # WHAT HAPPENED ON 19/08/2026. /root/sfx-src is in BANCO_DI_SVILUPPO, so
    # applying the sanitising moves away the folder that holds the script
    # itself. build-iso.sh then calls `igienizza-immagine.sh ripristina` from
    # the old path and finds:
    #     bash: /root/sfx-src/scripts/igienizza-immagine.sh: No such file
    # The restore does not run, and the board stays sanitised: no ZeroTier
    # identity, root locked, the safe overclock profile in place of the user's
    # one and no flatpak shared folders.
    # Nothing moves the stash, so the copy in there always survives itself.
    rm -rf "$DEP"; mkdir -p "$DEP"; : > "$REG"
    cp -f "$0" "$DEP/igienizza-immagine.sh" 2>/dev/null && chmod +x "$DEP/igienizza-immagine.sh"
    tolti=0; peso=0
    for f in $IDENTITA_MACCHINA $STATO_SCHEDA $BANCO_DI_LAVORO $ACCESSO_DI_SVILUPPO $BANCO_DI_SVILUPPO $(casa_da_ripulire) $SERVIZI_DA_NON_SPEDIRE; do
        if [ -e "$f" ] || [ -L "$f" ]; then
            k=$(du -s --apparent-size "$f" 2>/dev/null | cut -f1); k=${k:-0}
            deposita "$f" && { tolti=$((tolti + 1)); peso=$((peso + k)); }
        fi
    done
    echo "igiene: messi da parte $tolti fra file e cartelle ($((peso / 1024)) MB)"

    # --- throwaway files: moved too, so nothing is lost ---
    scarti=0
    while IFS= read -r f; do
        [ -n "$f" ] || continue
        deposita "$f" && scarti=$((scarti + 1))
    done < <(find /etc /usr/local /boot -xdev \
                  \( -name '*.bak' -o -name '*.skfbak' -o -name '*.orig' \
                     -o -name '*.dpkg-new' -o -name '*.dpkg-old' -o -name '*.dpkg-dist' \
                     -o -name '*.ucf-dist' -o -name '*.ucf-old' -o -name '*.pre-*' \
                     -o -name '*~' \) 2>/dev/null)
    echo "igiene: messi da parte $scarti file di scarto"

    # --- __pycache__ under /usr/local: it regenerates, just delete it -------
    py=$(find /usr/local -type d -name '__pycache__' 2>/dev/null | wc -l)
    find /usr/local -type d -name '__pycache__' -exec rm -rf {} + 2>/dev/null
    echo "igiene: cancellate $py cartelle __pycache__ (si rigenerano)"

    # --- flatpak: via le cartelle personali, restano i nostri rimedi -------
    igiene_flatpak

    # --- root: the image must not carry the password ------------------------
    # On the board the hash stays (the restore puts it back). In the image root
    # is locked, as in every Debian live: use sudo, and whoever installs picks
    # the password in Calamares.
    if grep -q '^root:[^!*]' /etc/shadow; then
        cp -a /etc/shadow "$DEP/shadow.originale"
        sed -i 's|^root:[^:]*:|root:!:|' /etc/shadow
        echo "igiene: root bloccato nell'immagine (l'hash della scheda e' al sicuro nel deposito)"
    fi

    # --- the default boot entry must not contain this disk's UUID
    # With the board's absolute id, GRUB does not find the entry on the user's
    # disk and falls back to number 0 - which, by the ordering of 10_linux, is
    # the -generic kernel even in the BC250 edition.
    if grep -q '^GRUB_DEFAULT="gnulinux' /etc/default/grub; then
        cp -a /etc/default/grub "$DEP/grub.originale"
        sed -i 's|^GRUB_DEFAULT=.*|GRUB_DEFAULT=0|' /etc/default/grub
        echo "igiene: GRUB_DEFAULT=0 (l'id con l'UUID della scheda e' nel deposito)"
    fi

    # --- deb-src: sid source indexes that no user needs ---------------------
    if grep -q '^Types: deb deb-src' /etc/apt/sources.list.d/debian.sources 2>/dev/null; then
        cp -a /etc/apt/sources.list.d/debian.sources "$DEP/debian.sources.originale"
        sed -i 's/^Types: deb deb-src/Types: deb/' /etc/apt/sources.list.d/debian.sources
        echo "igiene: deb-src spento nell'immagine"
    fi

    # --- the dashboard configuration has to ship neutral --------------------
    if [ -f /etc/skillfish/dashboard.json ]; then
        cp -a /etc/skillfish/dashboard.json "$DEP/dashboard.json.originale"
        python3 - <<'PY'
import json
p = "/etc/skillfish/dashboard.json"
d = json.load(open(p))
# the API key is Mattia's, listening on 0.0.0.0 as root is not a defensible
# default, and the user is the development board's one.
# ⚠️ it is EMPTIED, not removed: build-iso.sh checks that the field exists and
# is empty. With pop the field disappeared, the check did not find it and the
# build always failed saying the key was still there.
d["unsloth_api_key"] = ""
# ⚠️ NO bind=127.0.0.1. It shut the Remote Manager to everyone, including who
# had just installed, and there was no way to reopen it short of editing this
# file over SSH. Now the service listens everywhere but ACCEPTS only from the
# networks the machine is attached to (the LAN, and ZeroTier if configured),
# so it is not exposed to the world and the user can reach it from home.
d.pop("user", None)
json.dump(d, open(p, "w"), indent=2)
PY
        echo "igiene: dashboard.json spedito senza chiave API; ascolta su tutte le
              interfacce ma accetta solo dalle reti locali"
        # ⚠️ MOVE it, do not delete it: it is this board's real key. `deposita`
        # puts it in the stash and records it, and `ripristina` puts it back at
        # the end of the build. There used to be an `rm` with "$RAD" here, a
        # variable that does not exist in this script: with set -u the
        # sanitising quit halfway and the build always failed.
        deposita /etc/skillfish/unsloth.key
    fi

    # The two placeholders of the freeze detector are STATE OF THIS BOARD, not
    # content to deliver.
    # ⚠️ Without this, every new installation reported a freeze at FIRST boot:
    # the detector avoids accusing those never armed, but finding
    # `detector-armed` cloned from the board it believed it had been. The guard
    # was there; we were lying to it.
    # ⚠️ deposita, not rm: the detector must keep working here, and
    # `ripristina` puts them back at the end of the build.
    deposita /var/lib/skillfish/detector-armed
    deposita /var/lib/skillfish/clean-shutdown
    # The retirement mark too: it says "the freeze log has already been cleaned
    # on this machine", which is not true of a freshly installed system. A new
    # installation has nothing to retire, so it does no harm, but it is still
    # state of this board and is not delivered.
    deposita /var/lib/skillfish/freeze-log-ritirato

    # The other three things of this board that travelled in the images.
    # memcfg: the copies of the CMOS OF THIS unit, saved before every write. On
    #   another computer they describe nothing, and they are Mattia's stuff with
    #   no reason to be in a public image.
    # thermal-guard: what clock the guard had reached on this board. Elsewhere
    #   it is a number with no history; it recreates itself on the first run.
    # ventola-appresi.json: the values measured on THIS fan. Delivering them
    #   means the app starts with another unit's measurements instead of its
    #   own.
    deposita /var/lib/skillfish/memcfg
    deposita /var/lib/skillfish/thermal-guard
    deposita /var/lib/skillfish/ventola-appresi.json
    ;;

ripristina)
    rimetti_tutto
    # The flatpak settings are not moved (they also hold OUR workarounds, which
    # must stay): only the shared folders line is removed and a copy is kept.
    # That copy has to be put back, otherwise Steam is left without the games
    # folder and without the NAS - happened on 19/08/2026, and nobody notices
    # until they try to start a game.
    rifl=0
    for b in "$DEP"/_*flatpak_overrides_*; do
        [ -f "$b" ] || continue
        dst="/$(basename "$b" | sed 's/^_//' | tr '_' '/')"
        if [ -f "$dst" ]; then cp -f "$b" "$dst" && rm -f "$b" && rifl=$((rifl + 1)); fi
    done
    [ "$rifl" -gt 0 ] && echo "   rimesse le cartelle condivise di $rifl flatpak"
    for coppia in "shadow.originale:/etc/shadow" \
                  "debian.sources.originale:/etc/apt/sources.list.d/debian.sources" \
                  "grub.originale:/etc/default/grub" \
                  "dashboard.json.originale:/etc/skillfish/dashboard.json"; do
        src="$DEP/${coppia%%:*}"; dst="${coppia##*:}"
        [ -f "$src" ] && { cp -a "$src" "$dst" && rm -f "$src" && echo "   rimesso $dst"; }
    done
    rmdir "$DEP/albero" 2>/dev/null
    ;;

controlla)
    echo "cosa verrebbe messo da parte (niente viene toccato):"
    for f in $IDENTITA_MACCHINA $STATO_SCHEDA $BANCO_DI_LAVORO $ACCESSO_DI_SVILUPPO $BANCO_DI_SVILUPPO $(casa_da_ripulire) $SERVIZI_DA_NON_SPEDIRE; do
        [ -e "$f" ] || [ -L "$f" ] && printf '   %-52s %s\n' "$f" \
            "$(du -sh --apparent-size "$f" 2>/dev/null | cut -f1)"
    done
    echo "   file di scarto: $(find /etc /usr/local /boot -xdev \( -name '*.bak' -o -name '*.skfbak' -o -name '*.orig' -o -name '*.dpkg-*' -o -name '*.ucf-*' -o -name '*.pre-*' -o -name '*~' \) 2>/dev/null | wc -l)"
    echo "   root ha una password: $(grep -q '^root:[^!*]' /etc/shadow && echo si || echo no)"
    echo "   GRUB_DEFAULT: $(grep '^GRUB_DEFAULT' /etc/default/grub)"
    ;;

*)
    echo "uso: $0 applica|ripristina|controlla" >&2
    exit 2
    ;;
esac

#!/bin/bash
# SkillFishOS - EmuDeck installation.
#
# WHAT IT IS AND WHY IT IS WORTH IT
# EmuDeck installs and configures by itself almost all emulators, ROM folders,
# BIOS files and controls. It is the same road used on the board, where it
# brought RetroArch, Dolphin, melonDS, PPSSPP, MAME, ScummVM, xemu, Supermodel,
# Primehack plus the AppImages of Cemu, DuckStation and azahar.
#
# WHY IT IS NOT ALREADY IN THE ISO
# EmuDeck installs EVERYTHING in the user's home: flatpaks with --user (that is,
# in ~/.local/share/flatpak) and AppImages in ~/Applications. The ISO replicates
# /etc/skel, not the home of whoever built the system, so those installations
# reach nobody else. It is not a fault of the ISO: it is how EmuDeck works, and
# it has to be redone on every machine. Hence this script.
#
# WHAT IT DOES
# Downloads the official AppImage from the EmuDeck/emudeck-electron repository,
# puts it in ~/Applications, creates a menu entry and starts it. From there on
# EmuDeck is in charge: you choose which emulators to install and where to keep
# the ROMs.
#
# HONEST NOTE
# EmuDeck was born for Steam Deck. It works on normal Linux, but some things are
# designed for SteamOS: the integration with Steam gaming mode and the Steam Rom
# Manager themes may behave differently. The emulators and folders, which are
# the bulk of it, work.
#
# --yes  asks nothing: for the Control Center, which has no terminal to answer in
#        and has already asked. EmuDeck then starts on its own, and stays open when
#        the window that called us is closed.
set -uo pipefail
YES=0
[ "${1:-}" = --yes ] && YES=1

APPDIR="$HOME/Applications"
APPIMG="$APPDIR/EmuDeck.AppImage"
DESKTOP="$HOME/.local/share/applications/emudeck.desktop"
# CAUTION, I got this wrong twice in a row:
#
# 1) the repository is NOT dragoonDorise/EmuDeck. That one holds the backend
#    scripts and its releases have no assets. The AppImage, which is the
#    Electron GUI, is in EmuDeck/emudeck-electron.
# 2) the file is NOT called EmuDeck.AppImage but EmuDeck-<versione>.AppImage
#    (today EmuDeck-2.5.0.AppImage), so looking for the exact name never finds
#    anything. That is why the pattern matches "EmuDeck" followed by anything.
#
# Worked out by reading the official installer, which does exactly this:
#   https://raw.githubusercontent.com/dragoonDorise/EmuDeck/main/install.sh
API="https://api.github.com/repos/EmuDeck/emudeck-electron/releases/latest"

L() { printf '%s' "$2"; }
Lf() { shift; _f="$1"; shift; printf "$_f" "$@"; }
[ -r /usr/local/lib/skillfish/lang.sh ] && . /usr/local/lib/skillfish/lang.sh

if [ -t 1 ]; then GREEN='\033[32m'; RED='\033[31m'; PLAIN='\033[0m'; else GREEN=''; RED=''; PLAIN=''; fi
ok()   { printf "  ${GREEN}OK${PLAIN} %s\n" "$1"; }
ko()   { printf "  ${RED}!!${PLAIN} %s\n" "$1"; }
info() { printf '%s\n' "$1"; }

# --- requirements ----------------------------------------------------------
for c in curl flatpak; do
    command -v "$c" >/dev/null || { ko "$(Lf 'manca %s. Installalo con: %s' '%s is missing. Install it with: %s' "$c" "sudo apt install $c")"; exit 1; }
done

# EmuDeck installs its emulators from Flathub, with --user. Without the remote
# it could not download anything, and would fail halfway instead of at once.
if ! flatpak remotes --user 2>/dev/null | grep -q flathub; then
    info "$(L "Aggiungo il repository Flathub per l'utente..." "Adding the Flathub repository for the user...")"
    flatpak remote-add --user --if-not-exists flathub \
        https://dl.flathub.org/repo/flathub.flatpakrepo || exit 1
fi

# --- space ------------------------------------------------------------------
# A full set of emulators with their runtimes easily exceeds 10 GB, and EmuDeck
# does not warn: it stops halfway with an unclear error.
LIBERI=$(df -BG --output=avail "$HOME" | tail -1 | tr -dc '0-9')
if [ "${LIBERI:-0}" -lt 15 ]; then
    ko "$(Lf 'solo %s GB liberi in %s.' 'only %s GB free in %s.' "$LIBERI" "$HOME")"
    info "  $(L "Un set completo di emulatori ne vuole almeno 15. Libera spazio o scegli meno emulatori dentro EmuDeck." \
                "A full set of emulators wants at least 15. Free some space, or pick fewer emulators in EmuDeck.")"
    [ "$YES" = 1 ] && r=y || read -r -p "  $(L "Continuo lo stesso?" "Go on anyway?") [$(L s y)/N] " r
    case "$r" in s|S|y|Y) ;; *) exit 1 ;; esac
fi

# --- download --------------------------------------------------------------
mkdir -p "$APPDIR" "$(dirname "$DESKTOP")"

if [ -f "$APPIMG" ]; then
    ok "$(Lf "EmuDeck.AppImage e' gia' in %s" 'EmuDeck.AppImage is already in %s' "$APPDIR")"
    info "  $(L "Lo sovrascrivo con l'ultima versione." "The latest version takes its place.")"
fi

# 3) since 2.7 there are TWO AppImages, EmuDeck-<versione>-arm64.AppImage and
#    EmuDeck-<versione>-x86_64.AppImage, and the API lists them alphabetically:
#    taking the first one downloaded the ARM one, which does not run here.
#    So we pick the one for the machine's architecture; old releases, with a
#    single AppImage without suffix, remain as the fallback.
case "$(uname -m)" in
    x86_64)        ARCH=x86_64; ALTRE='arm64|aarch64' ;;
    aarch64|arm64) ARCH=arm64;  ALTRE='x86_64|amd64'  ;;
    *) ko "$(Lf 'architettura %s non supportata da EmuDeck.' 'EmuDeck does not support the %s architecture.' "$(uname -m)")"; exit 1 ;;
esac

info "$(L "Cerco l'ultima versione su GitHub..." "Looking for the latest version on GitHub...")"
TUTTE=$(curl -fsSL "$API" | grep -o 'https://[^"]*EmuDeck[^"]*\.AppImage' | sort -u)
URL=$(printf '%s\n' "$TUTTE" | grep -E -- "[-_.]${ARCH}\.AppImage\$" | head -1)
[ -n "$URL" ] || URL=$(printf '%s\n' "$TUTTE" | grep -Ev -- "($ALTRE)" | head -1)
if [ -z "$URL" ]; then
    ko "$(L "non riesco a trovare l'AppImage nelle release." "there is no AppImage in the releases.")"
    info "  $(L "Puo' essere GitHub che limita le richieste, o un cambio di nome del file." "GitHub may be limiting the requests, or the file may have a new name.")"
    info "  $(L "Scaricalo a mano da:" "Download it by hand from:") https://github.com/EmuDeck/emudeck-electron/releases"
    exit 1
fi
info "  $URL"

# download to a temporary file and move only after success, so an interrupted
# download does not leave a truncated AppImage in place that then will not start
TMP=$(mktemp "$APPDIR/.emudeck.XXXXXX") || exit 1
trap 'rm -f "$TMP"' EXIT
if ! curl -fL "$([ -t 2 ] && echo --progress-bar || echo -sS)" -o "$TMP" "$URL"; then
    ko "$(L "scaricamento fallito." "download failed.")"; exit 1
fi
# a valid AppImage starts with the ELF header: if GitHub answered with an HTML
# error page, this catches it at once
if ! head -c 4 "$TMP" | grep -q ELF; then
    ko "$(L "il file scaricato non e' un eseguibile (probabilmente una pagina di errore)." "what was downloaded is not a program (probably an error page).")"
    exit 1
fi
mv "$TMP" "$APPIMG"; trap - EXIT
# 755 and not "chmod +x": mktemp creates with 600, and +x left a 711 that works
# but is awkward to inspect
chmod 755 "$APPIMG"
ok "$(Lf 'scaricato in %s (%s)' 'downloaded to %s (%s)' "$APPIMG" "$(du -h "$APPIMG" | cut -f1)")"

# --- menu entry ------------------------------------------------------------
cat > "$DESKTOP" <<EOF
[Desktop Entry]
Type=Application
Name=EmuDeck
GenericName=Emulator installer
GenericName[it]=Installazione emulatori
GenericName[pl]=Instalator emulatorow
GenericName[uk]=Встановлення емуляторів
Comment=Install and configure emulators, ROM folders and controls
Comment[it]=Installa e configura emulatori, cartelle ROM e controlli
Comment[pl]=Instaluje i konfiguruje emulatory, foldery ROM i sterowanie
Comment[uk]=Встановлює та налаштовує емулятори, теки ROM і керування
Exec=$APPIMG
Icon=applications-games
Terminal=false
Categories=Game;Emulator;
Keywords=emulator;emudeck;retro;roms;
EOF
ok "$(L "voce di menu creata (Giochi > EmuDeck)" "menu entry made (Games > EmuDeck)")"

# The KDE menu keeps a cache of .desktop files: without this the entry may not
# appear until the session is restarted.
command -v kbuildsycoca6 >/dev/null && kbuildsycoca6 --noincremental >/dev/null 2>&1

# --- start -----------------------------------------------------------------
echo
info "$(L "Da qui in avanti comanda EmuDeck: ti chiedera' dove tenere le ROM (consigliato un disco con spazio, non la partizione di sistema) e quali emulatori installare." \
          "From here on EmuDeck is in charge: it asks where to keep the ROMs (better a roomy disk than the system partition) and which emulators to install.")"
info ""
info "$(L "Sulla BC-250 vanno bene RetroArch, Dolphin, PCSX2, DuckStation, PPSSPP, melonDS e Flycast. RPCS3 e Vita3K girano male su questo hardware." \
          "RetroArch, Dolphin, PCSX2, DuckStation, PPSSPP, melonDS and Flycast run well on the BC-250. RPCS3 and Vita3K do not.")"
echo

# EmuDeck is an Electron application: without a graphical server it does not
# start and dies with "Missing X server or $DISPLAY". Whoever runs this script
# over SSH has just downloaded 107 MB and would see it wasted on an unclear
# error.
if [ -z "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
    ok "$(L "installazione completata." "installed.")"
    info "  $(L "Non avvio EmuDeck perche' qui non c'e' un desktop (probabilmente sei collegato via SSH)." "EmuDeck is not started, because there is no desktop here (you are probably connected over SSH).")"
    info "  $(L "Aprilo dal menu Giochi sul desktop della macchina, oppure esegui:" "Open it from the Games menu on the desktop of the machine, or run:")"
    info "    $APPIMG"
    exit 0
fi

if [ "$YES" = 1 ]; then
    setsid "$APPIMG" >/dev/null 2>&1 </dev/null &
    exit 0
fi
read -r -p "$(L "Avvio EmuDeck adesso?" "Start EmuDeck now?") [$(L S Y)/n] " r
case "$r" in
    n|N) info "$(Lf 'Lo trovi nel menu sotto Giochi, o esegui: %s' 'It is in the menu under Games, or run: %s' "$APPIMG")" ;;
    *)   exec "$APPIMG" ;;
esac

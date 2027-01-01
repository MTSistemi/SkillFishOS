#!/bin/bash
# SkillFishOS - installazione di EmuDeck.
#
# COS'E' E PERCHE' CONVIENE
# EmuDeck installa e configura da solo quasi tutti gli emulatori, le cartelle
# delle ROM, i BIOS e i controlli. E' la stessa strada usata sulla board, dove
# ha portato RetroArch, Dolphin, melonDS, PPSSPP, MAME, ScummVM, xemu,
# Supermodel, Primehack piu' gli AppImage di Cemu, DuckStation e azahar.
#
# PERCHE' NON E' GIA' NELLA ISO
# EmuDeck installa TUTTO nella home dell'utente: i flatpak con --user (cioe' in
# ~/.local/share/flatpak) e gli AppImage in ~/Applications. La ISO replica
# /etc/skel, non la home di chi ha costruito il sistema, quindi quelle
# installazioni non arrivano a nessun altro. Non e' un difetto della ISO: e'
# come funziona EmuDeck, e va rifatto su ogni macchina. Da qui questo script.
#
# COSA FA
# Scarica l'AppImage ufficiale dal repository EmuDeck/emudeck-electron, lo mette in
# ~/Applications, gli crea una voce di menu e lo avvia. Da li' in poi comanda
# EmuDeck: sceglie tu quali emulatori installare e dove tenere le ROM.
#
# NOTA ONESTA
# EmuDeck nasce per Steam Deck. Su Linux normale funziona, ma alcune cose sono
# pensate per SteamOS: l'integrazione con la modalita' gaming di Steam e i temi
# di Steam Rom Manager possono comportarsi in modo diverso. Gli emulatori e le
# cartelle, che sono il grosso, funzionano.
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
# ATTENZIONE, ci ho sbagliato due volte di fila:
#
# 1) il repository NON e' dragoonDorise/EmuDeck. Quello contiene gli script del
#    backend e le sue release non hanno nessun allegato. L'AppImage, che e' la
#    GUI Electron, sta in EmuDeck/emudeck-electron.
# 2) il file NON si chiama EmuDeck.AppImage ma EmuDeck-<versione>.AppImage
#    (oggi EmuDeck-2.5.0.AppImage), quindi cercare il nome esatto non trova mai
#    niente. Per questo il motivo cerca "EmuDeck" seguito da qualsiasi cosa.
#
# Ricavato leggendo l'installatore ufficiale, che fa esattamente questo:
#   https://raw.githubusercontent.com/dragoonDorise/EmuDeck/main/install.sh
API="https://api.github.com/repos/EmuDeck/emudeck-electron/releases/latest"

L() { printf '%s' "$2"; }
Lf() { shift; _f="$1"; shift; printf "$_f" "$@"; }
[ -r /usr/local/lib/skillfish/lang.sh ] && . /usr/local/lib/skillfish/lang.sh

if [ -t 1 ]; then GREEN='\033[32m'; RED='\033[31m'; PLAIN='\033[0m'; else GREEN=''; RED=''; PLAIN=''; fi
ok()   { printf "  ${GREEN}OK${PLAIN} %s\n" "$1"; }
ko()   { printf "  ${RED}!!${PLAIN} %s\n" "$1"; }
info() { printf '%s\n' "$1"; }

# --- requisiti -------------------------------------------------------------
for c in curl flatpak; do
    command -v "$c" >/dev/null || { ko "$(Lf 'manca %s. Installalo con: %s' '%s is missing. Install it with: %s' "$c" "sudo apt install $c")"; exit 1; }
done

# EmuDeck installa i suoi emulatori da Flathub, con --user. Senza il remote non
# potrebbe scaricare niente, e fallirebbe a meta' lavoro invece che subito.
if ! flatpak remotes --user 2>/dev/null | grep -q flathub; then
    info "$(L "Aggiungo il repository Flathub per l'utente..." "Adding the Flathub repository for the user...")"
    flatpak remote-add --user --if-not-exists flathub \
        https://dl.flathub.org/repo/flathub.flatpakrepo || exit 1
fi

# --- spazio ----------------------------------------------------------------
# Un set completo di emulatori con i loro runtime supera facilmente i 10 GB, e
# EmuDeck non avvisa: si ferma a meta' con un errore poco chiaro.
LIBERI=$(df -BG --output=avail "$HOME" | tail -1 | tr -dc '0-9')
if [ "${LIBERI:-0}" -lt 15 ]; then
    ko "$(Lf 'solo %s GB liberi in %s.' 'only %s GB free in %s.' "$LIBERI" "$HOME")"
    info "  $(L "Un set completo di emulatori ne vuole almeno 15. Libera spazio o scegli meno emulatori dentro EmuDeck." \
                "A full set of emulators wants at least 15. Free some space, or pick fewer emulators in EmuDeck.")"
    [ "$YES" = 1 ] && r=y || read -r -p "  $(L "Continuo lo stesso?" "Go on anyway?") [$(L s y)/N] " r
    case "$r" in s|S|y|Y) ;; *) exit 1 ;; esac
fi

# --- scarico ---------------------------------------------------------------
mkdir -p "$APPDIR" "$(dirname "$DESKTOP")"

if [ -f "$APPIMG" ]; then
    ok "$(Lf "EmuDeck.AppImage e' gia' in %s" 'EmuDeck.AppImage is already in %s' "$APPDIR")"
    info "  $(L "Lo sovrascrivo con l'ultima versione." "The latest version takes its place.")"
fi

# 3) dalla 2.7 ci sono DUE AppImage, EmuDeck-<versione>-arm64.AppImage e
#    EmuDeck-<versione>-x86_64.AppImage, e l'API le elenca in ordine
#    alfabetico: prendere la prima scaricava quella ARM, che qui non parte.
#    Quindi si sceglie quella dell'architettura della macchina; le release
#    vecchie, con un solo AppImage senza suffisso, restano come ripiego.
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

# scarico su un file temporaneo e sposto solo a scaricamento riuscito, cosi' un
# download interrotto non lascia al suo posto un AppImage monco che poi non parte
TMP=$(mktemp "$APPDIR/.emudeck.XXXXXX") || exit 1
trap 'rm -f "$TMP"' EXIT
if ! curl -fL "$([ -t 2 ] && echo --progress-bar || echo -sS)" -o "$TMP" "$URL"; then
    ko "$(L "scaricamento fallito." "download failed.")"; exit 1
fi
# un AppImage valido comincia con l'intestazione ELF: se GitHub ha risposto con
# una pagina di errore HTML, questo se ne accorge subito
if ! head -c 4 "$TMP" | grep -q ELF; then
    ko "$(L "il file scaricato non e' un eseguibile (probabilmente una pagina di errore)." "what was downloaded is not a program (probably an error page).")"
    exit 1
fi
mv "$TMP" "$APPIMG"; trap - EXIT
# 755 e non "chmod +x": mktemp crea a 600, e +x lasciava un 711 che funziona ma
# e' scomodo da ispezionare
chmod 755 "$APPIMG"
ok "$(Lf 'scaricato in %s (%s)' 'downloaded to %s (%s)' "$APPIMG" "$(du -h "$APPIMG" | cut -f1)")"

# --- voce di menu ----------------------------------------------------------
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

# Il menu di KDE tiene una cache dei .desktop: senza questo la voce puo' non
# comparire finche' non si riavvia la sessione.
command -v kbuildsycoca6 >/dev/null && kbuildsycoca6 --noincremental >/dev/null 2>&1

# --- avvio -----------------------------------------------------------------
echo
info "$(L "Da qui in avanti comanda EmuDeck: ti chiedera' dove tenere le ROM (consigliato un disco con spazio, non la partizione di sistema) e quali emulatori installare." \
          "From here on EmuDeck is in charge: it asks where to keep the ROMs (better a roomy disk than the system partition) and which emulators to install.")"
info ""
info "$(L "Sulla BC-250 vanno bene RetroArch, Dolphin, PCSX2, DuckStation, PPSSPP, melonDS e Flycast. RPCS3 e Vita3K girano male su questo hardware." \
          "RetroArch, Dolphin, PCSX2, DuckStation, PPSSPP, melonDS and Flycast run well on the BC-250. RPCS3 and Vita3K do not.")"
echo

# EmuDeck e' una applicazione Electron: senza server grafico non parte e muore
# con "Missing X server or $DISPLAY". Chi lancia questo script da SSH ha appena
# scaricato 107 MB e se lo vedrebbe buttare via con un errore poco chiaro.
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

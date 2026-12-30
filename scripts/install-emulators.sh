#!/bin/bash
# SkillFishOS - installazione degli emulatori.
#
# PERCHE' NON SONO GIA' NELLA ISO
# Non sono stati tolti: non ci sono mai stati. Nella ISO restano solo Steam,
# Heroic, Ryujinx, ProtonUp-Qt e Minecraft. Gli emulatori pesano diversi GB in
# totale e non servono a tutti, mentre la ISO deve stare in una misura
# ragionevole (siamo passati da 10,19 GB a 4,58 GB proprio togliendo il
# superfluo). Chi li vuole se li prende con questo script.
#
# PERCHE' FLATPAK E NON APT
# La BC-250 e' una gfx1013 e va di Vulkan. Gli emulatori nei pacchetti Debian
# sono spesso vecchi di anni e su questa GPU o non partono o rendono male. I
# Flatpak sono aggiornati e portano dietro il loro runtime, che e' esattamente
# quello che serve qui.
#
# USO
#   install-emulators.sh              elenco e scelta interattiva
#   install-emulators.sh --consigliati  solo quelli che girano bene sulla BC-250
#   install-emulators.sh --tutti        tutti quelli in elenco
#   install-emulators.sh retroarch dolphin ...   solo quelli nominati
set -uo pipefail

# chiave|id flatpak|nome|descrizione it|descrizione en|consigliato-su-bc250
EMU="
retroarch|org.libretro.RetroArch|RetroArch|Frontend multi-core: NES, SNES, Mega Drive, PS1, GBA e decine di altri|Multi-core frontend: NES, SNES, Mega Drive, PS1, GBA and dozens more|si
dolphin|org.DolphinEmu.dolphin-emu|Dolphin|GameCube e Wii|GameCube and Wii|si
pcsx2|net.pcsx2.PCSX2|PCSX2|PlayStation 2|PlayStation 2|si
duckstation|org.duckstation.DuckStation|DuckStation|PlayStation 1, molto accurato|PlayStation 1, very accurate|si
ppsspp|org.ppsspp.PPSSPP|PPSSPP|PlayStation Portable|PlayStation Portable|si
melonds|net.kuribo64.melonDS|melonDS|Nintendo DS|Nintendo DS|si
mgba|io.mgba.mGBA|mGBA|Game Boy, Game Boy Color e Advance|Game Boy, Game Boy Color and Advance|si
flycast|org.flycast.Flycast|Flycast|Dreamcast e Naomi|Dreamcast and Naomi|si
azahar|org.azahar_emu.Azahar|Azahar|Nintendo 3DS|Nintendo 3DS|si
xemu|app.xemu.xemu|xemu|Xbox originale|Original Xbox|no
rpcs3|net.rpcs3.RPCS3|RPCS3|PlayStation 3 - pesante, su questo hardware aspettati poco|PlayStation 3 - heavy, expect little on this hardware|no
"

L() { printf '%s' "$2"; }
Lf() { shift; _f="$1"; shift; printf "$_f" "$@"; }
[ -r /usr/local/lib/skillfish/lang.sh ] && . /usr/local/lib/skillfish/lang.sh
# colours on a terminal only: the Control Center shows these lines as they are
if [ -t 1 ]; then GREEN='\033[32m'; RED='\033[31m'; PLAIN='\033[0m'; else GREEN=''; RED=''; PLAIN=''; fi
ok()   { printf "  $GREEN%s$PLAIN %s\n" "OK" "$1"; }
ko()   { printf "  $RED%s$PLAIN %s\n" "!!" "$1"; }
info() { printf '%s\n' "$1"; }

need_flatpak() {
    if ! command -v flatpak >/dev/null; then
        ko "$(L "flatpak non e' installato." "flatpak is not installed.")"
        info "  $(L 'Installalo con:' 'Install it with:')  sudo apt install flatpak"
        exit 1
    fi
    # Senza il remote flathub non c'e' niente da scaricare. Lo aggiungo per
    # l'utente (--user), non a sistema: cosi' non serve essere root e resta
    # coerente con il modo in cui sono installati Steam e Heroic.
    if ! flatpak remotes --user 2>/dev/null | grep -q flathub; then
        info "$(L "Aggiungo il repository Flathub per l'utente..." "Adding the Flathub repository for the user...")"
        flatpak remote-add --user --if-not-exists flathub \
            https://dl.flathub.org/repo/flathub.flatpakrepo || exit 1
    fi
}

riga_di() { echo "$EMU" | awk -F'|' -v k="$1" '$1==k {print; exit}'; }

elenco() {
    printf '\n%-13s %-12s %s\n' "$(L CHIAVE KEY)" "$(L CONSIGLIATO RECOMMENDED)" "$(L EMULATORE EMULATOR)"
    printf '%s\n' "-------------------------------------------------------------------"
    echo "$EMU" | while IFS='|' read -r k id nome desc desc_en cons; do
        [ -z "$k" ] && continue
        # the list speaks the terminal's language
        d=$(L "$desc" "$desc_en")
        [ "$cons" = si ] && cons=$(L si yes)
        printf '%-13s %-12s %s\n' "$k" "$cons" "$nome"
        printf '%-13s %-12s   %s\n' "" "" "$d"
        flatpak info "$id" >/dev/null 2>&1 && printf '%-13s %-12s   -> %s\n' "" "" "$(L "GIA' INSTALLATO" "ALREADY INSTALLED")"
    done
    echo
}

installa() {
    local k="$1" riga id nome
    riga=$(riga_di "$k")
    if [ -z "$riga" ]; then ko "$(Lf "chiave sconosciuta: %s" "no emulator has this key: %s" "$k")"; return 1; fi
    id=$(echo "$riga" | cut -d'|' -f2); nome=$(echo "$riga" | cut -d'|' -f3)
    if flatpak info "$id" >/dev/null 2>&1; then ok "$(Lf "%s era gia' installato" '%s was already installed' "$nome")"; return 0; fi
    info "$(Lf 'Installo %s (%s)...' 'Installing %s (%s)...' "$nome" "$id")"
    if flatpak install --user -y flathub "$id"; then ok "$(Lf '%s installato' '%s installed' "$nome")"; else ko "$(Lf '%s NON installato' '%s was NOT installed' "$nome")"; return 1; fi
}

case "${1:-}" in
    --tutti|--all)       need_flatpak; SEL=$(echo "$EMU" | awk -F'|' 'NF>1 {print $1}') ;;
    --consigliati|--recommended) need_flatpak; SEL=$(echo "$EMU" | awk -F'|' '$6=="si" {print $1}') ;;
    "")
        elenco
        info "$(L "Scrivi le chiavi separate da spazio, oppure 'consigliati' o 'tutti'." "Type the keys with a space between them, or 'recommended', or 'all'.")"
        read -r -p "> " risposta
        case "$risposta" in
            tutti|all)       SEL=$(echo "$EMU" | awk -F'|' 'NF>1 {print $1}') ;;
            consigliati|recommended) SEL=$(echo "$EMU" | awk -F'|' '$6=="si" {print $1}') ;;
            "")          info "$(L "Niente da fare." "Nothing to do.")"; exit 0 ;;
            *)           SEL="$risposta" ;;
        esac
        need_flatpak
        ;;
    -h|--help) sed -n '1,30p' "$0"; exit 0 ;;
    *)         need_flatpak; SEL="$*" ;;
esac

FALLITI=0
for k in $SEL; do installa "$k" || FALLITI=$((FALLITI + 1)); done

echo
if [ "$FALLITI" -gt 0 ]; then
    ko "$(Lf '%s non installati: rileggi i messaggi qui sopra.' '%s not installed: see the messages above.' "$FALLITI")"
else
    ok "$(L "fatto." "done.")"
fi

# Il menu di KDE tiene una cache dei .desktop: senza questo le voci nuove
# possono non comparire finche' non si riavvia la sessione.
command -v kbuildsycoca6 >/dev/null && kbuildsycoca6 --noincremental >/dev/null 2>&1
info "$(L "Le voci compaiono nel menu sotto Giochi." "They are in the menu, under Games.")"

exit $([ "$FALLITI" -gt 0 ] && echo 1 || echo 0)

#!/bin/bash
# SkillFishOS unclean-shutdown notifier (user side, runs once at KDE login).
#
# The boot-time check leaves /run/skillfish-freeze-detected with two lines:
#   1) how many episodes are in the log   (first line: read by older builds too)
#   2) which profile the machine has      ("bc250" or "generic")
#
# WHY THE PROFILE MATTERS
# The old text always said "open the Tuner and step your CPU/GPU down one
# notch". That is the right advice on an overclocked BC-250 and nonsense
# everywhere else: on a Generic install there is no Tuner profile to lower, and
# an unclean shutdown is far more likely to be a power cut or a forced reset.
# Telling a user to undo an overclock they never applied wastes their time and
# makes the system look like it does not know its own hardware.
FLAG=/run/skillfish-freeze-detected
[ -f "$FLAG" ] || exit 0

# ⚠️ UNA VOLTA SOLA PER AVVIO, non a ogni accesso.
# Il flag sta in /run, quindi vive quanto l'avvio: questo script parte a ogni
# accesso e fino al 12/09/2026 rimostrava lo stesso avviso ogni volta che uno
# usciva e rientrava. Con la modalita' AI, che spegne e riaccende il desktop,
# sarebbe diventato un avviso a ogni ritorno. Il segno sta accanto al flag,
# quindi al prossimo avvio riparte tutto pulito.
#
# ⚠️ E' PER UTENTE: su una macchina con due profili il secondo deve vederlo
# comunque, perche' quell'avviso spiega perche' il computer si e' piantato.
# ⚠️ IL SEGNO VA IN CASA, NON IN /run: /run e' di root e 755, e questo script
# gira come utente del desktop. Il segno la' dentro non si creava mai, il
# `|| true` mangiava l'errore, e l'avviso tornava a ogni accesso: esattamente
# il guasto che questa riga doveva chiudere (visto sulla .32 il 13/09/2026).
#
# Legato all'identificativo dell'avvio, cosi' "una volta per avvio" vale anche
# quando la sessione grafica si spegne e si riaccende - cioe' ogni volta che si
# esce dalla modalita' AI.
AVVIO=$(cat /proc/sys/kernel/random/boot_id 2>/dev/null | tr -d -)
CASA="${XDG_CACHE_HOME:-$HOME/.cache}/skillfish"
VISTO="$CASA/freeze-visto-${AVVIO:-0}"
[ -e "$VISTO" ] && exit 0
mkdir -p "$CASA" 2>/dev/null || true
# i segni degli avvii passati non servono piu'
rm -f "$CASA"/freeze-visto-* 2>/dev/null || true
: > "$VISTO" 2>/dev/null || true

count=$(sed -n 1p "$FLAG" 2>/dev/null)
profilo=$(sed -n 2p "$FLAG" 2>/dev/null)
# Flag written by an older skillfish-base: work the profile out ourselves.
if [ -z "$profilo" ]; then
    if /usr/local/bin/skillfish-is-bc250 2>/dev/null; then profilo=bc250; else profilo=generic; fi
fi

L() { printf '%s' "$2"; }
Lf() { shift; _f="$1"; shift; printf "$_f" "$@"; }
[ -r /usr/local/lib/skillfish/lang.sh ] && . /usr/local/lib/skillfish/lang.sh

if [ "$profilo" = bc250 ]; then
    # An unstable overclock is worth interrupting for.
    urgenza=critical
    titolo="SkillFishOS — $(L "ripreso da un blocco" "recovered from a freeze")"
    testo="$(Lf "Il sistema non si era spento correttamente (blocco n°%s)." "The system did not shut down cleanly (freeze #%s)." "${count:-?}")
$(L "Se succede di nuovo, apri il Tuner e scendi di uno scalino con CPU/GPU (Trova il massimo)." "If it happens again, open the Tuner and step your CPU/GPU down one notch (Find my max).")"
else
    # On ordinary hardware this is information, not an alarm.
    urgenza=normal
    titolo="SkillFishOS — $(L "spegnimento anomalo" "unclean shutdown")"
    testo="$(Lf "La sessione precedente non si è chiusa correttamente (episodio n°%s)." "The previous session did not end cleanly (event #%s)." "${count:-?}")
$(L "Può essere mancata la corrente, un riavvio forzato o un blocco: se si ripete, guarda /var/log/skillfish-freeze.log." "It may have been a power cut, a forced reset or a hang: if it repeats, check /var/log/skillfish-freeze.log.")"
fi

notify-send -a SkillFishOS -i skillfishos -u "$urgenza" "$titolo" "$testo" 2>/dev/null || true
exit 0

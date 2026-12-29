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

# ⚠️ ONLY ONCE PER BOOT, not at every login.
# The flag is in /run, so it lives as long as the boot: this script starts at every
# login and until 12/09/2026 it showed the same warning again every time someone
# logged out and back in. With AI mode, which turns the desktop off and on, it would
# have become a warning at every return. The mark sits next to the flag, so at the
# next boot everything starts clean.
#
# ⚠️ IT IS PER USER: on a machine with two profiles the second one must see it too,
# because that warning explains why the computer froze.
# ⚠️ THE MARK GOES IN HOME, NOT IN /run: /run is root's and 755, and this script
# runs as the desktop user. The mark was never created there, `|| true` swallowed
# the error, and the warning came back at every login: exactly the fault this line
# was meant to close (seen on the .32 on 13/09/2026).
#
# Tied to the boot id, so "once per boot" also holds when the graphical session is
# turned off and on again - that is, every time you leave AI mode.
AVVIO=$(cat /proc/sys/kernel/random/boot_id 2>/dev/null | tr -d -)
CASA="${XDG_CACHE_HOME:-$HOME/.cache}/skillfish"
VISTO="$CASA/freeze-visto-${AVVIO:-0}"
[ -e "$VISTO" ] && exit 0
mkdir -p "$CASA" 2>/dev/null || true
# the marks of past boots are no longer needed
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

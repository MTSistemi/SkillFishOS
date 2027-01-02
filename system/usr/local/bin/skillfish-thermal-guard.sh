#!/bin/sh
# SkillFishOS - CPU thermal guard.
#
# WHAT IT DOES. Watches the processor temperature. If it exceeds the limit, it
# takes 100 MHz off the overclock; when the board is cold again, it puts them
# back.
#
# ⚠️ IT WORKS FROM WHAT THE PROCESSOR IS RUNNING, never from the file with the
# user's choice. bc250_apply.py leaves a mark in /run after every success, and a
# mark that is not there means a processor at its stock clock: nothing to lower,
# and nothing to put back. Until 26.12.7 this read /etc/bc250-smu-oc.conf, which
# says what was chosen and not what is running: a clock tried once without "Save
# at boot" was "lowered" to 3700 on a hot board running at 3500, and one the guard
# had lowered itself was put back a minute after every boot, on a board that was
# meant to start at the stock clock.
#
# ⚠️ AND IT NEVER WRITES THAT FILE. What it lowers is for now: at the next boot the
# user finds the clock they saved.
#
# ⚠️ IT MUST NOT RAISE WHAT THE USER LOWERED. Every mark carries its own stamp: one
# that is not ours was left by somebody else (the Tuner, the Remote Manager), and
# what it says becomes the value we never go above.
#
# The temperature is read from k10temp, the processor sensor.

CONF=/etc/skillfish/thermal-guard.conf
SEGNO=/run/skillfish-cpu-applied
STATO=/run/skillfish-thermal-guard
APPLY=/opt/bc250_smu_oc/bc250_apply.py
[ -f "$APPLY" ] || APPLY=/root/bc250_smu_oc/bc250_apply.py

# fallback values, if the configuration is missing or incomplete
LIMITE=95          # above this temperature we step down
PASSO=100          # step size down or up, in MHz
MINIMO=3500        # never go below: it is the stock frequency
MARGINE=15         # degrees below the limit needed to step up
ATTESA=6           # consecutive cold readings before stepping up (10s each)

[ -r "$CONF" ] && . "$CONF" 2>/dev/null
RIPRISTINO=$((LIMITE - MARGINE))

obiettivo=''       # the clock asked for by somebody who is not us
nostro=''          # the stamp of the last mark we have seen, or left
[ -r "$STATO" ] && . "$STATO" 2>/dev/null

freddi=0

# Prints the CPU temperature, or NOTHING when it cannot be read. It used to print
# 0, which the loop below took for a cold board and raised the clock.
leggi_temperatura() {
    for h in /sys/class/hwmon/hwmon*; do
        [ "$(cat "$h/name" 2>/dev/null)" = k10temp ] || continue
        awk '$1 > 0 {printf "%d", $1 / 1000}' "$h/temp1_input" 2>/dev/null
        return
    done
}

# frequency, scale, max_temperature and stamp, or the empty string.
leggi_segno() {
    frequency='' scale='' max_temperature='' stamp=''
    [ -r "$SEGNO" ] && . "$SEGNO" 2>/dev/null
}

salva_stato() {
    printf 'obiettivo=%s\nnostro=%s\n' "$obiettivo" "$nostro" > "$STATO"
}

# Applies a clock, with the undervolt and the limit in use. Returns 1 if the SMU
# refused: then nothing has changed, and nothing says it has.
applica() {
    prova="$STATO.conf"
    printf '[overclock]\nfrequency = %s\nscale = %s\nmax_temperature = %s\n' \
        "$1" "$scale" "$max_temperature" > "$prova" || return 1
    # The stock GPU governor has no lock on the SMU, so it is stopped meanwhile;
    # ours has one (bc250_apply.py takes it too) and must keep running.
    serie=0
    if systemctl is-active -q cyan-skillfish-governor 2>/dev/null; then
        serie=1
        systemctl stop cyan-skillfish-governor 2>/dev/null
    fi
    # with a limit: a program that hangs must not take the guard with it
    timeout -k 5 30 python3 "$APPLY" --apply "$prova" >/dev/null 2>&1
    esito=$?
    [ "$serie" = 1 ] && systemctl start cyan-skillfish-governor 2>/dev/null
    rm -f "$prova"
    if [ "$esito" -ne 0 ]; then
        echo "the SMU refused $1 MHz (exit $esito): nothing changed, trying again"
        return 1
    fi
    # Ours, unless somebody applied something else in the meantime: then the next
    # round finds a stamp it does not know.
    leggi_segno
    [ "$frequency" = "$1" ] && nostro=$stamp
    salva_stato
}

while true; do
    t=$(leggi_temperatura)
    leggi_segno
    cur=$frequency

    if [ -n "$cur" ] && [ -n "$t" ]; then
        # A mark we did not leave: the user or the Tuner applied that clock. It is
        # the target, and from then on we never go higher.
        if [ -z "$obiettivo" ] || [ "$stamp" != "$nostro" ]; then
            obiettivo=$cur
            nostro=$stamp
            salva_stato
        fi

        if [ "$t" -gt "$LIMITE" ] && [ "$cur" -gt "$MINIMO" ]; then
            nuova=$((cur - PASSO))
            [ "$nuova" -lt "$MINIMO" ] && nuova=$MINIMO
            echo "hot: ${t}C over the limit of ${LIMITE}C, going down from ${cur} to ${nuova} MHz"
            applica "$nuova"
            freddi=0
        elif [ "$t" -lt "$RIPRISTINO" ] && [ "$cur" -lt "$obiettivo" ]; then
            # ⚠️ Do not step up at the first cold reading: between one frame and
            # the next the temperature swings by several degrees, and a guard
            # going up and down continuously reprograms the SMU every ten
            # seconds during a game. ATTESA readings in a row are needed.
            freddi=$((freddi + 1))
            if [ "$freddi" -ge "$ATTESA" ]; then
                nuova=$((cur + PASSO))
                [ "$nuova" -gt "$obiettivo" ] && nuova=$obiettivo
                echo "cool: ${t}C for $((ATTESA * 10))s, going back up from ${cur} to ${nuova} MHz (aiming at ${obiettivo})"
                applica "$nuova"
                freddi=0
            fi
        else
            freddi=0
        fi
    fi

    sleep 10
done

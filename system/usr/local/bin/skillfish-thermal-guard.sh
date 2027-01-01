#!/bin/sh
# SkillFishOS - CPU thermal guard.
#
# WHAT IT DOES. Watches the processor temperature. If it exceeds the limit, it
# takes 100 MHz off the overclock; when the board is cold again, it puts them
# back.
#
# ⚠️ THE PART THAT PUTS THEM BACK IS NEW, AND IT WAS MISSING. Until 27/08/2026
# this guard could only step down: once lowered from 3700 to 3500 it never went
# back up, and since it rewrites /etc/bc250-smu-oc.conf with the new value, after
# half an hour of gaming the file said 3500 as if the user had chosen it. Nobody
# noticed. Measured with the benchmark: 1.2% fewer frames, forever, on every
# machine that had gamed once with a struggling fan.
#
# ⚠️ AND IT MUST NOT RAISE WHAT THE USER LOWERED. If it blindly raised back to a
# remembered value, it would undo the choice of someone who set 3400 on purpose
# because their board crashes at 3700. So it keeps track of the last value written
# BY US: if the file differs from that, someone else changed it, and that value
# becomes the new target.
#
# The temperature is read from k10temp, the processor sensor.

CONF=/etc/skillfish/thermal-guard.conf
OC=/etc/bc250-smu-oc.conf
STATO=/var/lib/skillfish/thermal-guard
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

mkdir -p "$(dirname "$STATO")" 2>/dev/null
obiettivo=''
nostro=''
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

frequenza_attuale() {
    awk -F= '/frequency/{print $2}' "$OC" 2>/dev/null | tr -d ' ' | head -1
}

# Applies a clock and records it, in this order. Returns 1 if the SMU refused.
#
# The configuration used to be rewritten first and the result ignored: when the
# SMU said no, the file and our own state claimed a clock that was not there, and
# the next step down started from the wrong number. Now the new value is tried
# from a copy, and the real file changes only if it took.
applica() {
    nuovo_oc="$OC.guard"
    sed "s/^frequency[[:space:]]*=.*/frequency = $1/" "$OC" > "$nuovo_oc" || return 1
    # The stock GPU governor has no lock on the SMU, so it is stopped meanwhile;
    # ours has one (bc250_apply.py takes it too) and must keep running.
    serie=0
    if systemctl is-active -q cyan-skillfish-governor 2>/dev/null; then
        serie=1
        systemctl stop cyan-skillfish-governor 2>/dev/null
    fi
    # with a limit: a program that hangs must not take the guard with it
    timeout -k 5 30 python3 "$APPLY" --apply "$nuovo_oc" >/dev/null 2>&1
    esito=$?
    [ "$serie" = 1 ] && systemctl start cyan-skillfish-governor 2>/dev/null
    if [ "$esito" -ne 0 ]; then
        rm -f "$nuovo_oc"
        echo "the SMU refused $1 MHz (exit $esito): nothing changed, trying again"
        return 1
    fi
    mv -f "$nuovo_oc" "$OC"
    nostro=$1
    printf 'obiettivo=%s\nnostro=%s\n' "$obiettivo" "$nostro" > "$STATO"
}

while true; do
    t=$(leggi_temperatura)
    cur=$(frequenza_attuale)

    if [ -n "$cur" ] && [ -n "$t" ]; then
        # If the file does not contain the value we had written, the user or the
        # Tuner changed it: that becomes the target, and from then on we never
        # go higher.
        if [ -z "$obiettivo" ] || [ "$cur" != "$nostro" ]; then
            obiettivo=$cur
            nostro=$cur
            printf 'obiettivo=%s\nnostro=%s\n' "$obiettivo" "$nostro" > "$STATO"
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

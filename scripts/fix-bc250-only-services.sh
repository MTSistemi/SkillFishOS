#!/bin/bash
# Adds the hardware guard to the BC-250-specific services.
#
# Without a guard, on a PC that is not a BC-250 these services start, do not find
# the hardware, die and systemd restarts them forever. Measured in a VM on
# 26.06.3-rc2: cyan-skillfish-governor was at restart number 231. The desktop
# works all the same, so the defect goes unnoticed while it burns CPU and fills
# the journal - right on the Generic edition, the one meant for normal PCs.
#
# A non-zero ExecCondition makes the unit be SKIPPED, not fail: no failed state,
# no restart. Exactly the semantics needed.
#
# Idempotent: it can be run again without duplicating anything.
set -u

GUARD=/usr/local/bin/skillfish-is-bc250
UNITS="
cyan-skillfish-governor.service
skillfish-core-unlock.service
skillfish-cu.service
skillfish-gpu-freq.service
skillfish-gpu-util.service
skillfish-thermal-guard.service
skillfish-dp-hotswap.service
bc250-smu-oc.service
"

if [ ! -x "$GUARD" ]; then
    echo "FATAL: manca $GUARD (lo spedisce skillfish-base)" >&2
    exit 1
fi

echo "guardia: $GUARD"
if "$GUARD"; then
    echo "  questa macchina E' una BC-250: i servizi partiranno normalmente"
else
    echo "  questa macchina NON e' una BC-250: i servizi verranno saltati"
fi
echo

changed=0
for u in $UNITS; do
    f=""
    for d in /etc/systemd/system /usr/lib/systemd/system /lib/systemd/system; do
        [ -f "$d/$u" ] && { f="$d/$u"; break; }
    done
    if [ -z "$f" ]; then
        printf "  %-38s non presente, salto\n" "$u"
        continue
    fi
    if grep -q "ExecCondition=$GUARD" "$f"; then
        printf "  %-38s guardia gia' presente\n" "$u"
        continue
    fi
    [ -f "$f.skfbak" ] || cp "$f" "$f.skfbak"
    # the line goes in the [Service] section, just before ExecStart
    if grep -q '^ExecStart=' "$f"; then
        sed -i "0,/^ExecStart=/s##ExecCondition=$GUARD\nExecStart=#" "$f"
        printf "  %-38s guardia aggiunta\n" "$u"
        changed=$((changed + 1))
    else
        printf "  %-38s nessun ExecStart, salto\n" "$u"
    fi
done

echo
echo "unita' modificate: $changed"
if [ "$changed" -gt 0 ] && [ -d /run/systemd/system ]; then
    systemctl daemon-reload && echo "systemd ricaricato"
fi

echo
echo "verifica:"
for u in $UNITS; do
    for d in /etc/systemd/system /usr/lib/systemd/system /lib/systemd/system; do
        [ -f "$d/$u" ] || continue
        printf "  %-38s %s\n" "$u" \
            "$(grep -q "ExecCondition=$GUARD" "$d/$u" && echo protetta || echo SENZA GUARDIA)"
        break
    done
done
